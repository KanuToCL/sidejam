"""Playback only: independent Jam and mic monitor racks. Never touch the ML send."""

from contextlib import contextmanager
import ctypes as ct
from functools import lru_cache
from pathlib import Path
import numpy as np

DSP = Path(__file__).resolve().parent / "dsp" / "jamfx.dll"
Params = ct.c_float * 10
LIMITS = (
    (40, 16000),
    (-12, 12),
    (0.3, 8),
    (40, 1500),
    (0, 0.85),
    (0, 0.6),
    (0, 1),
    (0, 1),
    (0.3, 6),
    (0, 0.6),
)
BYPASS = Params(1000, 0, 1, 375, 0.35, 0, 1, 0, 1.8, 0)


def parameters(values):
    if len(values) != 10 or any(
        not lo <= value <= hi for value, (lo, hi) in zip(values, LIMITS)
    ):
        raise ValueError("Invalid FX parameters.")
    return Params(*values)


@lru_cache(maxsize=1)
def _load():
    lib = ct.CDLL(str(DSP))
    lib.fx_create.argtypes = [ct.c_int]
    lib.fx_create.restype = ct.c_void_p
    lib.fx_destroy.argtypes = [ct.c_void_p]
    lib.fx_destroy.restype = None
    lib.fx_process.argtypes = [
        ct.c_void_p,
        ct.c_void_p,
        ct.c_int,
        ct.POINTER(ct.c_float),
    ]
    lib.fx_process.restype = None
    return lib


class PlaybackFX:
    """One rack per transport. Open and close on the worker, not inside PortAudio."""

    def __init__(self):
        self._settings = (BYPASS, BYPASS, False)
        self._mic_on = False
        self._jam = self._mic = None

    def update(self, spec):
        self._settings = (
            parameters(spec["jam"]),
            parameters(spec["mic"]),
            spec["monitor"] is True,
        )

    @contextmanager
    def open(self, rate):
        self._lib = _load()
        self._scratch = np.empty((rate // 25, 2), dtype=np.float32)
        self._jam = self._lib.fx_create(rate)
        self._mic = self._lib.fx_create(rate)
        try:
            if not self._jam or not self._mic:
                raise RuntimeError(f"FX cannot start at {rate} Hz.")
            yield self
        finally:
            for ptr in (self._jam, self._mic):
                if ptr:
                    self._lib.fx_destroy(ptr)
            self._jam = self._mic = None

    def process(self, stereo, dry_mic=None):
        # Both call sites supply device-rate contiguous L/R float32 blocks.
        if (
            stereo.dtype != np.float32
            or not stereo.flags.c_contiguous
            or not stereo.flags.writeable
            or stereo.ndim != 2
            or stereo.shape[1] != 2
            or not self._jam
            or len(stereo) > len(self._scratch)
        ):
            raise ValueError("Expected a writable device-rate stereo block.")
        jam, mic, monitor = self._settings
        run = self._lib.fx_process
        run(self._jam, stereo.ctypes.data, len(stereo), jam)
        if dry_mic is not None and (monitor or self._mic_on):
            copy = self._scratch[: len(stereo)]
            copy[:] = dry_mic[:, None]
            run(self._mic, copy.ctypes.data, len(stereo), mic if monitor else BYPASS)
            if monitor:
                copy *= 0.32
                stereo += copy
            self._mic_on = monitor
        np.clip(stereo, -0.9, 0.9, out=stereo)

    def tails(self):
        """Drain playback only. Wait for one full echo interval before declaring silence."""
        jam = self._settings[0]
        if not (jam[5] or jam[9]):
            return
        block = np.empty_like(self._scratch)
        quiet = 0
        # 40 ms blocks; cap prolonged high-feedback echoes at 12 seconds.
        threshold = int(jam[3] / 40) + 2 if jam[5] else 5
        for _ in range(300):
            block.fill(0)
            self.process(block)
            quiet = quiet + 1 if np.max(np.abs(block)) < 1e-4 else 0
            if quiet >= threshold:
                return
            yield block
