@echo off
setlocal
set "vcvars=C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
if not exist "%vcvars%" exit /b 2
pushd "%~dp0"
if not exist build mkdir build
set "TEMP=%CD%\build"
set "TMP=%TEMP%"
py -3.12 generate_commands.py
if errorlevel 1 exit /b %errorlevel%
call "%vcvars%" >nul
if errorlevel 1 exit /b %errorlevel%
cl /nologo /LD /O2 /MT /W4 /EHsc /DUNICODE /D_UNICODE /Fo:build\ /Fe:build\Module_99_AgentBridge.dll bridge.cpp user32.lib comctl32.lib advapi32.lib gdi32.lib
set "result=%errorlevel%"
popd
exit /b %result%
