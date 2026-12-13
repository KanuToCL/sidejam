@echo off
rem Distributed as setup.cmd in the Windows ZIP. No admin or global Python install.
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
call :install "%~1"
set "result=%errorlevel%"
if not "%result%"=="0" echo Setup stopped. Check the message above and see START-HERE.txt.
if "%~1"=="" pause
popd
exit /b %result%

:install
set "package=%~1"
if "%package%"=="" set "package=q8"
if not "%package%"=="init" if not "%package%"=="q8" if not "%package%"=="f16" (
    echo Usage: setup.cmd [q8^|f16^|init]
    exit /b 1
)
for %%F in (engine\audiocpp_cli.exe dsp\jamfx.dll scripts\windows.lock) do (
    if not exist "%%F" (
        echo Missing %%F. Extract the full Sidejam Windows ZIP first.
        exit /b 1
    )
)
echo Sidejam for Windows x64
echo This sets up a private Python environment and NVIDIA libraries in this folder.
if not "%package%"=="init" (
    echo It also downloads a Magenta RealTime 3 model from Hugging Face.
    echo Review https://huggingface.co/google/magenta-realtime-3#terms-of-use
)
if "%~1"=="" (
    choice /m "Continue with the recommended Q8 model (3.59 GB)"
    if errorlevel 2 exit /b 1
)
if not exist ".runtime" mkdir ".runtime"
set "UV_CACHE_DIR=%CD%\.runtime\cache"
set "UV_PYTHON_INSTALL_DIR=%CD%\.runtime\python"
set "UV_PYTHON_INSTALL_REGISTRY=0"
set "UV_PYTHON_INSTALL_BIN=0"
set "UV_NO_CONFIG=1"
set "UV_NATIVE_TLS=1"
set "UV_PYTHON_PREFERENCE=only-managed"
set "uv=.runtime\uv.exe"
set "python=.venv\Scripts\python.exe"
echo [1/4] Checking setup tools...
call :bootstrap || exit /b 1
if not exist "%python%" (
    "%uv%" venv --python 3.11.15 .venv || exit /b 1
)
echo [2/4] Installing audio, interface and CUDA libraries...
"%uv%" pip install --python "%python%" --require-hashes -r scripts\windows.lock || exit /b 1
echo [3/4] Checking native components...
"%python%" scripts\check-windows.py || exit /b 1
echo [4/4] Preparing the model library...
"%python%" scripts\prepare.py "%package%" || exit /b 1
echo.
echo Sidejam is ready. Double-click start.cmd, then try Takes - Demo - Render take.
exit /b 0

:bootstrap
set "archive=.runtime\uv-0.11.7.zip"
set "digest=fe0c7815acf4fc45f8a5eff58ed3cf7ae2e15c3cf1dceadbd10c816ec1690cc1"
if not exist "%archive%" (
    curl.exe --fail --location --retry 2 --proto "=https" --proto-redir "=https" ^
        "https://github.com/astral-sh/uv/releases/download/0.11.7/uv-x86_64-pc-windows-msvc.zip" ^
        --output "%archive%.part" || exit /b 1
    move /y "%archive%.part" "%archive%" >nul || exit /b 1
)
powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $hash=[Security.Cryptography.SHA256]::Create().ComputeHash([IO.File]::ReadAllBytes($env:archive)); if ([BitConverter]::ToString($hash).Replace('-','') -ne $env:digest) { exit 1 }" || (
    echo Setup tool hash mismatch. Move .runtime\uv-0.11.7.zip aside and retry.
    exit /b 1
)
tar.exe -xf "%archive%" -C .runtime uv.exe || exit /b 1
exit /b 0
