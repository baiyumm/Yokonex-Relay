@echo off
cd /d "%~dp0"
start "" pythonw.exe -B simulator.pyw --connect --radio

