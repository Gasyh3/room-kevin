#!/usr/bin/env bash
# Reconstruit les assets 3D de Kevin's Room (CONVENTIONS §1, §9, §10) :
#   1. les scripts Blender dans l'ordre (chacun écrit son .blend, ses aperçus et export/brut/<scène>.glb ; depuis A00b,
#      un GLB par scène : salon, bureau, chambre, extérieur ; maquettes *_test d'A00b, vrai salon depuis A01) ;
#   2. l'optimisation de chaque GLB brut vers export/<pièce>.glb (scripts/lib/optimiser.sh : gltf-transform
#      optimize sans compression de géométrie, textures WebP, puis optimiser.mjs : meshopt, __anim_* en float32) ;
#   3. la vérification de chaque GLB optimisé par réimport (scripts/lib/verification.py) et `inspect` ;
#   4. le contrôle des aperçus (≤ 600 Ko) et les SHA-256 de tout ce qui est produit.
# S'arrête au premier problème (code de retour ≠ 0). c04.sh et c09.sh restent à part (tests de cadrage).
#
# Usage, depuis n'importe quel dossier (WSL2) :
#   bash assets-3d/reconstruire.sh           # reconstruction (textures répétables lues dans le cache si valides)
#   bash assets-3d/reconstruire.sh --zero    # supprime d'abord tout ce que produisent les scripts de la chaîne, puis
#                                            # reconstruit (jamais apercus/a00/ ni les GLB de C04 et C09)
# Ordre : a00b_test avant a01_salon (comparaison.png d'A01 reprend apercus/a00b/led_jour.png) et avant a00c_apercus
# (aperçus des murs extérieurs bleus : rouvre blend/a00b_test.blend, rendus seulement, aucun export) ; a01_salon
# avant a02_salon (A02 : salon meublé, reprend la construction d'A01 ; comparaison.png d'A02 reprend
# apercus/a01/salon.png). Depuis A02, a01_salon exporte le salon vide dans blend/a01_salon.glb (non versionné) et
# a02_salon produit export/brut/salon.glb. Depuis A02b, a02_salon écrit ses aperçus dans apercus/a02b/ ;
# apercus/a02/ (salon d'A02) est une archive figée (comme apercus/a00/) : jamais effacée ni refaite, seulement
# contrôlée (taille, SHA-256) ; comparaison.png d'A02b en reprend salon.png.
# Depuis A03 : a03_salon remplace a02_salon dans la chaîne (salon meublé + petits objets des hobbys ; reprend la
# construction d'A01 et d'A02, a02_salon n'est plus qu'un module importé) et produit export/brut/salon.glb ; ses
# aperçus vont dans apercus/a03/ ; apercus/a02b/ devient une archive figée (comparaison.png d'A03 en reprend salon.png).
# Depuis A04 : a04_salon remplace a03_salon dans la chaîne (salon d'A03 + rideaux, tringle, affiches, plante,
# pochettes de face, boîtiers de jeux ; a03_salon n'est plus qu'un module importé) et produit export/brut/salon.glb ;
# ses aperçus vont dans apercus/a04/ ; apercus/a03/ devient une archive figée (comparaison.png d'A04 en reprend salon.png).
# Depuis A04b (fenêtre du salon agrandie, bibliothèque décalée) : a04_salon reste le script de la chaîne, ses aperçus
# vont dans apercus/a04b/ ; apercus/a04/ devient une archive figée (comparaison.png d'A04b en reprend salon.png).
# a00b_test et a01_salon lisent la fenêtre et le wp `fenetre` d'avant A04b (maison.json, salon.figees_avant_a04b) :
# leurs sorties ne changent pas ; le wp `bibliotheque` d'A07b y est absent (null dans le même bloc).
# Depuis A05 (personnage, trois variantes de proportions, CONVENTIONS §13) : a05_personnage après a04_salon (il importe
# export/brut/salon.glb tel quel pour apercus/a05/salon.png) ; aucun export (ni GLB, ni AO) ; aperçus dans apercus/a05/ ;
# references.png écrit HORS DÉPÔT (../a05_hors_depot/), seulement si ../references_personnage/ existe.
# Depuis A06 (personnage fini, V2 seule) : a06_personnage après a05_personnage (qui relit les valeurs figées d'A05,
# personnage.figees_avant_a06, et garde ses sorties) ; il écrit export/brut/personnage.glb, optimisé et vérifié comme les
# autres GLB ; puis « a06_personnage --relire » relit le GLB optimisé et rend apercus/a06/ depuis lui (journal ajouté à
# a06_personnage.log) ; references.png HORS DÉPÔT (../a06_hors_depot/).
# Depuis A07 (squelette, poids, poses, CONVENTIONS §13) : a07_personnage REMPLACE a06_personnage (importé comme module) ;
# il écrit export/brut/personnage.glb skinné, optimisé avec sa carte de normales en WebP sans perte (OPTIONS_PIECE), puis
# « a07_personnage --relire » pose le squelette du GLB optimisé et rend apercus/a07/ ; apercus/a06/ est une archive figée.
# Depuis A08 (animations, manga tenu, CONVENTIONS §13) : a08_personnage REMPLACE a07_personnage (importé comme module, avec
# a06_personnage) ; il écrit export/brut/personnage.glb animé, puis « a08_personnage --relire » joue les animations des GLB brut
# et optimisé et rend apercus/a08/ ; apercus/a07/ est une archive figée. Vidéos hors dépôt : videos_a08.sh, à part.
# Depuis A09 (fauteuil glissé vers le nord) : a04_salon et a08_personnage écrivent leurs aperçus dans apercus/a09/ ;
# apercus/a04b/, a05/ et a08/ deviennent des archives figées (elles montrent le fauteuil à son ancienne place) et
# a05_personnage, qui n'exportait rien, sort de la chaîne (module importé). a09_masquage.py (Python pur) mesure à la fin ce que
# le fauteuil cache à la caméra du salon.
# Depuis A10 (vinyles dans la colonne nord du meuble vinyle) : a04_salon et a08_personnage écrivent leurs aperçus dans
# apercus/a10/ ; apercus/a09/ devient une archive figée (comparaison.png et comparaison_coin.png en reprennent les images).
# Depuis A11 (trois pochettes côte à côte, une face par nœud) : a04_salon et a08_personnage écrivent leurs aperçus dans apercus/a11/ ;
# apercus/a10/ devient une archive figée (comparaison.png et comparaison_meuble.png en reprennent les images). apercus/a11/site_*.png :
# captures du site, faites à la main, que la chaîne ne sait pas refaire : gardées par --zero, seulement contrôlées (taille, SHA-256).
# Depuis A12 (le bureau) : a12_bureau, après a08_personnage, écrit export/brut/bureau.glb et apercus/a12/ ; bureau est vérifié
# après personnage (mémoire de la scène bureau + personnage) ; a12_masquage.py (Python pur) contrôle à la fin les trois zones de
# clic vues par la caméra. bureau_test (maquette d'A00b) reste dans la chaîne.
# Depuis A12b (chaise à dossier bas, points diplomes et competences) : a12_bureau écrit ses aperçus dans apercus/a12b/ ; apercus/a12/ devient
# une archive figée. À la fin, a12b_controle.py (Python pur) mesure le personnage assis et debout dans le bureau et compare les variantes
# de la chaise (controle/a12b_mesures.json), puis a12b_apercus.py (Blender) rend le personnage assis et la planche des variantes.
# Blender : variable BLENDER si l'emplacement par défaut ne convient pas.
# Journaux : assets-3d/controle/journaux/ (non versionnés).

