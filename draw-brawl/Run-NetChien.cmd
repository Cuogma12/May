@echo off
setlocal
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 (
  echo Please install Node.js 22.16 or newer, then run this file again.
  pause
  exit /b 1
)
if not exist "node_modules\.bin\vite.cmd" (
  call npm ci
  if errorlevel 1 (
    echo Dependency installation failed. Check the message above.
    pause
    exit /b 1
  )
)
echo.
echo Net Chien - Open the Local URL printed below in your browser.
echo Keep this window open. Press Ctrl+C to stop the game server.
echo.
call npm run dev
if errorlevel 1 pause
