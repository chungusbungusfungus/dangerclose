# Many games played by computer (from unreal/): sh Tools/balance.sh [-games=100 -count=1.2 -hp=135 -bite=16 -cost=300 ...]
root=$(cygpath -w "$PWD")
timeout 550 /d/Unreal/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe "$root\\DangerClose.uproject" '/Engine/Maps/Entry?game=/Script/DangerClose.DCGameMode' \
  -game -nullrhi -nosound -unattended -dcauto "$@" -log -abslog="$root\\Saved\\Logs\\auto.log" >/dev/null 2>&1
echo "== $*"; grep -oE 'DCAUTO.*' Saved/Logs/auto.log | cut -c8-
