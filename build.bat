@echo off
rem Oh-Brother build for Windows. In a Command Prompt, in this folder:
rem     build.bat            the default systems: Linux x86_64, macOS Apple
rem                          Silicon and Windows
rem     build.bat --here     this computer only
rem     build.bat --help     the other options
rem This file needs Windows line endings (see .gitattributes).
rem
rem The build itself is tools\build.py. This finds a Python to run it with:
rem this computer's own in the folder when it's current and runs, or else a
rem temporary one, downloaded with Windows' own curl.exe, checked against its
rem SHA-256 in runtime.txt with certutil, unpacked with Windows' own tar.exe,
rem and removed afterwards. curl.exe and tar.exe come with Windows 10 from
rem version 1803 on. Others may be on PATH, Git's among them, so the build
rem names Windows' own.
rem
rem Everything is written inside this folder: the temporary Python and the
rem build's working files go in runtime\work, which is removed at the end.
rem A build stopped with Ctrl+C and Y may leave it, and the next clears it.

setlocal EnableExtensions DisableDelayedExpansion
set "HERE=%~dp0"
set "PLAT=windows-x86_64"
set "SYS32=%SystemRoot%\System32"
set "WORK=%HERE%runtime\work"
set "START=%HERE%runtime\work\starter"
set "FETCHED="
set "STATUS=1"

rem What to run again after a failure here. run.bat sets OH_BROTHER_FROM_RUN
rem when it builds on first run: running it again builds and starts the app.
if "%~1"=="" (set "AGAIN=build.bat") else (set "AGAIN=build.bat %*")
if defined OH_BROTHER_FROM_RUN set "AGAIN=run.bat"

rem From runtime.txt: what a current runtime's STAMP says, where archives are
rem downloaded from, and this system's archive and its checksum
for /f "usebackq eol=# tokens=1-3" %%a in ("%HERE%runtime.txt") do (
    if "%%a"=="url" set "URL=%%b"
    if "%%a"=="stamp" set "STAMP=%%b"
    if "%%a"=="%PLAT%" (
        set "FILE=%%b"
        set "WANT=%%c"
    )
)

rem A working folder left by a build that was stopped outright
if exist "%WORK%" rmdir /s /q "%WORK%"

rem This computer's runtime in the folder, if it's current and runs here.
rem Windows, or antivirus software, can be set not to run programs from
rem some places.
set "RT=%HERE%runtime\%PLAT%"
set "PY="
set "CURRENT="
if exist "%RT%\STAMP" for /f "usebackq delims=" %%s in ("%RT%\STAMP") do set "CURRENT=%%s"
if "%CURRENT%"=="%STAMP%" (
    "%RT%\python\python.exe" -c "" >nul 2>&1 && set "PY=%RT%\python\python.exe"
)
if defined PY goto build

for %%t in (curl.exe tar.exe certutil.exe) do if not exist "%SYS32%\%%t" goto oldwindows
mkdir "%START%" || goto failed
rem build.py ends the line below, timing the download from this marker
type nul > "%START%\started"
<nul set /p "=Getting Python to run the build: Windows"
"%SYS32%\curl.exe" --fail --location --silent --show-error --connect-timeout 30 --speed-limit 1 --speed-time 60 -o "%START%\%FILE%" "%URL%/%FILE%" 2> "%START%\curl.txt"
if errorlevel 1 goto nodownload

rem certutil prints a line about the file, then the checksum. Older versions
rem put spaces between its bytes.
set "GOT="
for /f "skip=1 delims=" %%h in ('certutil -hashfile "%START%\%FILE%" SHA256') do if not defined GOT set "GOT=%%h"
if defined GOT set "GOT=%GOT: =%"
if /i not "%GOT%"=="%WANT%" goto mismatch

rem Unpacked to run the build. build.py unpacks it again into the folder,
rem if it's wanted there.
"%SYS32%\tar.exe" -xzf "%START%\%FILE%" -C "%START%"
if errorlevel 1 goto nounpack
set "PY=%START%\python\python.exe"
set "FETCHED=%START%\%FILE%"

:build
if defined FETCHED (
    "%PY%" -I -B "%HERE%tools\build.py" --host-archive "%FETCHED%" %*
) else (
    "%PY%" -I -B "%HERE%tools\build.py" %*
)
set "STATUS=%ERRORLEVEL%"
goto finish

:nodownload
echo(, failed
echo(
echo Couldn't download Python for Windows. curl said:
for /f "usebackq delims=" %%e in ("%START%\curl.txt") do echo   %%e
echo Check the connection, then run  %AGAIN%  again.
goto finish

:mismatch
set "REPO="
for /f "tokens=3" %%r in ('findstr /b /c:"REPO = " "%HERE%app\updates.py"') do set "REPO=%%~r"
echo(, failed
echo(
echo The download doesn't match the checksum this version of Oh-Brother
echo expects, so it wasn't used.
echo   expected  %WANT%
echo   received  %GOT%
echo It may have been cut short or changed on the way. Nothing was changed.
echo Try again later. If it happens again, please report it at
echo   https://github.com/%REPO%/issues
goto finish

:nounpack
echo(, failed
echo(
echo Windows' tar.exe couldn't unpack the download. Nothing was changed.
goto finish

:oldwindows
echo The build needs curl.exe, tar.exe and certutil.exe, which come with
echo Windows 10 from version 1803 on, and this Windows doesn't have them.
goto finish

:failed
echo Couldn't make the folder %START%.

:finish
if exist "%WORK%" rmdir /s /q "%WORK%" 2>nul
rem Double-clicked, keep the window open, so what it says can be read
echo %CMDCMDLINE% | findstr /i /c:"%~nx0" >nul && pause
exit /b %STATUS%
