# Art build scripts

These turn downloaded CC0 source data into the files in `public/assets/`. See `ASSETS.md`.
Run them with the `bpy` package (Blender as a Python module) from a venv outside the repo:

    python3 -m venv /tmp/artvenv && /tmp/artvenv/bin/pip install bpy numpy pillow
    git clone https://github.com/abdulrehman043/humanforge /tmp/humanforge   # commit b629cbc, data only
    # official MakeHuman packs (CC0): makehuman_system_assets, shoes01, shirts01, skins02, and for the
    # zombies pants01 (their trousers and skirts) and bodyparts05 (moustache and beard), from
    # https://files.makehumancommunity.org/asset_packs/<pack>/<pack>_cc0.zip, each unzipped into /tmp/mhpacks/<pack>/
    export MH_PACKS=/tmp/mhpacks
    /tmp/artvenv/bin/python tools/art/build_characters.py /tmp/humanforge/assets/human public/assets \
        soldier soldier_b arms \
        zombie zombie_b zombie_c zombie_d zombie_e zombie_f zombie_g zombie_h
    /tmp/artvenv/bin/python tools/art/build_rifle.py public/assets
    /tmp/artvenv/bin/python tools/art/build_street.py public/assets

The source clone is data only: never run code from inside it.

When several people are building at once, use `tools/art/build.sh <names>`: it takes a lock first.
`POSES_ONLY=1 tools/art/build.sh soldier arms` rewrites just the soldier and arm poses.
