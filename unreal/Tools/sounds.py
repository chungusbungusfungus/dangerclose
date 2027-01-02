"""Import public/assets/audio into /Game/Audio.

Run with: UnrealEditor-Cmd.exe DangerClose.uproject -run=pythonscript -script=Tools/sounds.py
"""
import glob
import os
import unreal

repo = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "..")
tasks = []
audio = os.path.join(repo, "public", "assets", "audio")
for path in sorted(glob.glob(os.path.join(audio, "*.mp3")) + glob.glob(os.path.join(audio, "*.wav"))):
    task = unreal.AssetImportTask()
    task.filename = os.path.abspath(path)
    task.destination_path = "/Game/Audio"
    task.automated = True
    task.replace_existing = True
    task.save = True
    tasks.append(task)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
unreal.log("SOUNDS imported %d of %d" % (sum(1 for t in tasks if t.imported_object_paths), len(tasks)))
