#!/usr/bin/env bash
# A08 — vidéos des animations du personnage, HORS DÉPÔT (../a08_apercus_animes/). À part de reconstruire.sh, après lui : rend
# les images depuis export/personnage.glb à la caméra du salon, en PARTS processus Blender, puis les assemble en MP4.
# Usage : bash assets-3d/videos_a08.sh [PARTS]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
BLENDER="${BLENDER:-/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe}"
PARTS="${1:-4}"
SORTIE="../a08_apercus_animes"
SCRIPT=assets-3d/scripts/a08_personnage.py
mkdir -p "$SORTIE/images"
find "$SORTIE/images" -name '*.png' -delete
for i in $(seq 0 $((PARTS - 1))); do
  "$BLENDER" -b --factory-startup --python-exit-code 1 --python "$SCRIPT" -- --video "$i" "$PARTS" > "$SORTIE/images/part_$i.log" 2>&1 &
done
code=0
for j in $(jobs -p); do wait "$j" || code=1; done
[[ $code -eq 0 ]] || { grep -aE "^ERREUR|Error" "$SORTIE"/images/part_*.log >&2; exit 1; }
"$BLENDER" -b --factory-startup --python-exit-code 1 --python "$SCRIPT" -- --assembler > "$SORTIE/images/assembler.log" 2>&1 \
  || { grep -aE "^ERREUR|Error" "$SORTIE/images/assembler.log" >&2; exit 1; }
grep -aE "^(VIDEO|SCENARIO)" "$SORTIE/images/assembler.log"
