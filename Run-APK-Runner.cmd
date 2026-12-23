@echo off
setlocal
where python.exe >nul 2>nul
if errorlevel 1 goto missing
python -c "import pathlib, subprocess, sys, tkinter; assert sys.version_info >= (3, 11), 'Python 3.11+ required'; subprocess.Popen([str(pathlib.Path(sys.executable).with_name('pythonw.exe')), sys.argv[1]])" "%~dp0apk-runner\main.py"
if errorlevel 1 goto missing
exit /b 0
:missing
echo Python with Tkinter is required. Install Python for Windows and enable PATH.
echo Requires Python 3.11 or newer. Diagnostic command: npm run apk
pause
exit /b 1
