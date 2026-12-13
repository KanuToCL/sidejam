"""48 kHz model audio and Windows sound device conversion."""

from math import gcd
from contextlib import contextmanager
from dataclasses import dataclass
import ctypes
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
import sounddevice as sd

RATE = 48000
ROOT = Path(__file__).resolve().parent
TAKES = ROOT / "Takes"


@contextmanager
def audio_worker():
    """PortAudio's WASAPI start needs COM on the calling thread."""
    ole = ctypes.windll.ole32
    result = ole.CoInitializeEx(None, 0)
    if result not in (0, 1):
        raise OSError(f"COM initialization failed: {result:#x}")
    try:
        yield
    finally:
        ole.CoUninitialize()


def convert(data, source, target=RATE):
    if source == target:
        return data
    factor = gcd(source, target)
    return resample_poly(data, target // factor, source // factor, axis=0)


def read(path):
    rate, x = wavfile.read(path)
    if x.ndim > 1 and x.shape[1] > 2:
        raise ValueError("Choose a mono or stereo WAV.")
    if x.dtype == np.uint8:
        x = (x.astype("f") - 128) / 128
    elif x.dtype.kind == "i":
        x = x.astype("f") / float(-np.iinfo(x.dtype).min)
    x = convert(x.astype("f"), rate)
    if len(x) < 3840 or not np.isfinite(x).all():
        raise ValueError("Audio too short or invalid.")
    return x


def save(path, data):
    if not np.isfinite(data).all():
        raise ValueError("Invalid samples.")
    wavfile.write(path, RATE, (np.clip(data, -1, 1) * 32767).astype("<i2"))


def mix(original, generated):
    # The first returned frame is predicted 8 frames ahead of its conditioning.
    dry = original[:, None] if original.ndim == 1 else original
    offset = 8 * 1920
    wet = generated[:, None] if generated.ndim == 1 else generated
    result = np.zeros((max(len(dry), len(wet) + offset), 2), "f")
    for track, start in [(dry, 0), (wet, offset)]:
        result[start : start + len(track)] += track / max(0.01, np.max(np.abs(track)))
    return result * (0.85 / max(1, np.max(np.abs(result))))


def devices(kind):
    """List WASAPI endpoints with the system default first, when available."""
    apis = sd.query_hostapis()
    endpoints = [
        (i, d)
        for i, d in enumerate(sd.query_devices())
        if d[f"max_{kind}_channels"] and "WASAPI" in apis[d["hostapi"]]["name"]
    ]
    defaults = {api.get(f"default_{kind}_device", -1) for api in apis}
    endpoints.sort(key=lambda item: item[0] not in defaults)
    return {
        f"{i}  {d['name']}": (i, int(d["default_samplerate"])) for i, d in endpoints
    }


@dataclass(frozen=True)
class OutputRoute:
    """Open the whole WASAPI endpoint, but send sound only to the chosen pair."""

    index: int
    rate: int
    channels: int
    first: int = 0

    def write(self, dest, audio):
        dest.fill(0)
        if self.channels == 1:
            dest[:, 0] = audio if audio.ndim == 1 else audio.mean(axis=1)
        else:
            dest[:, self.first : self.first + 2] = (
                audio[:, None] if audio.ndim == 1 else audio
            )


def output_routes():
    routes = {}
    for label, (index, rate) in devices("output").items():
        channels = sd.query_devices(index, "output")["max_output_channels"]
        for first in range(0, max(1, channels - 1), 2):
            pair = f"  ·  {first + 1}+{first + 2}" if channels > 2 else ""
            routes[label + pair] = OutputRoute(index, rate, channels, first)
    return routes


def record(device, seconds, stop):
    index, rate = device
    with sd.InputStream(
        device=index, samplerate=rate, channels=1, dtype="float32"
    ) as stream:
        chunks = []
        for _ in range(seconds * 10):
            if stop.is_set():
                return None
            data, overflow = stream.read(rate // 10)
            if overflow:
                raise ValueError("Recording interrupted. Try again.")
            chunks.append(data)
    samples = np.concatenate(chunks)
    if np.max(np.abs(samples)) < 0.0001:
        raise ValueError(
            "No input signal. Check your selected input and interface routing."
        )
    return convert(samples[:, 0], rate)


def play(path, device: OutputRoute):
    audio = convert(read(path), RATE, device.rate) * 0.55
    output = np.empty((len(audio), device.channels), dtype="float32")
    device.write(output, audio)
    sd.play(output, device.rate, device=device.index)


def saved_takes(directory=TAKES):
    """Skip interrupted renders; a text-only generation has no input or mix."""
    takes = {}
    for folder in sorted(directory.glob("*"), reverse=True):
        part = folder / "Part.wav"
        mix = folder / "Mix.wav"
        if not part.is_file() or part.stat().st_size <= 44:
            continue
        if mix.is_file() and mix.stat().st_size > 44:
            takes[folder.name] = mix
        elif not (folder / "Input.wav").exists():
            takes[folder.name] = part
    return takes
