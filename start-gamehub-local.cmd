@echo off
setlocal
chcp 65001 >nul
if not defined GAME_HUB_ROOT set "GAME_HUB_ROOT=D:\软件\役次元\Yokonex-Gamehub"
if not exist "%GAME_HUB_ROOT%\Yokonex-Gamehub.exe" (
    echo Set GAME_HUB_ROOT to your GameHub install folder first.
    pause
    exit /b 1
)
tasklist /FI "IMAGENAME eq Yokonex-Gamehub.exe" 2>nul | find /I "Yokonex-Gamehub.exe" >nul
if not errorlevel 1 (
    echo GameHub is already running. Quit it from the tray before using this launcher.
    pause
    exit /b 1
)
set "NO_PROXY=127.0.0.1,localhost,%NO_PROXY%"
start "" /D "%GAME_HUB_ROOT%" "%GAME_HUB_ROOT%\Yokonex-Gamehub.exe"
endlocal