set -euo pipefail

GLTF_TRANSFORM_VERSION="4.5.1"   # @gltf-transform/cli, épinglée (même version dans scripts/lib/optimiser.sh)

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
if command -v ktx > /dev/null 2>&1; then KTX="$(ktx --version 2>&1 | head -1)"; else KTX="absent"; fi
echo "=== $version_blender · @gltf-transform/cli $GLTF_TRANSFORM_VERSION · node $(node --version) · ktx $KTX"

JOURNAUX="assets-3d/controle/journaux"
BRUT="assets-3d/export/brut"
EXPORT="assets-3d/export"

# Scripts Blender, dans l'ordre. a00_test (socle v1, maison à deux niveaux) est gardé dans le dépôt mais retiré de
# la chaîne depuis A00b : il lit maison.json version 1 et ne tourne plus avec la version 2. a00b_test reste dans la
# chaîne (maquettes du bureau, de la chambre et de l'extérieur, référence du salon).
SCRIPTS=(
  a00b_test
  a01_salon
  a04_salon
  a08_personnage
  a12_bureau
  a00c_apercus
)
# Scènes exportées (un GLB par scène), dans l'ordre d'optimisation et de vérification, avec leurs attentes
# (arguments de verification.py). Un GLB brut sans attentes fait échouer la reconstruction.
PIECES=(
  salon_test
  bureau_test
  chambre_test
  exterieur_test
  salon
  personnage
  bureau
)
BUDGETS="--budget-structure 3000 --taille-max 1500000 --memoire-max-mo 64"
declare -A ATTENTES=(
  [salon_test]="--piece salon --wp 2 --lumieres 2 --zones 1 --anims 0 $BUDGETS"
  [bureau_test]="--piece bureau --wp 2 --lumieres 2 --zones 1 --anims 0 $BUDGETS"
  [chambre_test]="--piece chambre --wp 2 --lumieres 2 --zones 1 --anims 0 $BUDGETS"
  [exterieur_test]="--piece exterieur --wp 0 --lumieres 0 --zones 0 --anims 0 $BUDGETS"
  [salon]="--piece salon --wp 9 --lumieres 2 --zones 4 --anims 0 --fenetres 1 --vitres 1 --meubles 6 --assises 2 --petits-objets 22 --morphs 1 --budget-petits 3000 $BUDGETS"
  [personnage]="--piece personnage --taille-max 1500000 --memoire-max-mo 64"   # budgets propres : personnage.details.budget
  [bureau]="--piece bureau --wp 6 --lumieres 2 --zones 3 --anims 0 --fenetres 1 --vitres 1 --meubles 6 --assises 2 --petits-objets 29 --morphs 0 --budget-petits 3000 $BUDGETS"
)
# Produits de la chaîne (supprimés par --zero) : aperçus, AO, .blend.
APERCUS=(
  assets-3d/apercus/a00b
  assets-3d/apercus/a01
  assets-3d/apercus/a11
  assets-3d/apercus/a12b
  assets-3d/apercus/a00c
)
# Aperçus d'étapes dont le code a changé depuis (archives versionnées) : contrôlés, jamais effacés ni refaits.
FIGES=(
  assets-3d/apercus/a02
  assets-3d/apercus/a02b
  assets-3d/apercus/a03
  assets-3d/apercus/a04
  assets-3d/apercus/a04b
  assets-3d/apercus/a05
  assets-3d/apercus/a06
  assets-3d/apercus/a07
  assets-3d/apercus/a08
  assets-3d/apercus/a09
  assets-3d/apercus/a10
  assets-3d/apercus/a12
)
# GLB bruts hérités d'étapes retirées de la chaîne (gardés, ni optimisés ni vérifiés) : piece_test (a00_test, v1).
HERITES=(
  piece_test
)
# Compression des textures : WebP (KTX2 gardé dans lib/optimiser.sh, désactivé : KTX-Software non installé).
OPTION_TEXTURES=""
# A07 : carte de normales du personnage en WebP SANS PERTE (décision de Kévin), pour cette pièce seulement.
declare -A OPTIONS_PIECE=( [personnage]="--sans-perte" )

