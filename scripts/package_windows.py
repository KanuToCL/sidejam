"""Assemble the Windows download from tracked release files and two native builds."""

import argparse
import hashlib
import io
from pathlib import Path
import re
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    "VERSION", "LICENSE", "NOTICE", "licenses", "ui", "pipe.patch",
    "audio_io.py", "audio_devices.py", "wasapi.py", "effects.py", "engine.py",
    "instrument.py", "live.py", "metronome.py",
    "models.py", "performance.py", "start.cmd", "Chords.wav", "Bass - 100 BPM.wav",
    "scripts/install-windows.cmd", "scripts/check-windows.py",
    "scripts/windows.lock", "scripts/prepare.py", "docs/START-HERE.txt",
)
RENAME = {
    "scripts/install-windows.cmd": "setup.cmd",
    "docs/START-HERE.txt": "START-HERE.txt",
}


def source_files():
    # Avoid walking the working tree: no dotfiles, takes, local settings or weights.
    bundle = subprocess.check_output(
        ["git", "archive", "--format=zip", "HEAD", "--", *SOURCES], cwd=ROOT
    )
    with ZipFile(io.BytesIO(bundle)) as archive:
        for item in archive.infolist():
            if item.is_dir():
                continue
            name = RENAME.get(item.filename, item.filename)
            data = archive.read(item)
            if name.endswith((".cmd", ".txt")) and not name.startswith("licenses/"):
                data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            yield name, data


def checked_binary(path):
    data = path.read_bytes()
    if not data.startswith(b"MZ"):
        raise ValueError(f"{path.name} is not a Windows binary")
    folded = data.lower()
    for token in ("\\users\\", "/users/", "\\documents\\", "/home/", "github_pat_"):
        if any(token.encode(codec) in folded for codec in ("ascii", "utf-16le")):
            raise ValueError(f"Possible private path in {path.name}. Use a neutral build path.")
    return data


def package(cli, dsp, output):
    files = dict(source_files())
    version = files["VERSION"].decode("ascii").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Invalid release version")
    files["engine/audiocpp_cli.exe"] = checked_binary(cli)
    files["dsp/jamfx.dll"] = checked_binary(dsp)
    output.mkdir(parents=True, exist_ok=True)
    target = output / f"Sidejam-{version}-windows-x64.zip"
    checksum = target.with_suffix(".zip.sha256")
    if checksum.exists():
        raise FileExistsError(checksum)
    with ZipFile(target, "x") as archive:
        for name, data in sorted(files.items()):
            item = ZipInfo(f"Sidejam-{version}/{name}")
            archive.writestr(item, data, compress_type=ZIP_DEFLATED)
    with target.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    checksum.write_text(f"{digest}  {target.name}\n", encoding="ascii", newline="\n")
    print(f"{len(files)} files: {target.name}  SHA256: {digest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", type=Path, required=True)
    parser.add_argument("--dsp", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    package(**vars(parser.parse_args()))
