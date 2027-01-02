# Two in-game pictures, one from each camera, into Saved/Screenshots/WindowsEditor (from unreal/: sh Tools/shot.sh).
root=$(cygpath -w "$PWD")
rm -f Saved/Screenshots/WindowsEditor/play_*
timeout 400 /d/Unreal/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe "$root\\DangerClose.uproject" '/Engine/Maps/Entry?game=/Script/DangerClose.DCGameMode' \
  -game -windowed -ResX=1920 -ResY=1080 -nosplash -unattended -dcshot $1 -log -abslog="$root\\Saved\\Logs\\shot.log" >/dev/null 2>&1
ls Saved/Screenshots/WindowsEditor/ | grep play
grep -E 'Error:|Fatal' Saved/Logs/shot.log | head -8
