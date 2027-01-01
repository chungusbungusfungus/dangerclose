# Save the zombie motion audition frames to unreal/Saved/Audition and quit, with no clicks.
param([string]$Engine = 'D:\Unreal\UE_5.9')
$root = Split-Path $PSScriptRoot
$script = (Join-Path $PSScriptRoot 'audition.py') -replace '\\', '/'
$arguments = "`"$root\DangerClose.uproject`" -ExecCmds=`"py $script`" -unattended -nosplash -log"
$editor = Start-Process "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $arguments -PassThru
if (-not $editor.WaitForExit(900000)) { Write-Host "Editor still open after 15 minutes (process $($editor.Id))"; exit 1 }
if (Test-Path (Join-Path $root 'Saved\Audition\clips.json')) { Write-Host 'Frames saved'; exit 0 }
Write-Host 'See unreal/Saved/Logs/DangerClose.log'; exit 1
