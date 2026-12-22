@echo off
call "%~dp0Review.cmd" new %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
