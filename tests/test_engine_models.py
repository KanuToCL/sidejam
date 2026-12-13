"""Model forwarding and GB10 preflight. No GPU or SSH connection needed."""

import io
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

import engine

SETTINGS = ("warm jazz; $HOME", "bass", 42)
SHELL = shutil.which("sh") or Path("C:/Program Files/Git/bin/bash.exe")


class ModelTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.path = self.home / "Musician's $echo ; test.gguf"
        self.path.write_bytes(b"selected")
        self.settings = (*SETTINGS, self.path)

    def test_native_model_for_render_and_stream(self):
        proc = Mock(stdout=io.BytesIO(b"MRT3_READY\n"), returncode=0)
        proc.poll.return_value = 0
        with (
            patch("engine.process") as run,
            patch("engine.exchange"),
            patch("engine.read"),
        ):
            run.return_value.__enter__.return_value = proc
            engine.render(self.settings, self.home, None, 1, Event())
            with engine.streaming(self.settings):
                pass
        self.assertEqual(len(run.call_args_list), 2)
        for call in run.call_args_list:
            argv = call.args[0]
            self.assertEqual(argv[argv.index("--model") + 1], str(self.path))
            self.assertNotIn("--session-option", argv)

    def test_default_on_gb10_uses_existing_install(self):
        with patch("engine._fingerprint", return_value=(8, "0" * 64)):
            args, model = engine._ssh_command("studio", engine.command(*SETTINGS), None)
        self.assertEqual(model, "mrt3.gguf")
        self.assertIn("--model mrt3.gguf", args[-1])

    def test_cancel_before_connect(self):
        stop = Event()
        stop.set()
        with patch("engine.process") as run, self.assertRaises(InterruptedError):
            with engine.streaming(self.settings, "studio", stop):
                self.fail("Opened after stop")
        run.assert_not_called()

    def test_actionable_errors_and_no_fallback(self):
        for error in (b"MRT3_MISSING", b"MRT3_MISMATCH"):
            with self.subTest(error=error), patch("engine.process") as run:
                proc = run.return_value.__enter__.return_value
                proc.stdout = io.BytesIO(error + b"\n")
                with self.assertRaisesRegex(RuntimeError, r"~/mrt3-local/Models/"):
                    with engine.streaming(self.settings, "studio"):
                        self.fail("Model mismatch should block streaming")
                run.assert_called_once()

    @skipUnless(Path(SHELL).is_file(), "Needs a local POSIX shell")
    def test_remote_script_against_temporary_local_fixture(self):
        base = self.home / "mrt3-local"
        models = base / "Models"
        models.mkdir(parents=True)
        remote = models / self.path.name
        script = base / "audiocpp_cli"
        script.write_bytes(b'#!/bin/sh\nprintf "%s\\n" "$@"\n')
        script.chmod(0o700)
        args, _ = engine._ssh_command("studio", engine.command(*self.settings), None)
        self.assertNotIn(str(self.home), args[-1])

        def preflight():
            return subprocess.run(
                [SHELL, "-c", 'HOME="$PWD"; ' + args[-1]],
                cwd=self.home,
                text=True,
                capture_output=True,
                timeout=10,
            )

        self.assertEqual(preflight().stdout.strip(), "MRT3_MISSING")
        for data in (b"partial", b"replaced"):
            remote.write_bytes(data)
            self.assertEqual(preflight().stdout.strip(), "MRT3_MISMATCH")
        remote.write_bytes(self.path.read_bytes())
        result = preflight()
        self.assertEqual(result.returncode, 0, result.stderr)
        argv = result.stdout.splitlines()
        self.assertEqual(argv[argv.index("--model") + 1], "Models/" + self.path.name)
        self.assertEqual(argv[argv.index("--text") + 1], SETTINGS[0])
