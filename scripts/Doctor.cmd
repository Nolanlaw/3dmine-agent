@echo off
setlocal
set "PYTHONUTF8=1"
if exist "%~dp0..\.venv\Scripts\python.exe" goto localenv
where py.exe >nul 2>nul
if errorlevel 1 goto fallback
py.exe -3.12 "%~dp0dmine_doctor.py" %*
exit /b %ERRORLEVEL%

:fallback
python.exe "%~dp0dmine_doctor.py" %*
exit /b %ERRORLEVEL%

:localenv
"%~dp0..\.venv\Scripts\python.exe" "%~dp0dmine_doctor.py" %*
exit /b %ERRORLEVEL%
