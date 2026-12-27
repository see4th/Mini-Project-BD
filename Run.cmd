@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv || goto fail
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
)
.venv\Scripts\python.exe -m streamlit run app.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check the Python installation and the setup instructions in README.md.
pause
exit /b 1
