@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto local
if exist "%USERPROFILE%\anaconda3\envs\documind\python.exe" (
  call "%USERPROFILE%\anaconda3\Scripts\activate.bat" documind
  "%USERPROFILE%\anaconda3\envs\documind\python.exe" launch.py
  if errorlevel 1 goto fail
  exit /b 0
)
where conda >nul 2>nul
if not errorlevel 1 (
  call conda run --no-capture-output -n documind python launch.py
  if not errorlevel 1 exit /b 0
)
echo No existing DocuMind environment found. Setting up Python 3.12 locally.
py -3.12 -m venv .venv || goto fail
:local
if not exist ".venv\.ready" (
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
  echo installed> .venv\.ready
)
.venv\Scripts\python.exe launch.py || goto fail
exit /b 0
:fail
echo Open Start_Here.ipynb with your Python ^(DocuMind^) kernel or follow README.md.
pause
exit /b 1
