@echo off
rem ============================================================
rem  WINDLINE launcher (Windows)
rem  Installs dependencies, then starts the Streamlit app.
rem ============================================================
cd /d "%~dp0"
title WINDLINE

where py >nul 2>nul
if %errorlevel%==0 (set PY=py) else (set PY=python)

echo [WINDLINE] Checking dependencies...
%PY% -m pip install -r requirements.txt --quiet --disable-pip-version-check
if %errorlevel% neq 0 (
  echo [WINDLINE] Dependency installation failed.
  echo            Check your Python installation and internet connection, then retry.
  pause
  exit /b 1
)

echo [WINDLINE] Starting the app in your browser...
%PY% -m streamlit run app.py --browser.gatherUsageStats false
if %errorlevel% neq 0 (
  echo [WINDLINE] The app stopped unexpectedly. Read the message above for details.
)
pause
