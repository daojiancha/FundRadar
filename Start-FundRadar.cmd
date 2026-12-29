@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
title FundRadar
set "PYTHONUTF8=1"
echo FundRadar - First launch downloads dependencies. Keep this window open.
set "UV_PROJECT_ENVIRONMENT=.fundradar\runtime"
set "UV_SYSTEM_CERTS=true"
set "CACHE_DIR=.fundradar\bootstrap"
set "CPU=%PROCESSOR_ARCHITECTURE%"
if defined PROCESSOR_ARCHITEW6432 set "CPU=%PROCESSOR_ARCHITEW6432%"
if /i not "%CPU%"=="AMD64" (
    echo This launcher supports Windows x64.
    goto fail
)
if not "%~1"=="" if /i not "%~1"=="--check" if /i not "%~1"=="--ocr" if /i not "%~1"=="--agent" goto fail
set "SRC=https://files.pythonhosted.org/packages/dd/ef/ceeabf3631117f7354787d9fb1ffe943899e59ed4b887a696ed547e47e76/uv-0.13.9-py3-none-win_amd64.whl"
set "CHECKSUM=6a44b2ed8111d2f60d2b92627c5dccda3f7ed7570b18ce115e569cd68c28246b"
if not exist "%CACHE_DIR%" mkdir "%CACHE_DIR%" || goto fail
set "ARCHIVE=%CACHE_DIR%\uv-0.13.9-%CPU%.zip"
if exist "%ARCHIVE%" goto verify
"%SystemRoot%\System32\curl.exe" --fail --connect-timeout 15 --max-time 180 --silent --show-error --proto "=https" "%SRC%" -o "%ARCHIVE%.part" || goto fail
move /Y "%ARCHIVE%.part" "%ARCHIVE%" >nul || goto fail
:verify
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $sha=[System.Security.Cryptography.SHA256]::Create(); try { $hash=[BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($env:ARCHIVE))).Replace('-', '') } finally { $sha.Dispose() }; if ($hash -ne $env:CHECKSUM) { [Console]::Error.WriteLine('SHA256 mismatch'); exit 1 }" || goto fail
"%SystemRoot%\System32\tar.exe" -xf "%ARCHIVE%" -C "%CACHE_DIR%" uv-0.13.9.data/scripts/uv.exe || goto fail
if /i "%~1"=="--ocr" goto ocr
if not exist "%UV_PROJECT_ENVIRONMENT%\share\fundradar-ocr\chi_sim.traineddata" goto basic
:ocr
"%CACHE_DIR%\uv-0.13.9.data\scripts\uv.exe" sync --frozen --no-dev --python 3.12 --extra ocr || goto basic
"%UV_PROJECT_ENVIRONMENT%\Scripts\python.exe" -I tools\setup_ocr.py || echo OCR language data unavailable. Text PDFs are supported.
goto launch
:basic
"%CACHE_DIR%\uv-0.13.9.data\scripts\uv.exe" sync --frozen --no-dev --python 3.12 || goto fail
:launch
if /i "%~1"=="--agent" (
    "%UV_PROJECT_ENVIRONMENT%\Scripts\python.exe" -I -X utf8 -m fundradar.installer menu || goto fail
    pause
    popd
    exit /b 0
)
if /i "%~1"=="--check" (
    "%UV_PROJECT_ENVIRONMENT%\Scripts\python.exe" -I tools\check_launch.py || goto fail
) else (
    "%UV_PROJECT_ENVIRONMENT%\Scripts\fundradar.exe" ui --port 0 --open || goto fail
)
popd
exit /b 0
:fail
echo Setup failed. Check your network and Windows version. See README.md.
if /i not "%~1"=="--check" pause
popd
exit /b 1
