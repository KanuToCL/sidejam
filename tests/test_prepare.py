"""Setup is safe to repeat and only publishes complete, verified files."""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

from scripts.prepare import download, initialize


class SetupTests(unittest.TestCase):
    def setUp(self):
        cache = TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.root = Path(cache.name)
        self.source = self.root / "source.gguf"
        self.model = self.root / "model.gguf"
        self.data = b"small download fixture"
        self.source.write_bytes(self.data)
        self.digest = hashlib.sha256(self.data).hexdigest()

    def fetch(self, digest=None):
        download(self.source.as_uri(), self.model, len(self.data), digest or self.digest)

    def test_silent_primer(self):
        initialize(self.root)
        initialize(self.root)
        with wave.open(str(self.root / "engine/init.wav"), "rb") as stream:
            self.assertEqual(stream.getparams()[:4], (1, 2, 48000, 4800))
            self.assertEqual(stream.readframes(4800), bytes(9600))

    def test_verified_model_reused_offline(self):
        self.fetch()
        self.source.unlink()
        self.fetch()
        self.assertEqual(self.model.read_bytes(), self.data)

    def test_corrupt_download_is_not_installed(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.fetch("0" * 64)
        self.assertFalse(self.model.exists())
        self.assertEqual(list(self.root.glob("*.part")), [])

    def test_wrong_local_file_is_preserved(self):
        self.model.write_bytes(b"other model")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            self.fetch()
        self.assertEqual(self.model.read_bytes(), b"other model")
