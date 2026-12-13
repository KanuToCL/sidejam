"""Exercise monitoring without audio hardware or an engine.

LiveClickTests simulates delayed model frames; TakeClickTests checks file playback.
"""

from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import numpy as np

from audio_io import OutputRoute, RATE, save
from live import LiveMix, jam
from metronome import Metronome
from performance import Performance

BLOCK = RATE // 25
PHONES = OutputRoute(1, RATE, channels=4, first=2)


def click(enabled):
    return dict(
        enabled=enabled,
        bpm=120,
        beats=4,
        unit=4,
        division=1,
        accent=True,
        tone="wood",
        level=-18,
    )


class LiveClickTests(TestCase):
    def run_live(self, enabled):
        mix, clock = LiveMix(), Metronome()
        clock.update(click(enabled))
        stop, sent = Event(), Event()
        sends, outputs, meters = [], [], []
        timing = SimpleNamespace(inputBufferAdcTime=0, outputBufferDacTime=0)
        mic = np.full((BLOCK, 2), 0.125, "f")
        loop = np.full(BLOCK, 0.25, "f")
        stream = SimpleNamespace(active=True)

        def pump():
            buf = np.empty((BLOCK, 4), "f")
            stream.callback(mic, buf, BLOCK, timing, None)
            outputs.append(buf)
            meters.append(mix.peaks)
            self.assertTrue(sent.wait(2), "Missing model input")
            sent.clear()

        def open_stream(callback, **kwargs):
            stream.callback = callback
            pump()
            return nullcontext(stream)

        def send(_, data):
            sends.append(data.copy())
            sent.set()

        def receive(_):
            pump()
            if len(outputs) == 12:
                # With two blocks of latency, delaying this reply one more block
                # starves block 12 (480–520 ms), right on the second click.
                pump()
                stop.set()
            return np.full((BLOCK, 2), 0.125, "f")

        proc = Mock()
        proc.poll.return_value = None
        mute_fx = SimpleNamespace(process=lambda stereo, mic: stereo.fill(0))
        with (
            patch("live.sd") as sd,
            patch("live.streaming", return_value=nullcontext(proc)),
            patch("live.send_frame", side_effect=send),
            patch("live.receive_frame", side_effect=receive),
        ):
            sd.query_devices.return_value = {"max_input_channels": 2}
            sd.Stream.side_effect = open_stream
            try:
                jam(
                    (),
                    (0, RATE),
                    PHONES,
                    2,
                    "",
                    stop,
                    lambda _: None,
                    loop=loop,
                    mix=mix,
                    post=mute_fx,
                    metronome=clock,
                )
            finally:
                stop.set()
        self.assertEqual(mix.misses, 1)
        return np.stack(outputs), np.stack(sends), meters

    def test_only_selected_pair_clicks_even_on_a_missed_model_block(self):
        base, dry, peaks = self.run_live(False)
        out, sent, meters = self.run_live(True)
        np.testing.assert_array_equal(sent, dry)
        # A constant 0.125 mic plus a normalized loop at the default 0.32 gain.
        np.testing.assert_array_equal(dry, np.float32(0.125) + np.float32(0.32))
        self.assertEqual(meters, peaks)
        self.assertEqual(meters, [(float(dry.max()), 0.0)] * 13)
        self.assertFalse(out[:, :, :2].any())
        np.testing.assert_array_equal(base[:, :, 2:], np.float32(0.32))
        clicks = out[:, :, 2:] - base[:, :, 2:]
        # Beat two is halfway into the missed block. Both peaks should be
        # clearly above -40 dBFS, even for the quieter unaccented click.
        self.assertFalse(clicks[12, : BLOCK // 2].any())
        for block in (0, 12):
            self.assertTrue(np.all(np.max(np.abs(clicks[block]), axis=0) > 0.01))
        self.assertFalse(clicks[6].any())  # Between beats.


class TakeClickTests(TestCase):
    def test_mix_and_part_click_after_fx_but_not_in_files_or_fx_tails(self):
        with TemporaryDirectory() as root, patch("performance.TAKES", Path(root)):
            take = Path(root) / "take"
            take.mkdir()
            # Include a partial last block, then drain a tail past beat two.
            size = 2 * BLOCK + 37
            save(take / "Mix.wav", np.full((size, 2), 0.125, "f"))
            save(take / "Part.wav", np.full(size, -0.125, "f"))
            original = {p: p.read_bytes() for p in take.iterdir()}
            session = Performance(monitor=Mock())
            session.outputs["phones"] = PHONES
            for part in (False, True):
                for enabled in (False, True):
                    with self.subTest(part=part, enabled=enabled):
                        out = self.play(session, part, enabled)
                        self.assertFalse(out[:, :2].any())
                        self.assertFalse(out[size:].any())
                        for channel in (2, 3):
                            self.assertEqual(bool(out[:size, channel].any()), enabled)
                        self.assertEqual(
                            original, {p: p.read_bytes() for p in take.iterdir()}
                        )

    def play(self, session, part, enabled):
        def mute(samples):
            self.assertEqual(bool(samples[0, 0] < 0), part)
            samples.fill(0)

        session.fx = Mock()
        session.fx.open.return_value = nullcontext()
        session.fx.process.side_effect = mute
        session.fx.tails.return_value = [np.zeros((BLOCK, 2), "f")] * 12
        session.metronome.update(click(enabled))
        blocks = []
        output = SimpleNamespace(write=lambda x: blocks.append(x.copy()))
        with patch("performance.sd.OutputStream", return_value=nullcontext(output)):
            session._listen(dict(output="phones", take="take", part=part))
        self.assertEqual(len(blocks), 15)
        return np.vstack(blocks)
