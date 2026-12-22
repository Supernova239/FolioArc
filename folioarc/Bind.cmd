@echo off
call "%~dp0Review.cmd" bind %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
