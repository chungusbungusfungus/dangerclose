# Build the casting stage, save unreal/Saved/Casting/*.png and quit, with no clicks.
param([string]$Engine = 'D:\Unreal\UE_5.9')
$root = Split-Path $PSScriptRoot
$script = (Join-Path $PSScriptRoot 'casting.py') -replace '\\', '/'
$arguments = "`"$root\DangerClose.uproject`" -ExecCmds=`"py $script`" -unattended -nosplash -log"
$editor = Start-Process "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $arguments -PassThru
if (-not $editor.WaitForExit(900000)) { Write-Host "Editor still open after 15 minutes (process $($editor.Id))"; exit 1 }
$shots = @(Get-ChildItem (Join-Path $root 'Saved\Casting\*.png') -ErrorAction SilentlyContinue)
Write-Host "$($shots.Count) of 6 pictures in $root\Saved\Casting"
if ($shots.Count -eq 6) { exit 0 }
Write-Host 'See unreal/Saved/Logs/DangerClose.log'; exit 1
