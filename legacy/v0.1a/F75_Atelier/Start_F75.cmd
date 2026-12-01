@echo off
setlocal
set "PAGE=%~dp0F75.html"
if not exist "%PAGE%" (
 echo F75.html not found. Extract the entire ZIP first.
 pause
 exit /b 1
)
set "EDGE=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if not exist "%EDGE%" set "EDGE=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
if not exist "%EDGE%" set "EDGE=%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe"
if exist "%EDGE%" (
 start "" "%EDGE%" --new-window "%PAGE%"
) else (
 start "" "%PAGE%"
)
if errorlevel 1 (
 echo Could not open the page. Open F75.html manually in Edge.
 pause
 exit /b 1
)
exit /b 0
