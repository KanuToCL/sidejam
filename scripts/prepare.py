"""Create the silent stream primer and optionally fetch a pinned MRT3 package."""

import argparse
import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
import wave

ROOT = Path(__file__).resolve().parents[1]
REVISION = "fb49737d6362de908cd4528406252ca534791cd1"
BASE = f"https://huggingface.co/audio-cpp/Magenta-RealTime-3-GGUF/resolve/{REVISION}/"
PACKAGES = {
    "q8": (
        "magenta-rt3-base-q8_0.gguf",
        "engine/mrt3.gguf",
        3594652384,
        "a2446c79d8dac9d6558a8decefbc7f442008caf31c05ee1a744de0980ae5a429",
    ),
    "f16": (
        "magenta-rt3-base-f16.gguf",
        "Models/magenta-rt3-base-f16.gguf",
        5721034144,
        "1d0992e355bba5616544778e3eb311ee5aee06de7956ed64f3bc4da6031afedf",
    ),
}


def initialize(root):
    for directory in ("engine", "Models", "Takes"):
        (root / directory).mkdir(exist_ok=True)
    primer = root / "engine/init.wav"
    if not primer.exists():
        with wave.open(str(primer), "wb") as stream:
            stream.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
            stream.writeframes(bytes(4800 * 2))


def verify(path, size, digest):
    if path.stat().st_size == size:
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() == digest:
                return
    raise ValueError(f"{path.name}: size or SHA-256 mismatch")


def download(url, destination, size, digest):
    if destination.exists():
        print(f"Checking existing {destination.name} ...")
        verify(destination, size, digest)
        return
    print(f"Downloading {destination.name} ({size / 1e9:.2f} GB) from Hugging Face")
    temp = NamedTemporaryFile(dir=destination.parent, suffix=".part", delete=False)
    path = Path(temp.name)
    try:
        with temp, urlopen(url, timeout=90) as response:
            while block := response.read(4 * 1024**2):
                temp.write(block)
                if temp.tell() > size:
                    raise ValueError("Unexpected model size")
                print(f"\r{temp.tell() / size:5.1%}", end="", flush=True)
        print("\nChecking SHA-256 ...")
        verify(path, size, digest)
        # Both files are on the same volume. Never replace a concurrent install.
        destination.hardlink_to(path)
    finally:
        path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", choices=["init", *PACKAGES])
    args = parser.parse_args()
    initialize(ROOT)
    if args.package != "init":
        name, relative, size, digest = PACKAGES[args.package]
        download(BASE + name, ROOT / relative, size, digest)
        print(f"Verified {relative}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(f"Setup failed: {error}. Existing models are not overwritten.")
