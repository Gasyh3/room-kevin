#!/usr/bin/env bash
# Optimisation d'un GLB brut de Kevin's Room (CONVENTIONS §9). Appelé par reconstruire.sh pour chaque pièce.
#   1. gltf-transform optimize SANS compression de géométrie : dédoublonnage, soudure, textures en WebP 1024 px ;
#      on garde nœuds, noms, empties et matériaux (--prune false, --flatten / --join / --instance false…) ;
#   2. lib/optimiser.mjs : meshopt + quantification, positions des __anim_* gardées en float32 (origine = pivot).
# Option --ktx2 (DÉSACTIVÉE par défaut, jamais lancée en A00 : KTX-Software n'est pas installé) : textures en
# KTX2 (ETC1S pour la couleur, UASTC pour normale, rugosité/AO), branche reprise de c09.sh, NON TESTÉE.
#
# Option --sans-perte (A07, personnage seulement) : textures en WebP sans perte.
#
# Usage, depuis la racine du dépôt :
#   bash assets-3d/scripts/lib/optimiser.sh <brut.glb> <sortie.glb> [--ktx2]
# Journal : <sortie>.log à côté du fichier intermédiaire (dossier controle/ conseillé par l'appelant via JOURNAL).

set -euo pipefail

GLTF_TRANSFORM_VERSION="4.5.1"   # @gltf-transform/cli, épinglée (même version que C04, C09 et optimiser.mjs)
GT=(npx --yes "@gltf-transform/cli@$GLTF_TRANSFORM_VERSION")
# On garde nœuds, noms, empties et matériaux : pas de fusion, d'aplatissement, de palette, de simplification,
# d'élagage (sans --prune false, les empties — points de passage, lumières, ancres — seraient supprimés).
GARDER=(--flatten false --join false --instance false --palette false --simplify false --prune false --resample false)

brut="${1:?usage : optimiser.sh <brut.glb> <sortie.glb> [--ktx2]}"
sortie="${2:?usage : optimiser.sh <brut.glb> <sortie.glb> [--ktx2]}"
ktx2="${3:-}"   # "", --ktx2 ou --sans-perte
JOURNAL="${JOURNAL:-assets-3d/controle}"
nom="$(basename "$sortie" .glb)"
mkdir -p "$JOURNAL"
tmp="$JOURNAL/$nom.etape1.glb"
log="$JOURNAL/$nom.optimiser.log"
: > "$log"

[[ -f "$brut" ]] || { echo "ERREUR $brut absent" >&2; exit 1; }

if [[ "$ktx2" == "--ktx2" ]]; then
  command -v ktx > /dev/null 2>&1 || { echo "ERREUR --ktx2 demandé mais « ktx » (KTX-Software ≥ 4.4.0) absent" >&2; exit 1; }
  # NON TESTÉ (ktx absent du poste en C09 et A00) : à valider au premier passage avec KTX-Software installé.
  "${GT[@]}" optimize "$brut" "$tmp.0.glb" --compress false --texture-compress false "${GARDER[@]}" >> "$log" 2>&1 \
    && "${GT[@]}" etc1s "$tmp.0.glb" "$tmp.1.glb" --slots "baseColorTexture" --quality 255 >> "$log" 2>&1 \
    && "${GT[@]}" uastc "$tmp.1.glb" "$tmp" \
         --slots "{normalTexture,metallicRoughnessTexture,occlusionTexture}" --level 2 --rdo 1 --zstd 18 >> "$log" 2>&1 \
    || { cat "$log" >&2; echo "ERREUR optimize ktx2 $nom" >&2; exit 1; }
  rm -f "$tmp".0.glb "$tmp".1.glb
elif [[ "$ktx2" == "--sans-perte" ]]; then
  # A07 : textures en WebP SANS PERTE (carte de normales du personnage) ; le reste comme d'habitude
  "${GT[@]}" optimize "$brut" "$tmp.0.glb" --compress false --texture-compress false --texture-size 1024 "${GARDER[@]}" >> "$log" 2>&1 \
    && "${GT[@]}" webp "$tmp.0.glb" "$tmp" --lossless true >> "$log" 2>&1 \
    || { cat "$log" >&2; echo "ERREUR optimize webp sans perte $nom" >&2; exit 1; }
  rm -f "$tmp".0.glb
elif [[ -z "$ktx2" ]]; then
  "${GT[@]}" optimize "$brut" "$tmp" --compress false --texture-compress webp --texture-size 1024 "${GARDER[@]}" \
      >> "$log" 2>&1 || { cat "$log" >&2; echo "ERREUR optimize webp $nom" >&2; exit 1; }
else
  echo "ERREUR option inconnue : $ktx2" >&2; exit 1
fi

npx --yes -p "@gltf-transform/cli@$GLTF_TRANSFORM_VERSION" node assets-3d/scripts/lib/optimiser.mjs "$tmp" "$sortie" \
    >> "$log" 2>&1 || { cat "$log" >&2; echo "ERREUR optimiser.mjs $nom" >&2; exit 1; }
grep -a "^\[optimiser\]" "$log" | grep -v "écrit :" || true
echo "$nom : brut $(stat -c %s "$brut") · intermédiaire $(stat -c %s "$tmp") · optimisé $(stat -c %s "$sortie") octets"
rm -f "$tmp"
