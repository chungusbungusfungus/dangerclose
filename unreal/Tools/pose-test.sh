# Close pictures of a soldier from all sides (idle, reload, walk) and of the dead (from unreal/: sh Tools/pose-test.sh).
root=$(cygpath -w "$PWD")
shots=Saved/Screenshots/WindowsEditor
rm -f $shots/pose_*
timeout 400 /d/Unreal/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe "$root\\DangerClose.uproject" '/Engine/Maps/Entry?game=/Script/DangerClose.DCGameMode' \
  -game -windowed -ResX=1280 -ResY=720 -nosplash -unattended -nosound -benchmark -fps=30 -dcposes -log -abslog="$root\\Saved\\Logs\\pose.log" >/dev/null 2>&1
grep -E 'Error:|Fatal|DCBONE' Saved/Logs/pose.log | head -20
py=/d/Unreal/UE_5.9/Engine/Binaries/ThirdParty/Python3/3.13/Win64/python.exe
$py -I Tools/montage.py Saved/pose.png 5 3 $shots/pose_idle*.png $shots/pose_reload*.png $shots/pose_walk*.png
$py -I Tools/montage.py Saved/dead.png 3 2 $shots/pose_zdead*.png
