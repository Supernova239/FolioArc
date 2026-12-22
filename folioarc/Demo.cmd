@echo off
call "%~dp0Review.cmd" demo %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
