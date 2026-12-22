@echo off
call "%~dp0Review.cmd" open %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
