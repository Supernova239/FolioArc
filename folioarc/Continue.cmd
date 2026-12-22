@echo off
call "%~dp0Review.cmd" last %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
