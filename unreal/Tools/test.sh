# Hands-off checks (from unreal/: sh Tools/test.sh): five games with nobody playing, then the keys pressed by script.
root=$(cygpath -w "$PWD")
for mode in auto input; do
  timeout 300 /d/Unreal/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe "$root\\DangerClose.uproject" '/Engine/Maps/Entry?game=/Script/DangerClose.DCGameMode' \
    -game -nullrhi -nosound -unattended -dc$mode -log -abslog="$root\\Saved\\Logs\\$mode.log" >/dev/null 2>&1
  grep -oE 'DC(AUTO|INPUT|SOUND).*|Fatal error.*' Saved/Logs/$mode.log
done
