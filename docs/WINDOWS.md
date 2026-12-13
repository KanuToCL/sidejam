# Windows ZIP guide

[Download the Windows build](https://github.com/KanuToCL/sidejam/releases/latest) · [First jam](START-HERE.txt) · [Build from source](BUILD.md)

Choose **Sidejam-0.2.0-windows-x64.zip** under Assets, not GitHub's automatic
“Source code” downloads. It includes the native engine, effects, UI and two
practice loops. It's an unsigned ZIP, not a system installer. Only use the
release from this repository. No administrator privileges are needed for
Sidejam itself.

## Before you start

- **Windows 11 x64** is the tested system. The native build targets CPUs with
  AVX2, FMA, F16C and BMI2, and NVIDIA GPUs with CUDA targets **sm_86, sm_89
  or sm_120a**. The RTX 5070 is the tested card. Other cards and VRAM sizes
  have not been independently verified.
- Install a current **NVIDIA driver** compatible with [CUDA 13.1](https://docs.nvidia.com/cuda/archive/13.1.1/cuda-toolkit-release-notes/index.html).
  No local CUDA Toolkit or developer tools are needed.
- You need Microsoft's [Visual C++ v14 x64 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170)
  and [Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/).
  Many Windows machines already have both.
- Use a writable **NTFS** folder, preferably with a short path, with around
  **8 GB free for Q8**. Adding FP16 later requires another 5.72 GB. These
  numbers describe disk space, not GPU memory.

## Verify and install

Download the matching `.zip.sha256` file from the same release. In PowerShell,
from your Downloads folder, compare the two digests before extracting:

```powershell
Get-FileHash .\Sidejam-0.2.0-windows-x64.zip -Algorithm SHA256 | Format-List
Get-Content .\Sidejam-0.2.0-windows-x64.zip.sha256
```

If they differ, do not run the archive. Extract the entire ZIP into its final
location. Double-click **setup.cmd**, review the
[model terms](https://huggingface.co/google/magenta-realtime-3#terms-of-use)
and confirm the download. Then double-click **start.cmd**.

The [setup script](../scripts/install-windows.cmd) verifies the SHA-256 of
[uv 0.11.7](https://github.com/astral-sh/uv/releases/tag/0.11.7), obtains
a private CPython 3.11.15 and installs the [hash-pinned Windows packages](../scripts/windows.lock)
from PyPI, including [cuBLAS](https://pypi.org/project/nvidia-cublas/13.2.1.1/)
and the [CUDA runtime](https://pypi.org/project/nvidia-cuda-runtime/13.1.80/).
It checks native startup before fetching the model from Hugging Face.
The app's dependencies live in `.runtime` and `.venv`. The library search
path change applies only to child processes. Local play works offline.

### Optional model choices

From the extracted folder in PowerShell, **instead** of double-clicking setup,
run one of these after reviewing the model terms:

| Command | Result |
| --- | --- |
| `.\setup.cmd q8` | Default 3.59 GB Q8 download |
| `.\setup.cmd f16` | Download the 5.72 GB FP16 model instead |
| `.\setup.cmd init` | Install dependencies only; put a trusted MRT3 GGUF in `Models\` |

### Upgrades and troubleshooting

- **Update:** close Sidejam, extract the new version into a different folder,
  copy your `Takes\`, `Models\` and `engine\mrt3.gguf` into their corresponding
  locations, then run setup. Do not copy virtual environments, DLLs or logs.
  Keep the old folder until the new one works.
- **Setup stopped:** read the first error, check disk space and network access
  to GitHub, Astral, PyPI and Hugging Face. Retry from PowerShell to keep the
  messages visible. Setup never replaces an existing mismatched model;
  move that file aside yourself before retrying.
- **Nothing appears:** run `.\.venv\Scripts\python.exe instrument.py` from
  PowerShell. If the engine stops, check `engine.log`, GPU driver and free VRAM.
  Redact personal paths and prompts before sharing logs.
- **Uninstall:** back up recordings and models first. Once the app is closed,
  the extracted directory contains the app and its private environment.

## Building a release archive

The packager reads the committed files from `HEAD`, not your installed app.
Build from the [pinned source and flags](BUILD.md) in a neutral build directory
outside any user profile. For the release build set
`CUDA_ARCHITECTURES=86-real;89-real;120a-real` and add
`-DENGINE_ENABLE_NATIVE_CPU=OFF -DGGML_AVX2=ON -DGGML_AVX512=OFF` to CMake.
Check the license inventory when updating the engine.

```powershell
python scripts/package_windows.py --cli engine/audiocpp_cli.exe --dsp dsp/jamfx.dll --output dist
```

Check the resulting ZIP and checksum, then test setup and inference from a
fresh extraction. Never include your model, a personal take, a local CUDA
DLL or build directories in an uploaded release.
