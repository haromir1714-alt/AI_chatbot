@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 exit /b 1
)
".venv\Scripts\python.exe" scripts\project_handoff.py restore
if errorlevel 1 exit /b 1
echo SETUP_FILES_OK
echo Install and start Ollama, then follow docs\PORTABILITY.md.
echo Start app: ".venv\Scripts\python.exe" main.py
endlocal
