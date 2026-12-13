"""Verify the extracted Windows bundle without loading a model or opening audio."""

import ctypes
from pathlib import Path
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    for lib in ("msvcp140", "vcruntime140", "vcruntime140_1", "vcomp140"):
        try:
            ctypes.WinDLL(lib + ".dll")
        except OSError as exc:
            raise SystemExit(
                f"Missing {lib}.dll. Install the Microsoft Visual C++ x64 "
                "Redistributable from https://aka.ms/vc14/vc_redist.x64.exe "
                "and retry setup."
            ) from exc

    from engine import CUDA_RUNTIME, engine_environment
    from instrument import VERSION

    ctypes.WinDLL(str(root / "dsp/jamfx.dll"))
    for lib in ("cublas64_13", "cublasLt64_13", "cudart64_13"):
        if not (CUDA_RUNTIME / f"{lib}.dll").is_file():
            raise SystemExit(f"Missing {lib}.dll in the local runtime. Retry setup.")
    result = subprocess.run(
        [root / "engine/audiocpp_cli.exe", "--version"],
        env=engine_environment(),
        timeout=30,
    )
    if result.returncode:
        raise SystemExit("Engine failed to start. See START-HERE.txt.")
    print(f"Sidejam {VERSION}: Python, DSP and CUDA engine loaded.")


if __name__ == "__main__":
    main()
