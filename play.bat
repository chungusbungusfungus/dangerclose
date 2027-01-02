@echo off
rem Play Danger Close. Escape quits.
if not exist "%~dp0unreal\Binaries\Win64\UnrealEditor-DangerClose.dll" (echo Build the game first: powershell -File unreal\Tools\build.ps1 & pause & exit /b 1)
start "" "D:\Unreal\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0unreal\DangerClose.uproject" /Engine/Maps/Entry?game=/Script/DangerClose.DCGameMode -game -fullscreen -nosplash
