# Compile the game.
param([string]$Engine = "D:\Unreal\UE_5.9")
$project = Join-Path (Split-Path $PSScriptRoot) "DangerClose.uproject"
& "$Engine\Engine\Build\BatchFiles\Build.bat" DangerCloseEditor Win64 Development "-project=$project" -waitmutex
exit $LASTEXITCODE
