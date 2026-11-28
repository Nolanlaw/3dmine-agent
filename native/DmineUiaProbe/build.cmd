@echo off
setlocal
set "framework=%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319"
set "gac=%SystemRoot%\Microsoft.NET\assembly\GAC_MSIL"
set "version=v4.0_4.0.0.0__31bf3856ad364e35"
pushd "%~dp0"
if not exist build mkdir build
set "TEMP=%CD%\build"
set "TMP=%TEMP%"
"%framework%\csc.exe" /nologo /platform:x64 /optimize+ /out:build\DmineUiaProbe.exe /reference:"%gac%\UIAutomationClient\%version%\UIAutomationClient.dll" /reference:"%gac%\UIAutomationTypes\%version%\UIAutomationTypes.dll" /reference:"%gac%\WindowsBase\%version%\WindowsBase.dll" /reference:"%framework%\Accessibility.dll" /reference:"%framework%\System.Web.Extensions.dll" Program.cs
set "result=%errorlevel%"
popd
exit /b %result%
