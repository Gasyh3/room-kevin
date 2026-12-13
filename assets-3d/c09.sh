#!/usr/bin/env bash
# C09 — test de cuisson en style réaliste : enchaîne le script Blender, les optimisations et les vérifications.
#   1. scripts/c09_test.py (Blender 5.x Windows, headless depuis WSL) : blend/c09_test.blend, export/brut/c09.glb,
#      apercus/c09/blender.png, coutures_{mur,toit}.png et coutures_{mur,toit}_zoom.png ;
#   2. optimisation export/brut/c09.glb -> export/c09_webp.glb (meshopt + quantification, textures WebP) et, si
#      KTX-Software est installé, export/c09_ktx2.glb (ETC1S pour la couleur, UASTC pour normale, rugosité, AO) ;
#   3. vérification de chaque GLB optimisé (scripts/c09_verifier.py : JSON, textures décodées, réimport ; rendus
#      apercus/c09/coutures_{mur,toit}_zoom_webp.png avec les textures du GLB WebP) et inspect.
# S'arrête au premier problème (code de retour ≠ 0).
#
# Usage, depuis n'importe quel dossier (WSL2) :
#   bash assets-3d/c09.sh           # reconstruction
#   bash assets-3d/c09.sh --zero    # supprime d'abord tout ce que produit C09 (rien de C04)
# Blender : variable BLENDER si l'emplacement par défaut ne convient pas.
# KTX2 : gltf-transform 4.5.1 appelle la commande `ktx` de KTX-Software ≥ 4.4.0 (et non plus `toktx`).
# Journaux : assets-3d/controle/ (non versionné).

set -euo pipefail

GLTF_TRANSFORM_VERSION="4.5.1"   # @gltf-transform/cli, épinglée
GT=(npx --yes "@gltf-transform/cli@$GLTF_TRANSFORM_VERSION")
# On garde nœuds, noms et matériaux : pas de fusion, d'aplatissement, de palette, de simplification ni d'élagage.
GARDER=(--flatten false --join false --instance false --palette false --simplify false --prune false --resample false)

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
if command -v ktx > /dev/null 2>&1; then
  KTX="$(ktx --version 2>&1 | head -1)"
else
  KTX=""
fi
echo "=== $version_blender · @gltf-transform/cli $GLTF_TRANSFORM_VERSION · node $(node --version) · ktx ${KTX:-absent}"

CONTROLE="assets-3d/controle"
BRUT="assets-3d/export/brut"
EXPORT="assets-3d/export"
APERCUS="assets-3d/apercus/c09"

