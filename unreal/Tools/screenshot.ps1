# Open the project, save unreal/Saved/Proof/start.png and quit, with no clicks.
param([string]$Engine = 'D:\Unreal\UE_5.9')
$root = Split-Path $PSScriptRoot
$script = (Join-Path $PSScriptRoot 'screenshot.py') -replace '\\', '/'
$arguments = "`"$root\DangerClose.uproject`" -ExecCmds=`"py $script`" -unattended -nosplash -log"
$editor = Start-Process "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $arguments -PassThru
if (-not $editor.WaitForExit(900000)) { Write-Host "Editor still open after 15 minutes (process $($editor.Id))"; exit 1 }
$shot = Join-Path $root 'Saved\Proof\start.png'
if (Test-Path $shot) { Write-Host "Saved $shot"; exit 0 }
Write-Host 'No screenshot. See unreal/Saved/Logs/DangerClose.log'; exit 1
