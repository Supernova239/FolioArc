@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0.." || exit /b 1
if exist "runtime\python.exe" goto ready
if exist "runtime" (
  echo The runtime folder is incomplete. Please extract the release to a new folder.
  goto failed
)
set "STAGE=.folioarc-setup-%RANDOM%-%RANDOM%"
mkdir "%STAGE%" || goto failed
set "ARCHIVE=%STAGE%\python.tar.gz"
set "EXPECTED=93BF8E8C05EDE0077B197A29C99EBDAF253497F27190097494265150B4E70BA8"
echo [1/3] Downloading the Windows x64 Python runtime from Astral...
"%SystemRoot%\System32\curl.exe" --proto "=https" --proto-redir "=https" --fail --location --retry 2 --connect-timeout 25 --max-time 450 --output "%ARCHIVE%" "https://releases.astral.sh/github/python-build-standalone/releases/download/20260211/cpython-3.12.12%%2B20260211-x86_64-pc-windows-msvc-install_only_stripped.tar.gz"
if errorlevel 1 goto failed
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop';$s=[IO.File]::OpenRead([IO.Path]::GetFullPath($env:ARCHIVE));$h=[Security.Cryptography.SHA256]::Create();try{if([BitConverter]::ToString($h.ComputeHash($s)).Replace('-','') -ne $env:EXPECTED){throw 'Python checksum mismatch'}}finally{$s.Dispose();$h.Dispose()}"
if errorlevel 1 goto failed
echo [2/3] Extracting verified Python...
"%SystemRoot%\System32\tar.exe" -xzf "%ARCHIVE%" -C "%STAGE%"
if errorlevel 1 goto failed
echo [3/3] Installing verified wheels from PyPI...
"%STAGE%\python\python.exe" -B -I -m pip --isolated install --disable-pip-version-check --index-url https://pypi.org/simple --require-hashes --only-binary=:all: --no-compile --no-warn-script-location --progress-bar off --timeout 60 --retries 3 -r "tools\windows-py312.lock"
if errorlevel 1 goto failed
"%STAGE%\python\python.exe" -B -I -c "import tkinter,tomlkit,latex2mathml,pypdfium2,pypdf,matplotlib,win32com.client,lxml.etree,pdfminer.high_level; from PIL import Image"
if errorlevel 1 goto failed
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop';$base=[IO.Directory]::GetCurrentDirectory();$target=[IO.Path]::Combine($base,'runtime');if($env:STAGE -notmatch '^\.folioarc-setup-[0-9]+-[0-9]+$'){throw 'Invalid staging path'};[IO.Directory]::Move([IO.Path]::Combine($base,$env:STAGE,'python'),$target)"
if errorlevel 1 goto failed
del /q "%ARCHIVE%"
rmdir "%STAGE%"
:ready
popd
exit /b 0
:failed
echo Setup stopped. You can retry by opening FolioArc.cmd again.
popd
exit /b 1
