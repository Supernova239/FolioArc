@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "SPV_PY="
if exist "%~dp0..\runtime\python.exe" set "SPV_PY=%~dp0..\runtime\python.exe"
if not defined SPV_PY if defined SPVPLUS_PYTHON call :probe "%SPVPLUS_PYTHON%"
if not defined SPV_PY for /d %%D in ("%APPDATA%\uv\python\cpython-3.12*-windows-x86_64-none") do if not defined SPV_PY call :probe "%%~fD\python.exe"
if not defined SPV_PY for /d %%D in ("%APPDATA%\uv\python\cpython-3.*-windows-x86_64-none") do if not defined SPV_PY call :probe "%%~fD\python.exe"
if not defined SPV_PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if not defined SPV_PY call :probe "%%~fD\python.exe"
if not defined SPV_PY for /f "delims=" %%P in ('py -3 -I -B -c "import sys;print(sys.executable)" 2^>nul') do if not defined SPV_PY call :probe "%%P"
if not defined SPV_PY for /f "delims=" %%P in ('where.exe python.exe 2^>nul ^| findstr /V /I WindowsApps') do if not defined SPV_PY call :probe "%%P"
if not defined SPV_PY (
 echo Python 3.10+ x64 required. Install it or set SPVPLUS_PYTHON to python.exe.
 if "%~1"=="" pause
 exit /b 2
)
"%SPV_PY%" -B -X utf8 -E -s "%~dp0scripts\boot2.py" --install %*
set "SPV_CODE=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %SPV_CODE%
:probe
if not exist "%~1" exit /b
"%~1" -I -B -c "import sys;sys.exit(sys.version_info[:2]<(3,10) or sys.maxsize<2**32)" >nul 2>nul
if not errorlevel 1 set "SPV_PY=%~1"
exit /b
