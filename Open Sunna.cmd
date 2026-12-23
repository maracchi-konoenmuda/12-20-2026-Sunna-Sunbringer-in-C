@echo off
rem Opens the viewer with Sunna. Build it first with build.cmd, and take the character out of the game: README.md.
if not exist "%~dp0build\sunna_viewer.exe" (
    echo The viewer is not built yet: run build.cmd first.
    pause
    exit /b 1
)
start "" "%~dp0build\sunna_viewer.exe" --character Sunna
