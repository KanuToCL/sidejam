"""Device changes, without touching hardware or changing the system default."""

from contextlib import nullcontext
from threading import get_ident
from unittest import TestCase
from unittest.mock import Mock, patch

from audio_devices import DeviceMonitor, Routes, _read_routes
from audio_io import OutputRoute
from performance import Performance


class EndpointTests(TestCase):
    def test_device_ids_survive_port_renumbering_but_distinguish_pairs(self):
        def scan(index, identity):
            outputs = {
                f"{index}  USB · {pair}": OutputRoute(index, 48000, 4, channel)
                for channel, pair in [(0, "1+2"), (2, "3+4")]
            }
            with (
                patch(
                    "audio_devices.devices", return_value={"Mic": (index + 1, 48000)}
                ),
                patch("audio_devices.output_routes", return_value=outputs),
                patch(
                    "audio_devices.endpoint_id",
                    side_effect=lambda i: identity[i - index],
                ),
            ):
                return _read_routes().snapshot()

        old = scan(2, ["phones", "webcam"])
        moved = scan(8, ["phones", "webcam"])
        replaced = scan(8, ["other", "different"])
        self.assertEqual(old["inputIds"], moved["inputIds"])
        self.assertNotEqual(moved["inputIds"], replaced["inputIds"])
        self.assertEqual(
            old["outputIds"]["2  USB · 3+4"], moved["outputIds"]["8  USB · 3+4"]
        )
        self.assertEqual(len(set(old["outputIds"].values())), 2)

    def test_only_changes_and_explicit_refresh_reset_the_driver(self):
        owners = []
        driver = Mock(_initialized=1)

        def change(count):
            owners.append(get_ident())
            self.assertNotEqual(driver._initialized, count)
            driver._initialized = count

        driver._initialize.side_effect = lambda: change(1)
        driver._terminate.side_effect = lambda: change(0)
        with (
            patch("audio_devices.sd", driver),
            patch("audio_devices.audio_worker", nullcontext),
            patch(
                "audio_devices.active_endpoints",
                side_effect=[{"a"}, {"a"}, {"b"}, {"b"}],
            ),
            patch(
                "audio_devices._read_routes",
                side_effect=["initial", "changed", "forced"],
            ),
        ):
            monitor = DeviceMonitor()
            try:
                self.assertEqual(monitor.refresh(), "initial")
                self.assertIsNone(monitor.refresh())
                self.assertEqual(monitor.refresh(), "changed")
                self.assertEqual(monitor.refresh(force=True), "forced")
            finally:
                monitor.close()
        self.assertEqual(owners[0], get_ident())
        self.assertEqual(len(set(owners[1:])), 1)
        self.assertNotEqual(owners[1], owners[0])
        self.assertEqual(driver._initialized, 0)
        self.assertEqual(driver._initialize.call_count, 3)


class TransportTests(TestCase):
    def test_no_rescan_during_live_recording_or_playback(self):
        monitor = Mock()
        session = Performance(monitor)
        session.busy = True
        self.assertIsNone(session.refresh_audio(True))
        session.close()
        session.close()
        self.assertIsNone(session.refresh_audio(True))
        monitor.refresh.assert_not_called()
        monitor.close.assert_called_once()

    def test_scan_failure_discards_invalid_indices_then_recovers(self):
        monitor = Mock()
        first = Routes({"Mic": (10, 44100)}, {}, {"Mic": "first"}, {})
        second = Routes({"New": (10, 48000)}, {}, {"New": "second"}, {})
        monitor.refresh.side_effect = [first, None, OSError("Unplugged"), second]
        session = Performance(monitor)
        self.assertEqual(session.refresh_audio()["inputs"], {"Mic": 44100})
        self.assertIsNone(session.refresh_audio())
        self.assertEqual(session.inputs, first.inputs)
        with self.assertRaises(OSError):
            session.refresh_audio(True)
        self.assertFalse(session.inputs)
        self.assertEqual(session.refresh_audio()["inputs"], {"New": 48000})
        self.assertNotIn("Mic", session.inputs)
