# Build the night street scene, save unreal/Saved/Street/*.png and quit, with no clicks.
param([string]$Engine = 'D:\Unreal\UE_5.9')
$root = Split-Path $PSScriptRoot
Push-Location (Split-Path $root)
node unreal/Tools/pose.mjs
$posed = $LASTEXITCODE
Pop-Location
if ($posed -ne 0) { exit 1 }
# the posed people are rebaked each run, so import them afresh
Get-ChildItem (Join-Path $root 'Content\Street\Models') -Directory -ErrorAction SilentlyContinue |
    Where-Object Name -match '^(z_|soldier_)' | Remove-Item -Recurse -Force
$script = (Join-Path $PSScriptRoot 'street.py') -replace '\\', '/'
$arguments = "`"$root\DangerClose.uproject`" -ExecCmds=`"py $script`" -unattended -nosplash -log"
$started = Get-Date
$editor = Start-Process "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $arguments -PassThru
if (-not $editor.WaitForExit(1500000)) { Write-Host "Editor still open after 25 minutes (process $($editor.Id))"; exit 1 }
$shots = @(Get-ChildItem (Join-Path $root 'Saved\Street\*.png') -ErrorAction SilentlyContinue | Where-Object LastWriteTime -gt $started)
Write-Host "$($shots.Count) of 3 pictures in $root\Saved\Street"
if ($shots.Count -eq 3) { exit 0 }
Write-Host 'See unreal/Saved/Logs/DangerClose.log'; exit 1
