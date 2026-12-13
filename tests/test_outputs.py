"""Silent checks for first run, routing and take selection."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from audio_io import OutputRoute, devices, output_routes, play, save, saved_takes
from performance import Performance


class RoutingTests(TestCase):
    def test_wasapi_default_precedes_other_devices(self):
        hosts = [{"name": "MME"}, {"name": "Windows WASAPI", "default_input_device": 2}]
        endpoints = [
            dict(name=label, hostapi=i, max_input_channels=1, default_samplerate=44100)
            for label, i in [("Other API", 0), ("Line In", 1), ("Mic", 1)]
        ]
        with (
            patch("audio_io.sd.query_hostapis", return_value=hosts),
            patch("audio_io.sd.query_devices", return_value=endpoints),
        ):
            self.assertEqual(list(devices("input").values()), [(2, 44100), (1, 44100)])

    def test_four_channel_playback_keeps_other_pair_silent(self):
        samples = np.array([[0.5, -0.5], [0.25, 0.75]], dtype="f")
        with (
            patch("audio_io.devices", return_value={"Interface": (23, 48000)}),
            patch("audio_io.sd.query_devices", return_value={"max_output_channels": 4}),
            patch("audio_io.read", return_value=samples),
            patch("audio_io.sd.play") as start,
        ):
            main, cue = output_routes().values()
            play("test.wav", main)
            play("test.wav", cue)
        first, second = start.call_args_list
        self.assertEqual(first.kwargs["device"], 23)
        blank = np.zeros_like(samples)
        np.testing.assert_array_equal(first.args[0], np.hstack((samples * 0.55, blank)))
        np.testing.assert_array_equal(
            second.args[0], np.hstack((blank, samples * 0.55))
        )

    def test_reused_buffers_and_mono_source(self):
        buf = np.ones((2, 4), dtype="f")
        OutputRoute(23, 44100, 4, 2).write(buf, np.array([0.5, -0.5]))
        np.testing.assert_array_equal(buf, [[0, 0, 0.5, 0.5], [0, 0, -0.5, -0.5]])

    def test_stereo_device(self):
        buf = np.empty((1, 2), dtype="f")
        OutputRoute(25, 44100, 2).write(buf, np.array([[0.25, -0.25]]))
        np.testing.assert_array_equal(buf, [[0.25, -0.25]])


class TakeTests(TestCase):
    def test_first_boot_without_takes_or_ssh_host(self):
        with (
            TemporaryDirectory() as root,
            patch("performance.TAKES", Path(root) / "Takes"),
            patch("performance.devices", return_value={}),
            patch("performance.output_routes", return_value={}),
            patch.dict(os.environ, {"MRT3_SSH_HOST": " "}),
            patch("performance.Thread") as thread,
        ):
            session = Performance()
            self.assertEqual(session.takes, {})
            session.models["selected"] = object()
            with self.assertRaisesRegex(ValueError, "MRT3_SSH_HOST"):
                session.start(dict(mode="live", model="selected", remote=True))
            thread.assert_not_called()
            self.assertFalse(session.busy)

    def test_missing_engine_blocks_mic_take_before_capture(self):
        with (
            TemporaryDirectory() as root,
            patch("engine.BIN", Path(root)),
            patch("performance.devices", return_value={}),
            patch("performance.output_routes", return_value={}),
            patch("performance.Thread") as thread,
        ):
            session = Performance()
            session.models["selected"] = object()
            with self.assertRaisesRegex(ValueError, "audiocpp_cli"):
                session.start(dict(mode="mic", model="selected", remote=False))
            thread.assert_not_called()

    def test_restore_completed_mix_or_text_only_take(self):
        with TemporaryDirectory() as root:
            path = Path(root)
            earlier, later = path / "2026-12-01", path / "2026-12-02"
            earlier.mkdir()
            later.mkdir()
            samples = np.zeros(4800)
            save(earlier / "Part.wav", samples)
            save(later / "Input.wav", samples)
            save(later / "Part.wav", samples)
            self.assertEqual(saved_takes(path), {earlier.name: earlier / "Part.wav"})
            save(later / "Mix.wav", samples)
            self.assertEqual(
                list(saved_takes(path).values()),
                [later / "Mix.wav", earlier / "Part.wav"],
            )
