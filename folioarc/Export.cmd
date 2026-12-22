@echo off
call "%~dp0Review.cmd" share %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
