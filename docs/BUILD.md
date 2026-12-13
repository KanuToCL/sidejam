# Build Sidejam for Windows

Sidejam uses two native components: a CUDA process for Magenta RealTime 3
and a small CPU effects library for the playback mix. Build them once on the
machine that will run the app. No microphone, model weights or Python environment
are required for this step.

## What you need

- Windows x64, an NVIDIA GPU and a working NVIDIA driver.
- **Visual Studio 2022 Build Tools** with *Desktop development with C++*,
  the MSVC x64 compiler and a Windows SDK. The full IDE is optional.
- **NVIDIA CUDA Toolkit** for your GPU, including the compiler and cuBLAS.
  Point `CUDA_PATH` at the toolkit directory containing `bin\nvcc.exe`.
  The display driver alone is not enough.
- **Git for Windows**, **CMake** (3.24 or newer for native detection) and
  **Ninja** on `PATH`. Open a new terminal after installing the tools.

Reference configuration: GeForce RTX 5070, MSVC 14.44, CUDA Toolkit 13.1,
CMake 4.3.2 and Ninja 1.13. Other toolchain combinations aren't verified here.

## Compile

Close Sidejam first so Windows can replace its loaded binaries. From the
repository root in PowerShell:

```powershell
.\scripts\build-windows.cmd
```

The first run downloads source from GitHub and compiles CUDA kernels. Allow
several minutes. You can check the executable without loading a model:

```powershell
.\engine\audiocpp_cli.exe --version
```

Then return to the [Sidejam setup](../README.md) for Python dependencies, the model
and the live initialization WAV. To rebuild **only** the effects library,
see the [DSP notes](../dsp/README.md).

## How it works

1. The script locates MSVC using the Visual Studio Installer's `vswhere`
   (or uses an active x64 developer prompt). It fetches
   [audio.cpp at f79bb2c](https://github.com/0xShug0/audio.cpp/tree/f79bb2c67db7df83a09e56de37e550249d93c16b)
   into `.build\audio.cpp` and applies [pipe.patch](../pipe.patch).
2. The patch adds an opt-in streaming transport. With `LOCAL_MRT3_PIPE`
   set and a live audio request, the engine emits `MRT3_READY`, then exchanges
   40 ms blocks at 48 kHz: 1,920 mono float32 input samples for 1,920 stereo
   frames of interleaved float32 output. Sidejam enables this only for live
   operation. A stock CLI lacks this handshake.
3. CMake and Ninja build the Release CLI with CUDA and just the
   `magenta_realtime_3` model family. The script copies the executable and
   local CUDA runtime, cuBLAS and cuBLASLt DLLs to `engine\`, and compiles
   [fx.cpp](../dsp/fx.cpp) into `dsp\jamfx.dll`. These files and the
   `.build\` cache are ignored by Git.

## Rebuilds and troubleshooting

- **Repeat builds:** run the same command. It reuses the pinned checkout
  and compiled objects. If the patch, upstream revision, toolkit or checkout
  location changes, move `.build` aside and rerun. Keep `engine\` intact:
  it may also contain your model and initialization WAV.
- **Compiler not found:** check `where.exe cmake`, `where.exe ninja` and
  `& "$env:CUDA_PATH\bin\nvcc.exe" --version` in PowerShell. If MSVC isn't
  detected, run the build from the *x64 Native Tools Command Prompt for VS 2022*.
- **GPU not detected:** the default is `native`. To target a specific GPU,
  set `$env:CUDA_ARCHITECTURES = '120a-real'` before building. This example
  targets the RTX 5070, **not** every NVIDIA card. Choose an architecture
  supported by both the target GPU and your toolkit.
- **Out of memory during compilation:** set
  `$env:CMAKE_BUILD_PARALLEL_LEVEL = '2'` in PowerShell and run the build again.
  The default is eight parallel jobs.
- **Access denied while copying:** close any running app or CLI from this
  checkout, then rerun the build.
