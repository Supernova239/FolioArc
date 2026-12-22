@echo off
call "%~dp0Review.cmd" history %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
