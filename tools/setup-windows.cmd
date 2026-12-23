@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0.." || exit /b 1
if exist "runtime\python.exe" goto ready
if exist "runtime" (
  echo Existing runtime is incomplete. Please extract the ZIP to a new writable folder.
  goto failed
)
if not exist "offline\python.tar.gz" (
  echo Offline files missing. Extract the entire Windows x64 release ZIP. See README.md for source installs.
  goto failed
)
if not exist "offline\wheels\*.whl" goto failed
set "STAGE=.folioarc-setup-%RANDOM%-%RANDOM%-%RANDOM%"
mkdir "%STAGE%" || goto failed
set "ARCHIVE=offline\python.tar.gz"
set "PIP_CONFIG_FILE=NUL"
set "PYTHONHOME="
set "PYTHONPATH="
echo [1/3] Verifying bundled Python...
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop';$expected=([IO.File]::ReadAllText('tools\windows-runtime.lock') -split '\s+')[0];$file=[IO.File]::OpenRead($env:ARCHIVE);$sha=[Security.Cryptography.SHA256]::Create();try{$digest=[BitConverter]::ToString($sha.ComputeHash($file)).Replace('-','')}finally{$file.Dispose();$sha.Dispose()};if($expected -notmatch '^[a-f0-9]{64}$' -or $digest -ne $expected){throw 'Python checksum mismatch'}"
if errorlevel 1 goto failed
echo [2/3] Extracting private Python...
"%SystemRoot%\System32\tar.exe" -xzf "%ARCHIVE%" -C "%STAGE%"
if errorlevel 1 goto failed
echo [3/3] Installing verified packages offline...
"%STAGE%\python\python.exe" -B -I -m pip --isolated install --no-index --find-links "offline\wheels" --no-cache-dir --disable-pip-version-check --require-hashes --only-binary=:all: --no-compile --no-warn-script-location --progress-bar off -r "tools\windows-py312.lock"
if errorlevel 1 goto failed
"%STAGE%\python\python.exe" -B -I -m pip check
if errorlevel 1 goto failed
"%STAGE%\python\python.exe" -B -I -c "import tkinter,tomlkit,latex2mathml,pypdfium2,pypdf,matplotlib,win32com.client,lxml.etree,pdfminer.high_level; from PIL import Image"
if errorlevel 1 goto failed
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop';$base=[IO.Directory]::GetCurrentDirectory();if($env:STAGE -notmatch '^\.folioarc-setup-[0-9]+-[0-9]+-[0-9]+$'){throw 'Invalid staging path'};[IO.Directory]::Move([IO.Path]::Combine($base,$env:STAGE,'python'),[IO.Path]::Combine($base,'runtime'))"
if errorlevel 1 goto failed
rmdir "%STAGE%"
:ready
popd
exit /b 0
:failed
echo Setup stopped. Check the ZIP contents and write access. Your documents have not been changed.
popd
exit /b 1