if [[ "${1:-}" == "--zero" ]]; then
  echo "=== --zero : suppression de blend/c09_test.blend, blend/cuisson_c09/, $BRUT/c09.glb, $EXPORT/c09_*.glb," \
       "$CONTROLE/*c09*, $APERCUS/{blender,coutures_*}.png"
  rm -rf assets-3d/blend/c09_test.blend assets-3d/blend/cuisson_c09 "$CONTROLE"/textures_c09
  rm -f "$BRUT"/c09.glb "$EXPORT"/c09_*.glb "$CONTROLE"/*c09* "$APERCUS"/blender.png "$APERCUS"/coutures_*.png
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

echo "=== c09_test (Blender)"
debut=$SECONDS
lancer_blender c09_test --python assets-3d/scripts/c09_test.py
grep -aE "^(\[uv\]|\[source\]|\[cuisson\]|\[mur\]|\[toit\]|\[raccord\]|TRIANGLES|\[export\]|\[apercu\])" \
  "$CONTROLE/c09_test.log"
echo "durée Blender : $((SECONDS - debut)) s"

brut="$BRUT/c09.glb"
[[ -f "$brut" ]] || { echo "ERREUR $brut absent" >&2; exit 1; }
variantes=(webp)

echo "=== optimisation WebP (gltf-transform $GLTF_TRANSFORM_VERSION)"
"${GT[@]}" optimize "$brut" "$EXPORT/c09_webp.glb" --compress meshopt --texture-compress webp \
    --texture-size 1024 "${GARDER[@]}" > "$CONTROLE/c09_webp.optimize.log" 2>&1 \
  || { cat "$CONTROLE/c09_webp.optimize.log" >&2; echo "ERREUR optimize webp" >&2; exit 1; }
echo "c09_webp : brut $(stat -c %s "$brut") octets -> optimisé $(stat -c %s "$EXPORT/c09_webp.glb") octets"

if [[ -n "$KTX" ]]; then
  echo "=== optimisation KTX2 (ETC1S couleur, UASTC normale / rugosité / AO)"
  tmp="$CONTROLE/c09_ktx2_etape"
  # NON TESTÉ en C09 (ktx absent du poste) : à valider au premier passage avec KTX-Software installé.
  "${GT[@]}" optimize "$brut" "$tmp.1.glb" --compress meshopt --texture-compress false "${GARDER[@]}" \
      > "$CONTROLE/c09_ktx2.optimize.log" 2>&1 \
    && "${GT[@]}" etc1s "$tmp.1.glb" "$tmp.2.glb" --slots "baseColorTexture" --quality 255 \
      >> "$CONTROLE/c09_ktx2.optimize.log" 2>&1 \
    && "${GT[@]}" uastc "$tmp.2.glb" "$EXPORT/c09_ktx2.glb" \
      --slots "{normalTexture,metallicRoughnessTexture,occlusionTexture}" --level 2 --rdo 1 --zstd 18 \
      >> "$CONTROLE/c09_ktx2.optimize.log" 2>&1 \
    || { cat "$CONTROLE/c09_ktx2.optimize.log" >&2; echo "ERREUR optimize ktx2" >&2; exit 1; }
  rm -f "$tmp".*.glb
  echo "c09_ktx2 : brut $(stat -c %s "$brut") octets -> optimisé $(stat -c %s "$EXPORT/c09_ktx2.glb") octets"
  variantes+=(ktx2)
else
  echo "=== KTX2 non produit : commande « ktx » absente (installer KTX-Software ≥ 4.4.0 pour export/c09_ktx2.glb)"
fi

echo "=== vérification par réimport"
for v in "${variantes[@]}"; do
  lancer_blender "verification_c09_$v" --python assets-3d/scripts/c09_verifier.py -- \
      "$EXPORT/c09_$v.glb" --brut "$brut" --format "$v"
  grep -aE "^(OK |ERREUR|ATTENTION|ORIGINE|REIMPORT|NOEUDS|MATERIAU|ORM|TEXTURE|NORMALE|RACCORD|COULEUR|TAILLE|VERIFICATION|extensions|\[apercu\])" \
    "$CONTROLE/verification_c09_$v.log"
done

echo "=== inspect"
for v in "${variantes[@]}"; do
  "${GT[@]}" inspect "$EXPORT/c09_$v.glb" --format md > "$CONTROLE/inspect_c09_$v.md" 2>&1 \
    || { cat "$CONTROLE/inspect_c09_$v.md" >&2; echo "ERREUR inspect $v" >&2; exit 1; }
  echo "c09_$v : $CONTROLE/inspect_c09_$v.md"
done

echo "=== aperçus Blender"
for png in "$APERCUS"/blender.png "$APERCUS"/coutures_{mur,toit}.png "$APERCUS"/coutures_{mur,toit}_zoom.png \
           "$APERCUS"/coutures_{mur,toit}_zoom_webp.png; do
  [[ -f "$png" ]] || { echo "ERREUR $png absent" >&2; exit 1; }
  taille=$(stat -c %s "$png")
  printf "%-42s %8d octets\n" "$png" "$taille"
  (( taille <= 600000 )) || { echo "ERREUR $png > 600 Ko" >&2; exit 1; }
done

echo "=== SHA-256"
sha256sum "$brut" "$EXPORT"/c09_*.glb "$APERCUS"/blender.png "$APERCUS"/coutures_*.png
echo "=== C09 terminé"
