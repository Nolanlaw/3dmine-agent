@echo off
setlocal
pushd "%~dp0.."
if errorlevel 1 exit /b %ERRORLEVEL%
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "PIP_NO_CACHE_DIR=1"
if not exist ".wave3\install-tmp" mkdir ".wave3\install-tmp"
if errorlevel 1 goto failed
set "TEMP=%CD%\.wave3\install-tmp"
set "TMP=%TEMP%"
if not exist ".venv\Scripts\python.exe" (
    py.exe -3.12 -m venv --system-site-packages .venv
    if errorlevel 1 goto failed
)
set "dmine_python=%CD%\.venv\Scripts\python.exe"
"%dmine_python%" -m pip install --no-build-isolation -e ".[test]"
if errorlevel 1 goto failed
"%dmine_python%" scripts\stage_install_inputs.py
if errorlevel 1 goto failed
"%dmine_python%" scripts\build_catalog_fts.py
if errorlevel 1 goto failed
call native\Module_99_AgentBridge\build.cmd
if errorlevel 1 goto failed
call native\DmineUiaProbe\build.cmd
if errorlevel 1 goto failed
"%dmine_python%" scripts\dmine_doctor.py --prepare-shadow %*
if errorlevel 1 goto failed
popd
exit /b 0

:failed
set "dmine_status=%ERRORLEVEL%"
popd
exit /b %dmine_status%
