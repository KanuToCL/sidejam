"""The Windows ZIP must not change the process-wide DLL search path."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from engine import engine_environment


class PrivateRuntimeTests(TestCase):
    def test_child_gets_private_cuda_but_parent_stays_unchanged(self):
        with TemporaryDirectory() as folder, patch("engine.CUDA_RUNTIME", Path(folder)):
            before = dict(os.environ)
            env = engine_environment(live=True)
            self.assertEqual(env["PATH"].split(os.pathsep)[0], folder)
            self.assertEqual(env["LOCAL_MRT3_PIPE"], "1")
            self.assertEqual(os.environ, before)

    def test_source_build_keeps_path_and_clears_stream_flag(self):
        with (
            TemporaryDirectory() as folder,
            patch("engine.CUDA_RUNTIME", Path(folder) / "missing"),
            patch.dict(os.environ, {"LOCAL_MRT3_PIPE": "1"}),
        ):
            env = engine_environment()
            self.assertEqual(env["PATH"], os.environ["PATH"])
            self.assertNotIn("LOCAL_MRT3_PIPE", env)
