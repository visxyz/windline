@echo off
rem ============================================================
rem  Pushes WINDLINE to your GitHub repo and prints the deploy
rem  link. You run this ONCE, after creating your GitHub account.
rem
rem  1. Replace YOUR-USERNAME below with your GitHub username
rem  2. Double-click this file
rem  3. A browser window opens: log in to GitHub once
rem ============================================================
setlocal

set GH_USER=YOUR-USERNAME

if "%GH_USER%"=="YOUR-USERNAME" (
    echo Edit this file first: replace YOUR-USERNAME with your GitHub username.
    pause
    exit /b 1
)

cd /d "%~dp0"
git branch -M main
git remote remove origin 2>nul
git remote add origin https://github.com/%GH_USER%/windline.git
echo.
echo Opening GitHub login in your browser...
git push -u origin main
if errorlevel 1 (
    echo Push failed - is the repo created and named exactly "windline"?
    pause
    exit /b 1
)
echo.
echo ================================================================
echo  Pushed. Now open this link and click "Deploy":
echo.
echo    https://share.streamlit.io/deploy/%GH_USER%/windline/main/app.py
echo.
echo  Sign in with GitHub when asked. Done - that URL is your site.
echo ================================================================
start "" "https://share.streamlit.io/deploy/%GH_USER%/windline/main/app.py"
pause
