# Play sounds at set distances in the real game, record the output and print levels (from unreal/: sh Tools/audio-test.sh).
root=$(cygpath -w "$PWD")
rm -f Saved/BouncedWavFiles/AudioTest.wav
timeout 300 /d/Unreal/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe "$root\\DangerClose.uproject" '/Engine/Maps/Entry?game=/Script/DangerClose.DCGameMode' \
  -game -windowed -ResX=640 -ResY=360 -nosplash -unattended -dcaudio -log -abslog="$root\\Saved\\Logs\\audio.log" >/dev/null 2>&1
grep -E 'DCAUDIO|DCSOUND|Fatal' Saved/Logs/audio.log | head -8
/d/Unreal/UE_5.9/Engine/Binaries/ThirdParty/Python3/3.13/Win64/python.exe -I Tools/audio-falloff.py Saved/BouncedWavFiles/AudioTest.wav
