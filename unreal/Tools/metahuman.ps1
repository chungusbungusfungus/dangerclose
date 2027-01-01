# Make the MetaHuman soldier and zombie. Needs the editor signed in to Epic.
param([string]$Engine = 'D:\Unreal\UE_5.9')
$root = Split-Path $PSScriptRoot
$script = (Join-Path $PSScriptRoot 'metahuman.py') -replace '\\', '/'
$arguments = "`"$root\DangerClose.uproject`" -ExecCmds=`"py $script`" -nosplash -log"
$editor = Start-Process "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $arguments -PassThru
if (-not $editor.WaitForExit(900000)) { Write-Host "Editor still open after 15 minutes (process $($editor.Id))"; exit 1 }
Select-String -Path (Join-Path $root 'Saved\Logs\DangerClose.log') -Pattern 'METAHUMAN|LogMetaHuman.*(Error|Warning)' | Select-Object -Last 30 | ForEach-Object Line
