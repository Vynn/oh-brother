@echo off
rem Oh-Brother launcher for Windows. Double-click it, or run it from a Command
rem Prompt with options, e.g.  run.bat --lan --no-browser
rem
rem Uses the Python in runtime\windows-x86_64. Settings and templates stay in
rem the data folder beside this file, so the folder can live on a thumbdrive.
rem
rem On first run, when the folder isn't built for Windows, it offers to build
rem it with build.bat, for this computer only. When this version needs newer
rem packages than the folder has, it offers to update every system the folder
rem carries. Enter means yes. With no one to answer, as when its input comes
rem from a file, it gets the same answer as Enter: the Command Prompt can't
rem tell the two apart.
rem
rem This file needs Windows line endings (see .gitattributes).

setlocal EnableExtensions DisableDelayedExpansion
set "HERE=%~dp0"
set "PLAT=windows-x86_64"
set "PY=%HERE%runtime\%PLAT%\python\python.exe"
set "BUILD="
set "SYSTEMS="
set "NAMES="

if not exist "%PY%" goto new

rem Windows can be set not to run programs from removable drives. That's for
rem whoever looks after the PC to decide, so the app doesn't work around it
rem the way run.sh does on Linux: it says what to do instead.
"%PY%" -c "" >nul 2>&1
if errorlevel 1 goto blocked

rem Is Windows' part of the folder current? build.py --check prints nothing
rem when it is, or else the systems to update, a space, then what they're
rem called. "call" keeps the Command Prompt from losing the quotes around
rem the paths. If the check itself fails, the app starts as before 0.8.
for /f "tokens=1*" %%a in ('call "%PY%" -I -B "%HERE%tools\build.py" --check 2^>nul') do (
    set "SYSTEMS=%%a"
    set "NAMES=%%b"
)
if not defined SYSTEMS goto start
if "%SYSTEMS%"=="%PLAT%" (set "BUILD=--here") else (set "BUILD=--os %SYSTEMS%")
goto old

:new
set "BUILD=--here"
echo Oh-Brother isn't built for this computer yet. Building it downloads
echo about 30 MB and takes a minute or so.
call :ask "Build it now? [Y/n] "
if errorlevel 1 (
    echo Not built. To build it later:  build.bat --here
    goto stop
)
goto build

:old
echo This version of Oh-Brother needs newer packages than this folder has.
if "%BUILD%"=="--here" goto oldhere
echo Updating downloads what's changed, for each system the folder carries:
echo %NAMES%.
call :ask "Update it now? [Y/n] "
if errorlevel 1 (
    echo Not updated. To update it later:
    echo   build.bat %BUILD%
    goto stop
)
goto build

:oldhere
echo Updating downloads what's changed.
call :ask "Update it now? [Y/n] "
if errorlevel 1 (
    echo Not updated. To update it later:  build.bat --here
    goto stop
)

:build
echo(
rem build.bat says to run this again if it fails, and leaves out how to
rem start the app, which this goes on to do
set "OH_BROTHER_FROM_RUN=1"
call "%HERE%build.bat" %BUILD%
if errorlevel 1 goto stop
set "OH_BROTHER_FROM_RUN="
echo(
"%PY%" -c "" >nul 2>&1
if errorlevel 1 goto blocked

:start
rem -I: isolated mode (ignore host PYTHONPATH, user site-packages, etc.)
rem -B: don't write .pyc files onto the drive
"%PY%" -I -B "%HERE%app\main.py" --platform %PLAT% --data "%HERE%data" %*
if errorlevel 1 goto stop
exit /b 0

:blocked
echo Windows didn't start the Python that comes with Oh-Brother.
echo If this folder is on a thumbdrive, Windows may be set not to run programs
echo from it. Copy the whole folder to this PC, for example to Documents, and
echo start run.bat there. Not into Program Files: the app keeps your templates
echo and settings in its own folder.

:stop
rem Keep the window open, so the message can be read
pause
exit /b 1

rem Asks a question, Enter meaning yes. Sets errorlevel 0 for yes, 1 for no.
:ask
set "ANSWER="
set /p "ANSWER=%~1"
if not defined ANSWER exit /b 0
set "ANSWER=%ANSWER:"=%"
if /i "%ANSWER%"=="y" exit /b 0
if /i "%ANSWER%"=="yes" exit /b 0
exit /b 1
