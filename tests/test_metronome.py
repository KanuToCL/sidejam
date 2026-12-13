"""Device-free checks of the metronome's transport clock, controls and stereo mix."""

from fractions import Fraction
from math import ceil
from unittest import TestCase

import numpy as np

from metronome import Metronome


def spec(**changes):
    return (
        dict(
            enabled=True,
            bpm=120,
            beats=4,
            unit=4,
            division=1,
            accent=True,
            tone="wood",
            level=-18,
        )
        | changes
    )


def clock(rate=48000, **changes):
    click = Metronome()
    click.update(spec(**changes))
    click.prepare(rate)
    return click


def render(click, frames):
    output = np.zeros((frames, 2), dtype="f")
    click.process(output)
    return output


def onsets(output):
    active = output[:, 0] != 0
    return np.flatnonzero(active & ~np.r_[False, active[:-1]])


class ClockTests(TestCase):
    def test_fractional_triplets_are_block_independent(self):
        for rate in (44100, 44117, 48000):
            with self.subTest(rate=rate):
                settings = dict(bpm=137.3, division=3, beats=7, unit=8)
                click = clock(rate, **settings)
                self.assertEqual((click.beat, click.pulse), (0, 0))
                length = 4 * rate
                audio = np.zeros((length, 2), dtype="f")
                for start in range(0, length, 137):
                    click.process(audio[start : start + 137])
                # Reference: exact rational seconds; a pulse never precedes its time.
                interval = Fraction(60, 1) / Fraction("137.3") / 3
                expected = [
                    ceil(i * rate * interval) for i in range(ceil(4 / interval))
                ]
                np.testing.assert_array_equal(onsets(audio), expected)
                self.assertEqual((click.beat, click.pulse), (3, 10))
                np.testing.assert_array_equal(
                    audio, render(clock(rate, **settings), length)
                )

    def test_disabled_transport_keeps_phase_over_two_hours(self):
        rate = 44100
        click = clock(rate, enabled=False, bpm=119.7)
        silence = np.full((65536, 2), 1.1, dtype="f")
        elapsed = rate * 7200 + 113
        blocks, remainder = divmod(elapsed, len(silence))
        for _ in range(blocks):
            click.process(silence)
        click.process(silence[:remainder])
        self.assertTrue(np.all(silence == np.float32(1.1)))
        self.assertEqual((click.beat, click.pulse), (0, 0))
        click.update(spec(bpm=119.7))
        period = rate * 60 / Fraction("119.7")
        index = ceil(elapsed / period)
        offset = ceil(index * period) - elapsed
        np.testing.assert_array_equal(onsets(render(click, offset + 1)), [offset])
        self.assertEqual((click.beat, click.pulse), (index % 4 + 1, 1))

    def test_tempo_change_preserves_fractional_beat_and_unit_is_a_label(self):
        click = clock()
        render(click, 12000)  # Half a beat at 120.
        click.update(spec(bpm=60, unit=16))
        # A half beat remains at 60, regardless of the new denominator.
        np.testing.assert_array_equal(onsets(render(click, 24001)), [24000])
        self.assertEqual((click.beat, click.pulse), (2, 2))
        click.update(spec(bpm=60, unit=2, division=4))
        np.testing.assert_array_equal(onsets(render(click, 12000))[1:], [11999])
        self.assertEqual((click.beat, click.pulse), (2, 2))

    def test_reset_cuts_tail_and_reanchors_once(self):
        click = clock()
        first = render(click, 211)
        click.reset()
        render(click, 0)
        self.assertEqual(click.pulse, 1)
        np.testing.assert_array_equal(render(click, 211), first)
        self.assertEqual((click.beat, click.pulse), (1, 2))
        render(click, 97)
        self.assertEqual(click.pulse, 2)


class ClickTests(TestCase):
    def test_accents_meter_and_timbres(self):
        bursts = []
        for name in ("wood", "click", "beep"):
            click = clock(tone=name, beats=3, division=2)
            audio = render(click, 7 * 12000)
            np.testing.assert_array_equal(audio[:, 0], audio[:, 1])
            peaks = np.max(np.abs(audio[:, 0].reshape(7, -1)), axis=1)
            # Peak is normalized before float32 scaling; allow two ULPs at -18 dB.
            self.assertAlmostEqual(float(peaks[0]), 10 ** (-18 / 20), delta=3e-8)
            self.assertGreater(peaks[0], peaks[2])
            self.assertGreater(peaks[2], peaks[1])
            self.assertEqual(peaks[0], peaks[6])
            self.assertLess(abs(audio[0, 0]), 0.001)
            bursts.append(audio[:1500])
        for i in range(3):
            self.assertFalse(np.array_equal(bursts[i], bursts[i - 1]))
        plain = render(clock(accent=False), 48000)
        np.testing.assert_array_equal(plain[:24000], plain[24000:])

    def test_mute_and_disable_cancel_tail_without_clipping(self):
        for setting in ({"enabled": False}, {"level": -60}):
            with self.subTest(setting=setting):
                click = clock()
                render(click, 17)
                click.update(spec(**setting))
                data = np.full((100, 2), -1.05, dtype="f")
                click.process(data)
                self.assertTrue(np.all(data == np.float32(-1.05)))
                click.update(spec())
                self.assertFalse(render(click, 200).any())

    def test_mix_is_additive_and_only_limits_touched_samples(self):
        dry = np.full((1920, 2), [0.35, -0.3], dtype="f")
        actual = dry.copy()
        clock().process(actual)
        np.testing.assert_array_equal(actual, dry + render(clock(), len(dry)))
        loud = np.full((1920, 2), [1.01, -1.01], dtype="f")
        clock(level=0).process(loud)
        self.assertEqual(np.abs(loud[:500]).max(), np.float32(0.98))
        np.testing.assert_array_equal(loud[-1], np.array([1.01, -1.01], dtype="f"))


class ValidationTests(TestCase):
    def test_settings_are_atomic_and_immutable(self):
        click = clock()
        original = spec()
        click.update(original)
        original["enabled"] = False
        for bad in (
            {},
            spec(enabled=1),
            spec(accent=0),
            spec(bpm=float("nan")),
            spec(bpm=30.05),
            spec(bpm=29.9),
            spec(bpm=300.1),
            spec(beats=True),
            spec(beats=13),
            spec(unit=3),
            spec(division=0),
            spec(division=5),
            spec(tone="snare"),
            spec(level=-60.1),
            spec(level=1),
            spec(level=float("inf")),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                click.update(bad)
        np.testing.assert_array_equal(render(click, 1200), render(clock(), 1200))

    def test_no_implicit_prepare_or_invalid_buffers(self):
        click = Metronome()
        with self.assertRaises(RuntimeError):
            render(click, 2)
        with self.assertRaises(ValueError):
            click.prepare(0)
        click.prepare(44100)
        self.assertFalse(render(click, 200).any())  # Opt in only.
        readonly = np.empty((20, 2), dtype="f")
        readonly.flags.writeable = False
        for block in (np.empty((5, 2)), np.empty(10, dtype="f"), readonly):
            with self.assertRaises(ValueError):
                click.process(block)
