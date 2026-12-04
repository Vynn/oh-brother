@echo off
rem Oh-Brother launcher for Windows. Double-click it, or run it from a Command
rem Prompt with options, e.g.  run.bat --lan --no-browser
rem
rem Uses the Python in runtime\windows-x86_64. Settings and templates stay in
rem the data folder beside this file.
rem
rem On first run, when the folder isn't built for Windows, it offers to build
rem it with build.bat: for the default systems, for this computer only, or
rem for the default systems and extended support. When this version needs
rem newer packages than the folder has, it offers to update every system the
rem folder carries. Enter means the first choice, or yes. With no one to
rem answer, as when its input comes from a file, it gets the same answer as
rem Enter: the Command Prompt can't tell the two apart.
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

rem Windows can be set not to run programs from some drives or folders.
rem That's for whoever looks after the PC to decide, so the app doesn't work
rem around it: it says what to do instead.
"%PY%" -c "" >nul 2>&1
if errorlevel 1 goto blocked

rem Is Windows' part of the folder current? build.py --check prints nothing
rem when it is, or else the systems to update, a space, then what they're
rem called. "call" keeps the Command Prompt from losing the quotes around
rem the paths. If the check itself fails, the app starts as before 0.8.
for /f "tokens=1*" %%a in ('call "%PY%" -I "%HERE%tools\build.py" --check 2^>nul') do (
    set "SYSTEMS=%%a"
    set "NAMES=%%b"
)
if not defined SYSTEMS goto start
if "%SYSTEMS%"=="%PLAT%" (set "BUILD=--here") else (set "BUILD=--os %SYSTEMS%")
goto old

rem What building downloads, in MB, and takes up: see run.sh
:new
echo Oh-Brother isn't built for this computer yet. Build it for:
echo   1  The default systems: Linux x86_64, macOS Apple Silicon and
echo      Windows. Downloads about 105 MB; about 300 MB on disk.
echo   2  This computer only. Downloads about 30 MB.
echo   3  The default systems and extended support: Linux ARM and macOS
echo      Intel too. Downloads about 170 MB; about 500 MB on disk.
set "ANSWER="
set /p "ANSWER=It takes a minute or so. Build for 1, 2 or 3? [1/2/3/n, Enter for 1] "
if not defined ANSWER goto build
set "ANSWER=%ANSWER:"=%"
if "%ANSWER%"=="1" goto build
if "%ANSWER%"=="2" (
    set "BUILD=--here"
    goto build
)
if "%ANSWER%"=="3" (
    set "BUILD=--all"
    goto build
)
echo Not built. To choose again, start run.bat again.
echo For the build's options:  build.bat --help
goto stop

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
rem start the app, which this goes on to do. BUILD is empty for the default
rem systems.
set "OH_BROTHER_FROM_RUN=1"
call "%HERE%build.bat" %BUILD%
if errorlevel 1 goto stop
set "OH_BROTHER_FROM_RUN="
echo(
"%PY%" -c "" >nul 2>&1
if errorlevel 1 goto blocked

:start
rem -I: isolated mode (ignore host PYTHONPATH, user site-packages, etc.).
rem Python keeps the code it compiles in __pycache__ folders beside the code,
rem here in the folder, so later starts are quicker.
"%PY%" -I "%HERE%app\main.py" --platform %PLAT% --data "%HERE%data" %*
if errorlevel 1 goto stop
exit /b 0

:blocked
echo Windows didn't start the Python that comes with Oh-Brother. Windows, or
echo antivirus software, may be set not to run programs from where this
echo folder is, such as a thumbdrive or a network drive. Copy the whole folder
echo to this PC, for example to Documents, and start run.bat there. Not into
echo Program Files: the app keeps your templates and settings in its own
echo folder.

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
