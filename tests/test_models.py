"""GGUF selection regressions. Run python -B -m unittest discover -s tests."""

from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
from unittest import TestCase

from models import inspect_model, scan_models


def _text(value):
    return pack("<Q", len(value)) + value.encode("ascii")


def _package(kind=8, family="magenta_realtime_3"):
    """Tiny files with full descriptors; no actual model weights."""
    header = pack("<4sIQQ", b"GGUF", 3, 4, 4)
    for key, value in (
        ("general.architecture", "audiocpp"),
        ("audiocpp.model_spec.family", family),
        ("audiocpp.weight_type", "orig"),
    ):
        header += _text(key) + pack("<I", 8) + _text(value)
    header += _text("strings") + pack("<IIQ", 9, 8, 2) + _text("a") + _text("b")
    # 64 elements: two 34-byte Q8_0 blocks (96 padded), 128 FP16 or 256 FP32.
    size = {0: 256, 1: 128, 8: 96}[kind]
    for name, length, dtype, offset in (
        ("generator/depth.to_logits.weight", 64, kind, 0),
        ("generator/token_embedding.weight", 16, 1, size),
        ("generator/codec.quantizer.weight", 128, 0, size + 32),
        ("musiccoca/text_encoder.t0", 256, 0, size + 544),
    ):
        header += _text(name) + pack("<IQIQ", 1, length, dtype, offset)
    return header + bytes(-len(header) % 32 + size + 1568)


class ModelTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / "Models"
        self.folder.mkdir()

    def test_precision_is_read_from_generator_not_filename_or_codec(self):
        file = self.folder / "wrong-q4.GGUF"
        for kind, expected in [(0, "F32"), (1, "F16"), (8, "Q8_0")]:
            with self.subTest(expected=expected):
                size = file.write_bytes(_package(kind))
                model = inspect_model(file)
                self.assertEqual(model.precision, expected)
                self.assertEqual(model.size, size)
                self.assertEqual(model.path, file.resolve())

    def test_invalid_packages(self):
        file = self.folder / "broken.gguf"
        for data in (
            b"not GGUF",
            _package(family="magenta_realtime_2"),
            _package()[:-1],
            _package()[:96],
            _package().replace(b"musiccoca/", b"otherpart/"),
        ):
            file.write_bytes(data)
            with self.assertRaises(ValueError):
                inspect_model(file)
        with self.assertRaisesRegex(ValueError, "GGUF"):
            inspect_model(self.folder / "raw.safetensors")

    def test_installed_first_and_preserve_good_files_on_partial_download(self):
        installed = self.root / "engine"
        installed.mkdir()
        (installed / "mrt3.gguf").write_bytes(_package())
        (self.folder / "new model.GGUF").write_bytes(_package(1))
        (self.folder / "unfinished.gguf").write_bytes(_package()[:-60])
        (self.folder / "in-progress.gguf.part").write_bytes(b"partial")
        models, errors = scan_models(self.root)
        self.assertEqual([m.precision for m in models], ["Q8_0", "F16"])
        self.assertEqual(len(errors), 1)
        self.assertIn("unfinished.gguf", errors[0])