if [[ "${1:-}" == "--zero" ]]; then
  echo "=== --zero : suppression des produits de la chaîne (blend/a00b_*.blend, blend/a01_*.blend, blend/a01_salon.glb," \
       "blend/a02_*.blend, blend/a03_*.blend, blend/a04_*.blend, blend/a06_*.blend, blend/a06_tmp/, blend/a07_*.blend, blend/a07_tmp/, blend/a08_*.blend, blend/a08_tmp/, blend/a12_*.blend, blend/ao_a12/, blend/textures/, blend/ao_a00b/, blend/ao_a01/, blend/ao_a02/," \
       "blend/ao_a03/, blend/ao_a04/, blend/a00c_avant.png," \
       "export/brut/<scènes>, export/<scènes>, ${APERCUS[*]}, $JOURNAUX/) ; rien de C04, de C09, de apercus/a00/ ni de" \
       "${FIGES[*]}"
  rm -rf assets-3d/blend/textures assets-3d/blend/a06_tmp assets-3d/blend/a07_tmp assets-3d/blend/a08_tmp assets-3d/blend/ao_a00b assets-3d/blend/ao_a01 assets-3d/blend/ao_a02 assets-3d/blend/ao_a03 assets-3d/blend/ao_a04 assets-3d/blend/ao_a12 \
         "$JOURNAUX"
  for d in "${APERCUS[@]}"; do [[ ! -d "$d" ]] || find "$d" -mindepth 1 -maxdepth 1 ! -name 'site_*.png' -delete; done
  rm -f assets-3d/blend/a00b_*.blend assets-3d/blend/a00b_*.blend1 assets-3d/blend/a01_*.blend assets-3d/blend/a01_*.blend1 \
        assets-3d/blend/a01_salon.glb assets-3d/blend/a02_*.blend assets-3d/blend/a02_*.blend1 \
        assets-3d/blend/a03_*.blend assets-3d/blend/a03_*.blend1 assets-3d/blend/a04_*.blend assets-3d/blend/a04_*.blend1 \
        assets-3d/blend/a06_*.blend assets-3d/blend/a06_*.blend1 \
        assets-3d/blend/a07_*.blend assets-3d/blend/a07_*.blend1 \
        assets-3d/blend/a08_*.blend assets-3d/blend/a08_*.blend1 assets-3d/blend/a12_*.blend assets-3d/blend/a12_*.blend1 \
        assets-3d/blend/a00c_avant.png
  for piece in "${PIECES[@]}"; do rm -f "$BRUT/$piece.glb" "$EXPORT/$piece.glb"; done
