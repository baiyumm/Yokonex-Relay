@echo off
cd /d "%~dp0"
if not exist "runtime\pythonw.exe" (
  echo Please extract the complete Yokonex-Relay-Local release ZIP.
  pause
  exit /b 1
)
start "" "%~dp0runtime\pythonw.exe" -E -s -B "%~dp0simulator.pyw" --phone
