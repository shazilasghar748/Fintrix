@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (echo Python launcher not found. Install Python 3.10+ and enable Add to PATH.& exit /b 1)
if not exist .venv py -3 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if not exist .env copy .env.example .env
python manage.py check
python manage.py migrate
python manage.py seed_demo
if errorlevel 1 exit /b 1
echo FINTRIX setup complete. Run run_windows.bat to launch.
endlocal
