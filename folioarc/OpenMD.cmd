@echo off
call "%~dp0Review.cmd" open-md %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
