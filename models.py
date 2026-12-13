"""MRT3 model catalog. Read GGUF metadata and tensor descriptors, never weights.

Public: Model, inspect_model, scan_models. Internals: bounded GGUF header reader,
then family, tensor layout and precision checks. Engine validates actual tensors.
"""

from collections import Counter
from dataclasses import dataclass
from math import prod
from os import fstat
from pathlib import Path
from struct import Struct
from typing import BinaryIO


@dataclass(frozen=True)
class Model:
    path: Path
    label: str
    precision: str
    size: int


def inspect_model(path: Path) -> Model:
    if path.suffix.casefold() != ".gguf":
        raise ValueError(
            "Choose a self-contained audio.cpp MRT3 GGUF, not raw weights."
        )
    try:
        path = path.resolve(strict=True)
        if not path.is_file():
            raise ValueError("Choose a GGUF file.")
        with path.open("rb") as stream:
            size = fstat(stream.fileno()).st_size
            precision = _precision(_Header(stream), size)
    except OSError as exc:
        raise ValueError(f"Cannot read model: {exc.strerror}") from exc
    default = path.parent.name == "engine" and path.name.casefold() == "mrt3.gguf"
    name = "MRT3 Base" if default else path.stem
    return Model(path, f"{name} · {precision}", precision, size)


def scan_models(root: Path) -> tuple[list[Model], list[str]]:
    models, errors = [], []
    default = root / "engine" / "mrt3.gguf"
    candidates = [default] if default.is_file() else []
    folder = root / "Models"
    if folder.is_dir():
        try:
            candidates.extend(
                sorted(
                    (f for f in folder.iterdir() if f.suffix.casefold() == ".gguf"),
                    key=lambda f: f.name.casefold(),
                )
            )
        except OSError as exc:
            errors.append(f"Models: {exc.strerror}")
    for path in candidates:
        try:
            models.append(inspect_model(path))
        except ValueError as exc:
            errors.append(f"{path.name}: {exc}")
    return models, errors


# GGUF metadata type IDs, and GGML tensor (label, block elements, bytes).
_WIDTHS = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
_LAYOUTS = {
    0: ("F32", 1, 4),
    1: ("F16", 1, 2),
    2: ("Q4_0", 32, 18),
    3: ("Q4_1", 32, 20),
    8: ("Q8_0", 32, 34),
    12: ("Q4_K", 256, 144),
    20: ("IQ4_NL", 32, 18),
    23: ("IQ4_XS", 256, 136),
    30: ("BF16", 1, 2),
}


class _Header:
    def __init__(self, stream: BinaryIO):
        self.stream = stream

    def unpack(self, fmt):
        fields = Struct("<" + fmt)
        raw = self.stream.read(fields.size)
        if len(raw) != fields.size or self.stream.tell() > 32 * 1024**2:
            raise ValueError("Incomplete or oversized GGUF header.")
        return fields.unpack(raw)

    def string(self):
        (length,) = self.unpack("Q")
        if length > 1024:
            raise ValueError("Invalid GGUF name.")
        return self.unpack(f"{length}s")[0]

    def skip(self, kind):
        count = 1
        if kind == 9:  # array
            kind, count = self.unpack("IQ")
        if kind == 8:  # strings have individual lengths
            if count > 32768:
                raise ValueError("Oversized string array.")
            for _ in range(count):
                (length,) = self.unpack("Q")
                self.advance(length)
        elif kind in _WIDTHS:
            self.advance(count * _WIDTHS[kind])
        else:
            raise ValueError("Unsupported GGUF metadata type.")

    def advance(self, length):
        if length > 32 * 1024**2:
            raise ValueError("Oversized GGUF metadata.")
        self.stream.seek(length, 1)


def _precision(header, size):
    magic, version, tensors, entries = header.unpack("4sIQQ")
    if (
        magic != b"GGUF"
        or version not in (2, 3)
        or entries > 4096
        or not 1 <= tensors <= 32768
    ):
        raise ValueError("Expected a complete MRT3 GGUF v2/v3 file.")
    metadata = {}
    alignment = 32
    for _ in range(entries):
        key = header.string()
        (kind,) = header.unpack("I")
        if (
            key in (b"general.architecture", b"audiocpp.model_spec.family")
            and kind == 8
        ):
            metadata[key] = header.string()
        elif key == b"general.alignment" and kind == 4:
            (alignment,) = header.unpack("I")
        else:
            header.skip(kind)
    if (
        metadata.get(b"general.architecture") != b"audiocpp"
        or metadata.get(b"audiocpp.model_spec.family") != b"magenta_realtime_3"
    ):
        raise ValueError("Not an audio.cpp Magenta RealTime 3 package.")
    if not alignment or alignment & (alignment - 1):
        raise ValueError("Invalid GGUF alignment.")
    return _tensor_precision(header, tensors, size, alignment)


def _tensor_precision(header, tensors, size, alignment):
    # Repacked Q8_0 files may still say 'orig'. Count transformer parameters
    # by physical type, ignoring the separate, usually FP32, audio models.
    counts = Counter()
    required = {
        b"generator/token_embedding.weight",
        b"generator/depth.to_logits.weight",
        b"generator/codec.quantizer.weight",
    }
    musiccoca = False
    end = 0
    seen = set()
    for _ in range(tensors):
        name = header.string()
        if not name or name in seen:
            raise ValueError("Missing or repeated tensor name.")
        seen.add(name)
        required.discard(name)
        musiccoca |= name.startswith(b"musiccoca/")
        (rank,) = header.unpack("I")
        if not 1 <= rank <= 4:
            raise ValueError("Invalid GGUF tensor rank.")
        dims = header.unpack("Q" * rank)
        kind, offset = header.unpack("IQ")
        if kind not in _LAYOUTS:
            raise ValueError(f"Unsupported GGML tensor type {kind}.")
        label, block, width = _LAYOUTS[kind]
        if not all(dims) or dims[0] % block or offset != end:
            raise ValueError("Invalid GGUF tensor layout.")
        elements = prod(dims)
        end += (elements // block * width + alignment - 1) // alignment * alignment
        if name.startswith(b"generator/") and not name.startswith(b"generator/codec."):
            counts[label] += elements
    if required or not musiccoca:
        raise ValueError("Missing MRT3 generator, codec or MusicCoCa tensors.")
    start = (header.stream.tell() + alignment - 1) // alignment * alignment
    if start + end > size:
        raise ValueError("Incomplete GGUF: wait for the copy or download to finish.")
    return counts.most_common(1)[0][0]
