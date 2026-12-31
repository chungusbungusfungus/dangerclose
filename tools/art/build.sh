#!/bin/sh
# Builds characters one caller at a time:  tools/art/build.sh soldier zombie_b
# ART_WORK holds the venv, the humanforge clone and the unzipped MakeHuman packs (see README.md).
set -e
cd "$(dirname "$0")/../.."
W=${ART_WORK:-/tmp/claude-0/s/978542647624/scratchpad}
export MH_PACKS=${MH_PACKS:-$W/mhoff/x}
exec flock "$W/chars.lock" "$W/venv/bin/python" tools/art/build_characters.py "${MH_HUMAN:-$W/dl/hf/repo/assets/human}" public/assets "$@"
