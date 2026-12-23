@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
if not exist "runtime\python.exe" (
  call "tools\setup-windows.cmd"
  if errorlevel 1 goto failed
)
if /I "%~1"=="--setup" (
  "runtime\python.exe" -I -B -m pip check
  if errorlevel 1 goto failed
  popd
  exit /b 0
)
"runtime\python.exe" -B -E -s -X utf8 "folioarc\scripts\launcher.py" %*
if errorlevel 1 goto failed
popd
exit /b 0
:failed
echo Please check the extracted files, folder permissions and README.md.
popd
if /I not "%~1"=="--setup" pause
exit /b 1
