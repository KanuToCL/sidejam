@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
call :install "%~1"
set "result=%errorlevel%"
popd
exit /b %result%

:install
set "package=%~1"
if "%package%"=="" set "package=q8"
if not "%package%"=="init" if not "%package%"=="q8" if not "%package%"=="f16" (
  echo Usage: setup.cmd [q8^|f16^|init]
  exit /b 1
)
if not "%package%"=="init" (
  echo Sidejam will fetch a CC BY 4.0 MRT3 model from Hugging Face if missing.
  echo Model terms: https://huggingface.co/google/magenta-realtime-3#terms-of-use
)
set "python=.venv\Scripts\python.exe"
if not exist "%python%" call :env || exit /b 1
"%python%" -m pip install --disable-pip-version-check -r requirements.txt || exit /b 1
call scripts\build-windows.cmd || exit /b 1
"%python%" scripts\prepare.py "%package%" || exit /b 1
echo Sidejam is ready. Run start.cmd to open it.
exit /b 0

:env
py -3.11 -V >nul 2>&1
if not errorlevel 1 (
  py -3.11 -m venv .venv
  exit /b
)
python -c "import sys; sys.exit(sys.version_info[:2] != (3, 11))" >nul 2>&1 || (
  echo Install Python 3.11 x64 with the Python launcher or add it to PATH. >&2
  exit /b 1
)
python -m venv .venv
exit /b
