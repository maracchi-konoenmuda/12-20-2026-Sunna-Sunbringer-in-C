@echo off
rem Takes a character out of your copy of the game, into a data file for the viewer:
rem     tools\extract_character.cmd NAME-IN-THE-GAME [NAME [FOLDER]]
rem writes assets\characters\NAME.character, or FOLDER\NAME.character. Only if all went well does it replace an earlier one.
rem NAME is what the character is called here; without it, what the game's files call them.
rem     tools\extract_character.cmd NAME-IN-THE-GAME --controller [FIGURE]
rem writes nothing, and prints how the game goes from clip to clip with one of their figures: the one in town (MainCity), or FIGURE. One that
rem is not there has it say which are.
rem
rem These say where things are (README.md, "Game data", says how to come by them):
rem     GAME_DATA     the game's folder ZenlessZoneZero_Data
rem     ANIME_STUDIO  the folder with AnimeStudio.dll
rem     GAME_INDEX    the .json, and
rem     GAME_MAP      the .bin that AnimeStudio has made of the game's bundles
setlocal
if "%~1"=="" (
    echo Name the character as the game's files do: tools\extract_character.cmd NAME-IN-THE-GAME [NAME [FOLDER]]
    exit /b 1
)
for %%v in (GAME_DATA ANIME_STUDIO GAME_INDEX GAME_MAP) do if not defined %%v (
    echo %%v is not set. What it is to name stands at the top of tools\extract_character.cmd.
    exit /b 1
)
rem Without the others the files would be written, and the other dances in them would be empty.
if defined EXTRACT_STRETCH for %%v in (EXTRACT_ONLY EXTRACT_KEEPS TOGETHER) do if not defined %%v (
    echo EXTRACT_STRETCH goes with %%v, which is not set.
    exit /b 1
)
set "CALLED=%~2"
if not defined CALLED set "CALLED=%~1"
set "FOLDER=%~3"
if not defined FOLDER set "FOLDER=%~dp0..\assets\characters"

rem In full, without a backslash at the end: that would join up with the quotation mark after it.
for %%i in ("%GAME_DATA%\.") do set "GAME_DATA=%%~fi"
for %%i in ("%ANIME_STUDIO%\.") do set "ANIME_STUDIO=%%~fi"
for %%i in ("%FOLDER%\.") do set "FOLDER=%%~fi"
for %%i in ("%~dp0..") do set "ROOT=%%~fi"

rem What is made while building goes into build\ as well, and not beside the source.
set "MADE=%ROOT%\build\extract_character"
set "OBJECTS=%MADE:\=/%/objects/"
dotnet build "%ROOT%\tools\extract_character\extract_character.csproj" -c Release -v quiet -nologo -clp:ErrorsOnly;NoSummary -o "%MADE%" ^
    "-p:BaseIntermediateOutputPath=%OBJECTS%" "-p:AnimeStudio=%ANIME_STUDIO%" || exit /b 1
if "%~2"=="--controller" goto controller
"%MADE%\extract_character.exe" "%~1" "%CALLED%" "%FOLDER%\%CALLED%.character" "%GAME_DATA%" "%GAME_INDEX%" "%GAME_MAP%"
exit /b %ERRORLEVEL%

:controller
set "FIGURE=%~3"
if not defined FIGURE set "FIGURE=MainCity"
"%MADE%\extract_character.exe" "%~1" --controller "%FIGURE%" "%GAME_DATA%" "%GAME_INDEX%" "%GAME_MAP%"
