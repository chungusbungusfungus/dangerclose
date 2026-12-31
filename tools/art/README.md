# Art build scripts

These turn downloaded CC0 source data into the files in `public/assets/`. See `ASSETS.md`.
Run them with the `bpy` package (Blender as a Python module) from a venv outside the repo:

    python3 -m venv /tmp/artvenv && /tmp/artvenv/bin/pip install bpy numpy pillow
    git clone https://github.com/abdulrehman043/humanforge /tmp/humanforge   # commit b629cbc, data only
    /tmp/artvenv/bin/python tools/art/build_characters.py /tmp/humanforge/assets/human public/assets
    /tmp/artvenv/bin/python tools/art/build_rifle.py public/assets
    /tmp/artvenv/bin/python tools/art/build_street.py public/assets

The source clone is data only: never run code from inside it.
