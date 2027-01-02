# One picture of each car, into Saved/cars.png (from unreal/: sh Tools/car-test.sh).
root=$(cygpath -w "$PWD")
shots=Saved/Screenshots/WindowsEditor
rm -f $shots/car_*
timeout 400 /d/Unreal/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe "$root\\DangerClose.uproject" '/Engine/Maps/Entry?game=/Script/DangerClose.DCGameMode' \
  -game -windowed -ResX=1280 -ResY=720 -nosplash -unattended -nosound -benchmark -fps=30 -dccars -log -abslog="$root\\Saved\\Logs\\cars.log" >/dev/null 2>&1
grep -E 'Error:|Fatal' Saved/Logs/cars.log | head -8
py=/d/Unreal/UE_5.9/Engine/Binaries/ThirdParty/Python3/3.13/Win64/python.exe
$py -I Tools/montage.py Saved/cars.png 3 2 $shots/car_*.png
