"""Export every /Game/Audio sound to Saved/AudioWav as WAV, so it can be measured (Tools/audio-stats.py)."""
import unreal, os
out = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "AudioWav")
os.makedirs(out, exist_ok=True)
n = 0
for path in unreal.EditorAssetLibrary.list_assets("/Game/Audio"):
    sound = unreal.EditorAssetLibrary.load_asset(path)
    t = unreal.AssetExportTask()
    t.object = sound
    t.filename = os.path.join(out, sound.get_name() + ".wav")
    t.automated = True
    t.replace_identical = True
    t.prompt = False
    n += unreal.Exporter.run_asset_export_task(t)
unreal.log("SOUNDS exported %d" % n)