fi
mkdir -p "$JOURNAUX" "$BRUT"

lancer_blender() {  # $1 = nom du journal, la suite = arguments de Blender
  local nom="$1"; shift
  local journal="$JOURNAUX/$nom.log"
  local statut=0
  "$BLENDER" -b --factory-startup --python-exit-code 1 "$@" > "$journal" 2>&1 || statut=$?
  sed -i 's/\r$//' "$journal"
  if [[ $statut -ne 0 ]] || grep -aqE "Traceback|^ERREUR" "$journal"; then
    grep -aE "^ERREUR|Traceback|Error" "$journal" >&2 || true
    echo "ERREUR $nom (code $statut) : voir $journal" >&2
    exit 1
  fi
}

LIGNES="^(CONTROLE|MEUBLES|OBJETS|VISIBILITE|MESURE|ASSISE|ZONE|CAMERA|ENTREE|WP|LAMES|APERCU|\[cache\]|\[cuisson\]|\[teinte\]|\[controle\]|\[raccord\]|COULEUR|IDEMPOTENCE|PENETRATION|VERRES|FAUTEUIL|PORTEE|SALON|PLAN|RACCORDS|TRIANGLES|MATERIAUX|NOEUDS|ARTICULATION|RELECTURE|SQUELETTE|POIDS|POSE|MANGA|ANIMATION|AMPLITUDES|ENCHAINEMENT|FONDU|APPROCHE|\[uv\]|\[export\]|\[apercu\]|\[a00c\]|CONTRASTE)"
for s in "${SCRIPTS[@]}"; do
  echo "=== $s (Blender)"
  debut=$SECONDS
  lancer_blender "$s" --python "assets-3d/scripts/$s.py"
  grep -aE "$LIGNES" "$JOURNAUX/$s.log"
  echo "durée Blender : $((SECONDS - debut)) s"
done

echo "=== optimisation (gltf-transform $GLTF_TRANSFORM_VERSION, textures ${OPTION_TEXTURES:-WebP})"
for piece in "${PIECES[@]}"; do
  [[ -n "${ATTENTES[$piece]+x}" ]] || { echo "ERREUR $piece : pas d'attentes de vérification (ATTENTES)" >&2; exit 1; }
  # shellcheck disable=SC2086
  JOURNAL="$JOURNAUX" bash assets-3d/scripts/lib/optimiser.sh "$BRUT/$piece.glb" "$EXPORT/$piece.glb" ${OPTIONS_PIECE[$piece]:-$OPTION_TEXTURES}
