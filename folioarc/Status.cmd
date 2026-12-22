@echo off
call "%~dp0Review.cmd" status %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
