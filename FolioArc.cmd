@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
if not exist "runtime\python.exe" (
  call "tools\setup-windows.cmd"
  if errorlevel 1 goto failed
)
"runtime\python.exe" -B -E -s -X utf8 "folioarc\scripts\launcher.py" %*
if errorlevel 1 goto failed
popd
exit /b 0
:failed
echo Please check your network, folder permissions and the instructions in README.md.
popd
pause
exit /b 1
