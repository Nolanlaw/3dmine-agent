@echo off
setlocal
where py.exe >nul 2>nul
if errorlevel 1 goto fallback
py.exe -3.12 "%~dp0dmine_doctor.py" %*
exit /b %ERRORLEVEL%

:fallback
python.exe "%~dp0dmine_doctor.py" %*
exit /b %ERRORLEVEL%
