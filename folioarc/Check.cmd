@echo off
call "%~dp0Review.cmd" doctor %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
