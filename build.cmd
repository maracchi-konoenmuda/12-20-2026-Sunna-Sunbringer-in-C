@echo off
rem build.cmd              builds the viewer: build\sunna_viewer.exe
rem build.cmd test         builds it and runs the tests, several at once
rem build.cmd test NAME    only the tests with NAME in their names, each listed
setlocal
cd /d "%~dp0"

rem The checks that keep game data out of commits work only once git is told of them.
set "HOOKS="
if exist .git for /f "usebackq delims=" %%i in (`git config --get core.hooksPath`) do set "HOOKS=%%i"
if exist .git if not defined HOOKS (
    git config core.hooksPath .githooks && echo Git now checks each commit and push for game data: .githooks
    set "HOOKS=.githooks"
)
if exist .git if not "%HOOKS%"=="" if not "%HOOKS%"==".githooks" (
    echo Nothing checks your commits for game data: git takes its hooks from "%HOOKS%", not from .githooks
)

rem The compiler is the one LLVM_MINGW names, or the one tools\get_compiler.ps1 fetched: here, or for a worktree in the main checkout.
if defined LLVM_MINGW goto named
set "LLVM_MINGW=%~dp0tools\llvm-mingw"
if exist "%LLVM_MINGW%\bin\x86_64-w64-mingw32-clang.exe" goto named
if exist .git for /f "usebackq delims=" %%i in (`git rev-parse --path-format^=absolute --git-common-dir`) do (
    if exist "%%~dpitools\llvm-mingw\bin\x86_64-w64-mingw32-clang.exe" set "LLVM_MINGW=%%~dpitools\llvm-mingw"
)
:named
if not exist "%LLVM_MINGW%\bin\x86_64-w64-mingw32-clang.exe" (
    echo There is no compiler in "%LLVM_MINGW%". Fetch it once with:
    echo     powershell -ExecutionPolicy Bypass -File tools\get_compiler.ps1
    exit /b 1
)
set "PATH=%LLVM_MINGW%\bin;%PATH%"

if not exist build\objects mkdir build\objects
mingw32-make --no-print-directory -j %NUMBER_OF_PROCESSORS% || exit /b 1
if /i not "%~1"=="test" exit /b 0

python tools\run_tests.py %2
exit /b %ERRORLEVEL%
