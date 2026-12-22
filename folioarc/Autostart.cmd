@echo off
if "%~1"=="" (
  call "%~dp0Review.cmd" autostart toggle
  pause
) else (
  call "%~dp0Review.cmd" autostart %*
)
