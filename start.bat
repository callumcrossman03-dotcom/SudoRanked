@echo off
rem Starts SudoRank on Windows. Needs Python 3.10 or newer (https://www.python.org/downloads/).
rem   Double-click this file, then open http://127.0.0.1:8000
rem Set PORT to use a different port. Your data is kept in backend\sudorank.db.
cd /d "%~dp0backend"

where py >nul 2>nul && (set PYTHON=py -3) || (set PYTHON=python)
%PYTHON% --version >nul 2>nul || (echo Python 3.10 or newer is needed: https://www.python.org/downloads/ & pause & exit /b 1)

if not exist venv\Scripts\python.exe (
  echo First run: setting up. This needs an internet connection and takes about a minute...
  %PYTHON% -m venv venv || (pause & exit /b 1)
)
venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check -r requirements.txt || (echo Could not install the required packages. Check your internet connection. & pause & exit /b 1)

if not exist ..\frontend\dist\index.html (
  echo Note: the web page is not built, so only the API will run.
)

if "%PORT%"=="" set PORT=8000
netstat -ano | findstr /R /C:":%PORT% .*LISTENING" >nul && (echo Port %PORT% is already in use. Try: set PORT=9000 ^& start.bat & pause & exit /b 1)
echo SudoRank is starting at http://127.0.0.1:%PORT%  (press Ctrl+C to stop)
venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port %PORT%
pause
