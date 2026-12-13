@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0.." || exit /b 1
call :build
set "result=%errorlevel%"
popd
exit /b %result%

:build
set "pin=f79bb2c67db7df83a09e56de37e550249d93c16b"
set "src=.build\audio.cpp"
set "bin=.build\bin"
if not defined CUDA_ARCHITECTURES set "CUDA_ARCHITECTURES=native"
if not defined CMAKE_BUILD_PARALLEL_LEVEL set "CMAKE_BUILD_PARALLEL_LEVEL=8"

echo [1/4] Checking the Sidejam Windows x64 toolchain...
if not exist "%CUDA_PATH%\bin\nvcc.exe" (
    echo ERROR: Set CUDA_PATH to an installed NVIDIA CUDA Toolkit. See docs\BUILD.md. >&2
    exit /b 1
)
if /i not "%VSCMD_ARG_TGT_ARCH%"=="x64" (
    call :msvc || exit /b 1
)
set "runtime=%CUDA_PATH%\bin"
if exist "%CUDA_PATH%\bin\x64\cudart64_*.dll" set "runtime=%CUDA_PATH%\bin\x64"
set "libraries=cublas64 cublasLt64 cudart64"
for %%L in (%libraries%) do (
    if not exist "%runtime%\%%L_*.dll" (
        echo ERROR: Missing %%L_*.dll in "%runtime%". Install the CUDA runtime and cuBLAS. >&2
        exit /b 1
    )
)
set "PATH=%CUDA_PATH%\bin;%runtime%;%PATH%"
for %%T in (git cl cmake ninja nvcc) do (
    where %%T >nul 2>&1 || (
        echo ERROR: Missing %%T on PATH. See docs\BUILD.md. >&2
        exit /b 1
    )
)

echo [2/4] Preparing audio.cpp %pin%...
if not exist "%src%\.git" (
    git init -q "%src%" || exit /b 1
)
set "head_sha="
for /f %%H in ('git -C "%src%" rev-parse --verify HEAD 2^>nul') do set "head_sha=%%H"
if not defined head_sha (
    git -C "%src%" fetch --depth 1 https://github.com/0xShug0/audio.cpp.git %pin% || exit /b 1
    git -C "%src%" -c core.autocrlf=false -c core.longpaths=true checkout --detach %pin% || exit /b 1
) else if /i not "%head_sha%"=="%pin%" (
    echo ERROR: Unexpected audio.cpp revision. Move .build aside and retry. >&2
    exit /b 1
)
git -C "%src%" apply --reverse --check ..\..\pipe.patch >nul 2>&1
if errorlevel 1 (
    git -C "%src%" apply ..\..\pipe.patch || (
        echo ERROR: Cannot apply pipe.patch. Move .build aside and retry. >&2
        exit /b 1
    )
)

echo [3/4] Building the CUDA engine...
cmake -G Ninja -S "%src%" -B "%bin%" -DCMAKE_BUILD_TYPE=Release ^
    -DENGINE_ENABLE_CUDA=ON "-DCMAKE_CUDA_ARCHITECTURES=%CUDA_ARCHITECTURES%" ^
    -DAUDIOCPP_MODEL_SET=custom -DAUDIOCPP_MODELS=magenta_realtime_3 -DAUDIOCPP_DEPLOYMENT_BUILD=ON ^
    -DAUDIOCPP_BUILD_NATIVE_MODEL_MANAGER=OFF -DENGINE_ENABLE_CPU_ALL_VARIANTS=OFF ^
    -DENGINE_ENABLE_VULKAN=OFF -DGGML_CUDA_FA_ALL_QUANTS=OFF || exit /b 1
cmake --build "%bin%" --target audiocpp_cli || exit /b 1

echo [4/4] Building DSP and installing local binaries...
cl /nologo /std:c++17 /EHsc /MT /O2 /W4 /LD dsp\fx.cpp /Fo.build\fx.obj ^
    /link /OUT:.build\jamfx.dll /IMPLIB:.build\jamfx.lib || exit /b 1
if not exist engine (
    mkdir engine || exit /b 1
)
for %%L in (%libraries%) do (
    copy /y "%runtime%\%%L_*.dll" engine\ >nul || exit /b 1
)
copy /y "%bin%\bin\audiocpp_cli.exe" engine\ >nul || exit /b 1
copy /y .build\jamfx.dll dsp\ >nul || exit /b 1
echo Sidejam: built engine\audiocpp_cli.exe and dsp\jamfx.dll.
exit /b 0

:msvc
set "vswhere=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "vs="
if exist "%vswhere%" for /f "delims=" %%V in ('"%vswhere%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath') do set "vs=%%V"
if not defined vs (
    echo ERROR: Install the Visual Studio C++ build tools or use an x64 Developer Prompt. >&2
    exit /b 1
)
call "%vs%\VC\Auxiliary\Build\vcvars64.bat"
exit /b %errorlevel%
