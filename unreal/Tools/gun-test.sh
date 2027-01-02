# Pictures of the rifle in first person and of a soldier from outside, through a reload (from unreal/: sh Tools/gun-test.sh).
root=$(cygpath -w "$PWD")
shots=Saved/Screenshots/WindowsEditor
rm -f $shots/gun_* $shots/man_*
timeout 400 /d/Unreal/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe "$root\\DangerClose.uproject" '/Engine/Maps/Entry?game=/Script/DangerClose.DCGameMode' \
  -game -windowed -ResX=1280 -ResY=720 -nosplash -unattended -nosound -benchmark -fps=30 -dcgun -log -abslog="$root\\Saved\\Logs\\gun.log" >/dev/null 2>&1
grep -E 'Error:|Fatal' Saved/Logs/gun.log | head -8
py=/d/Unreal/UE_5.9/Engine/Binaries/ThirdParty/Python3/3.13/Win64/python.exe
$py -I Tools/montage.py Saved/gun.png 2 2 $shots/gun_*.png
$py -I Tools/montage.py Saved/man.png 4 3 $shots/man_*.png