done
for brut in "$BRUT"/*.glb; do   # aucun GLB brut orphelin (seulement ceux des étapes aXX : c04_*, c09 à part)
  nom="$(basename "$brut" .glb)"
  [[ "$nom" =~ ^c0[0-9] ]] && continue
  [[ " ${HERITES[*]} " =~ " $nom " ]] && continue
  [[ " ${PIECES[*]} " =~ " $nom " ]] || { echo "ERREUR $brut : pièce inconnue de reconstruire.sh" >&2; exit 1; }
done

echo "=== vérification par réimport"
for piece in "${PIECES[@]}"; do
  # shellcheck disable=SC2086
  lancer_blender "verification_$piece" --python assets-3d/scripts/lib/verification.py -- \
      "$EXPORT/$piece.glb" --brut "$BRUT/$piece.glb" ${ATTENTES[$piece]}
  grep -aE "^(OK |ERREUR|ORIGINE|PETITS|ECART|REIMPORT|TEXTURE|COULEUR|NORMALE|MEMOIRE|TRIANGLES|TAILLE|VERIFICATION|extensions)" \
    "$JOURNAUX/verification_$piece.log"
done

echo "=== a08_personnage --relire (relecture de personnage.glb, aperçus depuis le GLB optimisé)"
lancer_blender a08_relecture --python assets-3d/scripts/a08_personnage.py -- --relire
grep -aE "$LIGNES" "$JOURNAUX/a08_relecture.log"
{ cat "$JOURNAUX/a08_relecture.log"; grep -a "^MEMOIRE" "$JOURNAUX/verification_personnage.log"; } >> "$JOURNAUX/a08_personnage.log"

echo "=== a09_masquage (Python pur : ce que le fauteuil cache à la caméra du salon)"
python3 assets-3d/scripts/a09_masquage.py | tee "$JOURNAUX/a09_masquage.log"

echo "=== a12_masquage (Python pur : zones de clic du bureau vues par sa caméra)"
python3 assets-3d/scripts/a12_masquage.py | tee "$JOURNAUX/a12_masquage.log"

echo "=== a12b_controle (Python pur : personnage assis sur la chaise, debout devant les zones, variantes de la chaise)"
python3 assets-3d/scripts/a12b_controle.py | tee "$JOURNAUX/a12b_controle.log"

echo "=== a12b_apercus (Blender : personnage assis, planche des variantes)"
lancer_blender a12b_apercus --python assets-3d/scripts/a12b_apercus.py
grep -aE "$LIGNES" "$JOURNAUX/a12b_apercus.log"

echo "=== inspect"
for piece in "${PIECES[@]}"; do
  npx --yes "@gltf-transform/cli@$GLTF_TRANSFORM_VERSION" inspect "$EXPORT/$piece.glb" --format md \
    > "$JOURNAUX/inspect_$piece.md" 2>&1 || { cat "$JOURNAUX/inspect_$piece.md" >&2; echo "ERREUR inspect $piece" >&2; exit 1; }
  echo "$piece : $JOURNAUX/inspect_$piece.md"
done

echo "=== aperçus"
for d in "${APERCUS[@]}" "${FIGES[@]}"; do
  for png in "$d"/*.png; do
    taille=$(stat -c %s "$png")
    printf "%-42s %8d octets · %s\n" "$png" "$taille" "$(file -b "$png" | cut -d, -f2-3)"
    (( taille <= 600000 )) || { echo "ERREUR $png > 600 Ko" >&2; exit 1; }
  done
done

echo "=== SHA-256"
for piece in "${PIECES[@]}"; do sha256sum "$BRUT/$piece.glb" "$EXPORT/$piece.glb"; done
for d in "${APERCUS[@]}" "${FIGES[@]}"; do sha256sum "$d"/*.png; done
echo "=== reconstruction terminée"
