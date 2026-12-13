"""The monitor path must never be audible in Magenta's input."""

from contextlib import nullcontext
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

import numpy as np
from audio_io import OutputRoute
from effects import PlaybackFX, BYPASS
from live import jam

WET = [1000, 3, 1, 100, 0.5, 0.4, 1, 1, 1.8, 0.4]


class ReturnTests(unittest.TestCase):
    def test_delayed_echo_survives_end_of_take(self):
        with PlaybackFX().open(48000) as fx:
            self.assertEqual(list(fx.tails()), [])
            delay = [1000, 0, 1, 200, 0, 0.5, 0, 0, 1, 0]
            fx.update(dict(monitor=False, jam=delay, mic=list(BYPASS)))
            last = np.zeros((1920, 2), "f")
            last[-1] = 0.25
            fx.process(last)
            tail = np.vstack([block.copy() for block in fx.tails()])
            self.assertEqual(np.argmax(tail[:, 0]), 9599)
            self.assertEqual(tail[9599, 0], 0.125)

    def test_mic_is_an_independent_tap_and_defaults_off(self):
        dry = np.zeros(1920, "f")
        dry[10] = 0.4
        original = dry.copy()
        buf = np.zeros((1920, 2), "f")
        with PlaybackFX().open(48000) as fx:
            fx.process(buf, dry)
            self.assertFalse(buf.any())
            fx.update(dict(monitor=True, mic=WET, jam=list(BYPASS)))
            fx.process(buf, dry)
            self.assertTrue(buf.any())
            self.assertFalse(np.array_equal(buf[:, 0], dry))
            np.testing.assert_array_equal(dry, original)
            fx.update(dict(monitor=False, mic=WET, jam=list(BYPASS)))
            buf.fill(0)
            fx.process(buf, dry)
            self.assertFalse(buf.any())

    def test_dry_send_is_bit_identical_with_and_without_fx(self):
        # A single callback contains both dry sources. Capture what crosses
        # the engine boundary; neither a speaker nor a GPU is opened.
        mic = np.full((1920, 2), 0.12, "f")
        loop = np.linspace(0, 0.5, 1920, dtype="f")
        timing = SimpleNamespace(inputBufferAdcTime=0, outputBufferDacTime=0)

        def run(post):
            stop = Event()
            proc = Mock()
            proc.poll.return_value = None
            transmitted = []
            out = np.empty((1920, 4), "f")

            def device(callback, **kwargs):
                callback(mic, out, 1920, timing, None)
                return nullcontext(SimpleNamespace(active=True))

            def capture(_, data):
                transmitted.append(data.copy())
                stop.set()

            with (
                patch("live.streaming", return_value=nullcontext(proc)),
                patch("live.sd.check_output_settings"),
                patch("live.sd.query_devices", return_value={"max_input_channels": 2}),
                patch("live.sd.Stream", side_effect=device),
                patch("live.send_frame", side_effect=capture),
                patch("live.receive_frame", return_value=np.zeros((1920, 2), "f")),
            ):
                jam(
                    (),
                    (0, 48000),
                    OutputRoute(1, 48000, 4),
                    6,
                    "",
                    stop,
                    lambda _: None,
                    loop=loop,
                    post=post,
                )
            self.assertTrue(stop.wait(1))
            self.assertFalse(out[:, 2:].any())
            return transmitted[0], out

        dry, base = run(None)
        with PlaybackFX().open(48000) as fx:
            fx.update(dict(monitor=True, mic=WET, jam=WET))
            wet, processed = run(fx)
        np.testing.assert_array_equal(wet, dry)
        self.assertTrue(np.all(dry >= 0.12))
        self.assertGreater(float(dry.max()), 0.4)
        self.assertFalse(np.array_equal(base, processed))
