@echo off
setlocal
cd /d "%~dp0"
echo ClosureLens - open http://127.0.0.1:8766 when ready. Ctrl+C stops the server.
echo Eight-tool SOC dashboard - http://127.0.0.1:8766/workflow
echo Interactive interview demo - http://127.0.0.1:8766/workflow/interview
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" app.py
) else (
  python app.py
)
if errorlevel 1 pause
