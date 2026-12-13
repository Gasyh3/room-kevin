#!/usr/bin/env bash
# C04 — test de faisabilité : enchaîne le script Blender, l'optimisation et la vérification par réimport.
#   1. scripts/c04_test.py (Blender 5.x Windows, headless depuis WSL) : blend/c04_test.blend,
#      export/brut/c04_A.glb et c04_B.glb, apercus/c04/blender_A.png et blender_B.png ;
#   2. optimisation export/brut/*.glb -> export/*.glb (gltf-transform : meshopt + quantification, textures WebP) ;
#   3. vérification de chaque GLB optimisé par réimport (scripts/c04_verifier.py) et inspect.
# S'arrête au premier problème (code de retour ≠ 0).
#
# Usage, depuis n'importe quel dossier (WSL2) :
#   bash assets-3d/c04.sh           # reconstruction
#   bash assets-3d/c04.sh --zero    # supprime d'abord blend/, export/, controle/ et les rendus Blender de C04
# Blender : variable BLENDER si l'emplacement par défaut ne convient pas.
# Journaux : assets-3d/controle/ (non versionné).

set -euo pipefail

GLTF_TRANSFORM_VERSION="4.5.1"   # @gltf-transform/cli, épinglée
declare -A TEXTURES=( [c04_A]=5 [c04_B]=3 )   # A : couleur mur + toit, AO sol + mur + toit ; B : AO sol + mur + toit

ICI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ICI/.."   # racine du dépôt : chemins relatifs passés à Blender (il voit \\wsl.localhost\...)

if [[ -z "${BLENDER:-}" ]]; then
  for candidat in \
      "/mnt/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" \
      "$(command -v blender || true)"; do
    if [[ -n "$candidat" && -x "$candidat" ]]; then BLENDER="$candidat"; break; fi
  done
fi
[[ -n "${BLENDER:-}" ]] || { echo "ERREUR Blender introuvable : définir BLENDER" >&2; exit 1; }
version_blender="$("$BLENDER" --version 2>/dev/null | head -1 | tr -d '\r')"
[[ "$version_blender" =~ ^Blender\ 5\. ]] || { echo "ERREUR Blender 5.x attendu, trouvé : $version_blender" >&2; exit 1; }
echo "=== $version_blender · @gltf-transform/cli $GLTF_TRANSFORM_VERSION · node $(node --version)"

CONTROLE="assets-3d/controle"
BRUT="assets-3d/export/brut"
EXPORT="assets-3d/export"

if [[ "${1:-}" == "--zero" ]]; then
  echo "=== --zero : suppression de assets-3d/blend/, $EXPORT/c04_*.glb, $BRUT/, $CONTROLE/, apercus/c04/blender_*.png"
  rm -rf assets-3d/blend "$BRUT" "$CONTROLE"
  rm -f "$EXPORT"/c04_*.glb assets-3d/apercus/c04/blender_*.png
fi
mkdir -p "$CONTROLE" "$BRUT"

lancer_blender() {  # $1 = nom du journal, la suite = arguments de Blender
  local nom="$1"; shift
  local journal="$CONTROLE/$nom.log"
  local statut=0
  "$BLENDER" -b --factory-startup --python-exit-code 1 "$@" > "$journal" 2>&1 || statut=$?
  sed -i 's/\r$//' "$journal"
  if [[ $statut -ne 0 ]] || grep -aqE "Traceback|^ERREUR" "$journal"; then
    grep -aE "^ERREUR|Traceback|Error" "$journal" >&2 || true
    echo "ERREUR $nom (code $statut) : voir $journal" >&2
    exit 1
  fi
}

echo "=== c04_test (Blender)"
debut=$SECONDS
lancer_blender c04_test --python assets-3d/scripts/c04_test.py
grep -aE "^(\[uv\]|\[cuisson\]|\[blendkit\]|\[contour\]|TRIANGLES|\[export\]|\[apercu\])" "$CONTROLE/c04_test.log"
echo "durée Blender : $((SECONDS - debut)) s"

echo "=== optimisation (gltf-transform $GLTF_TRANSFORM_VERSION)"
for v in c04_A c04_B; do
  brut="$BRUT/$v.glb"
  sortie="$EXPORT/$v.glb"
  [[ -f "$brut" ]] || { echo "ERREUR $brut absent" >&2; exit 1; }
  # meshopt (avec quantification) + textures WebP ; on garde nœuds, noms et matériaux (pas de fusion,
  # pas d'aplatissement, pas de palette, pas de simplification, pas d'élagage).
  npx --yes "@gltf-transform/cli@$GLTF_TRANSFORM_VERSION" optimize "$brut" "$sortie" \
      --compress meshopt --texture-compress webp --texture-size 1024 \
      --flatten false --join false --instance false --palette false --simplify false --prune false \
      --resample false > "$CONTROLE/$v.optimize.log" 2>&1 \
    || { cat "$CONTROLE/$v.optimize.log" >&2; echo "ERREUR optimize $v" >&2; exit 1; }
  echo "$v : brut $(stat -c %s "$brut") octets -> optimisé $(stat -c %s "$sortie") octets"
done

echo "=== vérification par réimport"
for v in c04_A c04_B; do
  lancer_blender "verification_$v" --python assets-3d/scripts/c04_verifier.py -- \
      "$EXPORT/$v.glb" --brut "$BRUT/$v.glb" --textures "${TEXTURES[$v]}"
  grep -aE "^(OK |ERREUR|ATTENTION|ORIGINE|REIMPORT|NOEUDS|MATERIAUX|TEXTURES|TAILLE|VERIFICATION|extensions)" \
    "$CONTROLE/verification_$v.log"
done

echo "=== inspect"
for v in c04_A c04_B; do
  npx --yes "@gltf-transform/cli@$GLTF_TRANSFORM_VERSION" inspect "$EXPORT/$v.glb" --format md \
    > "$CONTROLE/inspect_$v.md" 2>&1 || { cat "$CONTROLE/inspect_$v.md" >&2; echo "ERREUR inspect $v" >&2; exit 1; }
  echo "$v : $CONTROLE/inspect_$v.md"
done

echo "=== aperçus Blender"
for png in assets-3d/apercus/c04/blender_A.png assets-3d/apercus/c04/blender_B.png; do
  taille=$(stat -c %s "$png")
  printf "%-40s %8d octets\n" "$png" "$taille"
  (( taille <= 600000 )) || { echo "ERREUR $png > 600 Ko" >&2; exit 1; }
done

echo "=== SHA-256"
sha256sum "$BRUT"/c04_A.glb "$BRUT"/c04_B.glb "$EXPORT"/c04_A.glb "$EXPORT"/c04_B.glb
echo "=== C04 terminé"
