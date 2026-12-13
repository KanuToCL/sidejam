"""Numerical checks of jamfx.dll's public C ABI; no GPU or audio device."""

import ctypes as ct
from pathlib import Path
import sys
from unittest import TestCase, skipUnless

import numpy as np

DLL = Path(__file__).resolve().parents[1] / "dsp" / "jamfx.dll"
RATES = (44100, 48000)


def controls(*, gain=0, delay=0, pingpong=False, reverb=0, plate=False, decay=1):
    # EQ Hz/dB/Q, delay ms/feedback/mix/mode, reverb type/seconds/mix.
    return np.array(
        [1000, gain, 2, 100, 0.5, delay, pingpong, plate, decay, reverb], "f"
    )


def impulse(rate, seconds=1):
    audio = np.zeros((rate * seconds, 2), "f")
    audio[rate // 10, 0] = 0.25  # leave 100 ms to settle before excitation
    return audio


def rms(audio):
    return np.sqrt(np.mean(np.square(audio, dtype=np.float64)))


@skipUnless(sys.platform == "win32", "Native Windows FX build required")
class NativeDspTests(TestCase):
    @classmethod
    def setUpClass(cls):
        lib = cls.lib = ct.CDLL(str(DLL))
        lib.fx_create.argtypes = [ct.c_int]
        lib.fx_create.restype = ct.c_void_p
        lib.fx_destroy.argtypes = [ct.c_void_p]
        lib.fx_destroy.restype = None
        floats = np.ctypeslib.ndpointer(dtype=np.float32, flags="C_CONTIGUOUS")
        lib.fx_process.argtypes = [ct.c_void_p, floats, ct.c_int, floats]
        lib.fx_process.restype = None

    def render(self, rate, source, params, block=None):
        state = self.lib.fx_create(rate)
        self.assertTrue(state)
        try:
            data = source.copy(order="C")
            step = block or len(data)
            for start in range(0, len(data), step):
                samples = data[start : start + step]
                self.lib.fx_process(state, samples, len(samples), params)
        finally:
            self.lib.fx_destroy(state)
        self.assertTrue(np.isfinite(data).all())
        return data

    def test_exact_bypass_and_block_boundaries(self):
        for rate in RATES:
            with self.subTest(rate=rate):
                data = (
                    np.random.default_rng(42).uniform(-0.2, 0.2, (rate, 2)).astype("f")
                )
                dry = self.render(rate, data, controls(), block=193)
                self.assertEqual(dry.tobytes(), data.tobytes())
                wet = controls(gain=4, delay=0.35, pingpong=True, reverb=0.45)
                whole = self.render(rate, data, wet)
                split = self.render(rate, data, wet, block=193)
                # Irregular block boundaries should change at most a few float32 ULPs
                # at full scale, including near output zero crossings.
                np.testing.assert_allclose(
                    whole, split, atol=8 * np.finfo("f").eps, rtol=0
                )

    def test_peaking_eq_center_and_passband(self):
        for rate in RATES:
            t = np.arange(rate // 2, dtype="d")[:, None] / rate
            data = (0.1 * np.sin(2 * np.pi * t * [1000, 80])).astype("f")
            for gain in (-6, 6):
                with self.subTest(rate=rate, gain=gain):
                    out = self.render(rate, data, controls(gain=gain))
                    # Measure complete periods after 250 ms of settling. Allow 0.1 dB
                    # for single-precision filtering and the finite off-band skirt.
                    for channel, expected in enumerate((gain, 0)):
                        region = (slice(rate // 4, None), channel)
                        db = 20 * np.log10(rms(out[region]) / rms(data[region]))
                        self.assertAlmostEqual(db, expected, delta=0.1)

    def test_bypass_clears_previous_audio_on_reenable(self):
        # A mic monitor muted between notes must not replay old echoes when
        # switched back on. Bypass for only 1 ms, far less than the delay.
        rate = 48000
        state = self.lib.fx_create(rate)
        self.assertTrue(state)
        self.addCleanup(self.lib.fx_destroy, state)
        wet = controls(gain=6, delay=0.5, reverb=0.5)
        source = impulse(rate)[: rate // 10 + 1]
        self.lib.fx_process(state, source, len(source), wet)
        self.assertGreater(abs(source[-1, 0]), 0)
        dry = np.full((48, 2), 0.125, dtype="f")
        self.lib.fx_process(state, dry, len(dry), controls())
        np.testing.assert_array_equal(dry, 0.125)
        silence = np.zeros((rate // 2, 2), "f")
        self.lib.fx_process(state, silence, len(silence), wet)
        self.assertFalse(silence.any())

    def test_100_ms_delay_and_pingpong(self):
        for rate in RATES:
            period = rate // 10
            for pingpong in (False, True):
                with self.subTest(rate=rate, pingpong=pingpong):
                    data = impulse(rate)
                    out = self.render(
                        rate, data, controls(delay=0.5, pingpong=pingpong)
                    )
                    # The 50% wet send is a straight stereo tap, or a mono sum
                    # averaged into the left pingpong tap. 50% feedback halves it.
                    level = 0.25 * 0.5 * (0.5 if pingpong else 1)
                    for n in range(1, 4):
                        center = period * (n + 1)
                        half = period // 2
                        echo = abs(out[center - half : center + half])
                        sample, side = np.unravel_index(echo.argmax(), echo.shape)
                        # One sample permits nearest vs truncated delay conversion.
                        self.assertLessEqual(abs(sample - half), 1)
                        self.assertEqual(side, (n - 1) % 2 if pingpong else 0)
                        # Allow a few float32 rounding steps even after feedback.
                        self.assertAlmostEqual(echo.max(), level, delta=1e-6)
                        self.assertLess(echo[:, 1 - side].max(), 1e-6)
                        level *= 0.5

    def test_reverb_tails_are_distinct_bounded_and_decay(self):
        for rate in RATES:
            data = impulse(rate, seconds=3)
            tails = []
            for plate in (False, True):
                with self.subTest(rate=rate, plate=plate):
                    out = self.render(rate, data, controls(reverb=0.5, plate=plate))
                    self.assertLess(abs(out).max(), 1)
                    tail = out[rate // 5 : rate // 2]
                    level = rms(tail)
                    self.assertGreater(level, 1e-6)
                    # A 1 s decay should be well down by 2.4 s after excitation;
                    # require only 40 dB to allow different reverb topologies.
                    self.assertLess(rms(out[-rate // 2 :]), 0.01 * level)
                    tails.append(tail / level)
            if len(tails) == 2:
                # Normalization rules out a gain-only difference between modes.
                self.assertGreater(rms(tails[0] - tails[1]), 0.05)
