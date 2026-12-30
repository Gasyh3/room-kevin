"use client";

import { OrthographicCamera } from "@react-three/drei";
import { Canvas, type RootState, useFrame, useThree } from "@react-three/fiber";
import { Fragment, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { AgXToneMapping, type OrthographicCamera as CameraOrtho, SRGBColorSpace, Vector3 } from "three";
import { BROUILLARD } from "@/lib/ambiance";
import { tailleOmbres } from "@/lib/appareil";
import { Atmosphere } from "@/lib/atmosphere";
import {
  type Cadre,
  cadrerBoite,
  cadrerSerre,
  estPetit,
  hauteurVisible,
  MARGE_SERREE,
  MARGE_ZONE,
} from "@/lib/cadrage";
import { Eclairage } from "@/lib/eclairage";
import { ambianceVoulue, teinterPage, useHorloge } from "@/lib/horloge";
import { Imagerie } from "@/lib/imagerie";
import { Lecteur } from "@/lib/lecteur";
import { chargerPersonnage, chargerPiece, liberer, type Personnage, type Piece } from "@/lib/modeles";
import { mouvementReduit } from "@/lib/mouvement";
import { useNavigation } from "@/lib/navigation";
import { estEssai, lireParametres, lireVue } from "@/lib/parametres";
import { publierRoom } from "@/lib/room";
import { type SceneDisponible, SCENES } from "@/lib/scenes";
import { Trajet } from "@/lib/trajet";
import { Visee } from "@/lib/visee";
import { ZONE_MANGA } from "@/lib/visite";
import { type Cible, ENSEMBLE } from "@/lib/vues";
import { Ambiance, BOUTON_HAUT, PASTILLE } from "./Ambiance";
import { Annonce } from "./Annonce";
import { Barre } from "./Barre";
import { ChoixPiece } from "./ChoixPiece";
import { ContextePerdu } from "./ContextePerdu";
import { Interaction } from "./Interaction";
import { LienMentions } from "./LienMentions";
import { Message } from "./Message";
import { Panneau } from "./Panneau";
import { PauseAnimations } from "./PauseAnimations";
import { Repli } from "./Repli";

/** Gardés d'une pièce à l'autre : le personnage, et les lumières avec leur carte d'ombres. */
interface Garde {
  personnage: Personnage;
  lecteur: Lecteur;
  atmosphere: Atmosphere;
}

interface Contenu extends Garde {
  piece: Piece;
  visee: Visee;
  eclairage: Eclairage;
  imagerie: Imagerie;
}

function garder(piece: Piece, personnage: Personnage): Garde {
  const noms = personnage.clips.map((c) => c.name);
  const marches = noms.filter((n) => personnage.extras.animations[n]?.vitesse_m_s !== undefined);
  const { search } = window.location;
  const lecteur = new Lecteur(
    personnage,
    piece,
    lireParametres(search, noms, marches),
    estEssai(search, noms),
  );
  const atmosphere = new Atmosphere(piece.decor, ambianceVoulue(useHorloge.getState()), tailleOmbres());
  return { personnage, lecteur, atmosphere };
}

/** Charge une pièce sans rien changer à l'image. `garde` : ce qui vient de la pièce d'avant. */
async function preparer(nom: SceneDisponible, garde: Garde | null): Promise<Contenu> {
  const [piece, personnage] = await Promise.all([
    chargerPiece(nom),
    garde?.personnage ?? chargerPersonnage(),
  ]);
  const { lecteur, atmosphere } = garde ?? garder(piece, personnage);
  return {
    piece,
    personnage,
    lecteur,
    atmosphere,
    visee: new Visee(piece.scene, piece.zones, personnage.support),
    eclairage: new Eclairage(piece.zones, atmosphere.survol),
    imagerie: new Imagerie(piece),
  };
}

/** Fin réelle du fondu, même si la machine prend du retard ; tout de suite s'il est interrompu ou absent. */
const finFondu = (cadre: HTMLElement | null) =>
  Promise.allSettled(cadre?.getAnimations().map((a) => a.finished) ?? []);

const leNom = (piece: SceneDisponible) => SCENES[piece].nom.toLowerCase();

/** Change de pièce d'un coup, avant toute image : la nouvelle s'installe et l'ancienne quitte la carte graphique. */
function Passage({ contenu }: { contenu: Contenu }) {
  const affiche = useRef(contenu);
  useLayoutEffect(() => {
    if (affiche.current === contenu) return;
    const { piece, lecteur, atmosphere } = contenu;
    lecteur.entrer(piece);
    atmosphere.entrer(piece.decor);
    liberer(affiche.current.piece);
    affiche.current = contenu;
  }, [contenu]);
  return null;
}

/** Zones où il s'arrête à côté : sur un petit écran, ou panneau ouvert, une image serrée sur la zone le couperait. */
const ZONES_A_COTE: readonly Cible[] = ["musique", "projets", "diplomes", "competences"];

/**
 * Caméra orthographique, d'azimut et d'élévation fixes : seuls changent le point visé et la hauteur visible. Dans la
 * vue Manga, elle suit le personnage dès qu'il quitte la bibliothèque avec son tome.
 */
function Camera({ piece, lecteur }: { piece: Piece; lecteur: Lecteur }) {
  const camera = useRef<CameraOrtho>(null);
  const trajet = useRef<Trajet>(null);
  const invalidate = useThree((s) => s.invalidate);
  const { width, height } = useThree((s) => s.size);
  const vue = useNavigation((s) => s.vue);
  const barre = useNavigation((s) => s.barre);
  // `undefined` quand le panneau est fermé : le cadre ne dépend alors pas de lui.
  const panneau = useNavigation((s) => (s.panneau ? s.reserve : undefined));
  // Déjà cadré : la même vue, sur un autre format d'écran, se recadre sans mouvement.
  const cadree = useRef({ vue, ouvert: panneau !== undefined });

  const appliquer = useCallback(
    ({ centre, hauteur }: Cadre) => {
      if (!camera.current) return;
      const { cible, vers, distance } = piece.camera;
      const point = new Vector3(...centre);
      // La caméra glisse dans un plan fixe : la profondeur de chaque objet, donc le brouillard, ne change pas.
      const recul = distance + cible.position.clone().sub(point).dot(vers);
      camera.current.position.copy(point).addScaledVector(vers, recul);
      camera.current.lookAt(point);
      // Le cadre de la caméra mesure l'écran en pixels : le zoom est le nombre de pixels par mètre.
      camera.current.zoom = height / hauteur;
      camera.current.updateProjectionMatrix();
      // Sans attendre la prochaine image : un clic vise avec la caméra telle qu'elle est.
      camera.current.updateMatrixWorld();
    },
    [piece, height],
  );

  /** Ce que la caméra doit montrer maintenant. */
  const viser = useCallback((): Cadre => {
    const { cible, vers, orthoHauteur } = piece.camera;
    const ecran = { largeur: width, hauteur: height, barre, panneau };
    const petit = estPetit(width, height);
    const suivi = lecteur.suivi(vue);
    const boite = suivi ?? piece.zones.find((z) => z.cible === vue)?.boite;
    if (boite) {
      // Petit écran : la bibliothèque et tout le trajet, sinon il part de derrière la barre.
      if (petit && vue === ZONE_MANGA && !suivi && !panneau)
        return cadrerSerre(boite, vers.toArray(), ecran, MARGE_ZONE, lecteur.depart);
      const aCote = petit || panneau ? ZONES_A_COTE.find((z) => z === vue) : undefined;
      if (!aCote) return cadrerBoite(boite, vers.toArray(), ecran);
      // Couché, les boutons sont à gauche : toute la hauteur au-dessus de la barre sert, comme avec un panneau.
      const place = width < height ? ecran : { ...ecran, panneau: panneau ?? { droite: 0, bas: barre } };
      return cadrerBoite(boite, vers.toArray(), place, lecteur.corpsArrive(aCote));
    }
    if (petit) {
      const { min, max } = piece.decor.boite;
      return cadrerSerre({ min: min.toArray(), max: max.toArray() }, vers.toArray(), ecran, MARGE_SERREE);
    }
    return { centre: cible.position.toArray(), hauteur: hauteurVisible(orthoHauteur, width, height) };
  }, [piece, lecteur, vue, barre, panneau, width, height]);

  useLayoutEffect(() => {
    const cadre = viser();
    trajet.current ??= new Trajet(cadre);
    const ouvert = panneau !== undefined;
    const demande = vue !== cadree.current.vue || ouvert !== cadree.current.ouvert;
    if (demande && !mouvementReduit()) trajet.current.aller(cadre);
    else trajet.current.poser(cadre);
    cadree.current = { vue, ouvert };
    appliquer(trajet.current.cadre);
    invalidate();
  }, [vue, panneau, viser, appliquer, invalidate]);

  useFrame((_, delta) => {
    if (!trajet.current) return;
    const { enTransition, arriver } = useNavigation.getState();
    if (mouvementReduit() || (!enTransition && lecteur.estFige)) trajet.current.poser(viser());
    else if (enTransition) trajet.current.avancer(delta);
    else trajet.current.suivre(viser(), delta);
    appliquer(trajet.current.cadre);
    if (!enTransition) return;
    if (trajet.current.fini) arriver();
    else invalidate();
  });

  return <OrthographicCamera ref={camera} makeDefault near={0.1} far={BROUILLARD.loin} />;
}

/** Lumières, ciel et rideaux : suivent l'heure du visiteur, ou son choix. */
function Lumieres({ contenu, pret }: { contenu: Contenu; pret: boolean }) {
  const { piece, atmosphere, eclairage } = contenu;
  const invalidate = useThree((s) => s.invalidate);
  const voulue = useHorloge(ambianceVoulue);

  useEffect(() => {
    const { verifier } = useHorloge.getState();
    verifier();
    // Chaque seconde plutôt qu'à la borne : juste même après une veille ou un changement d'heure du système.
    const minuterie = setInterval(verifier, 1000);
    return () => clearInterval(minuterie);
  }, []);

  useEffect(() => {
    teinterPage(voulue);
    invalidate();
  }, [voulue, invalidate]);

  useFrame((_, delta) => {
    // Sous « Chargement… », la bonne ambiance se pose sans transition.
    if (!atmosphere.avancer(voulue, delta, !pret || mouvementReduit())) return;
    eclairage.regler(atmosphere.survol);
    if (atmosphere.enTransition) invalidate();
  });

  return (
    <>
      <primitive attach="background" object={atmosphere.fond} />
      <primitive attach="fog" object={atmosphere.brouillard} />
      <primitive object={atmosphere.lumieres} />
      <primitive key={piece.lumieres.uuid} object={piece.lumieres} />
    </>
  );
}

/** La deuxième image retire « Chargement… » ; la troisième compte encore son temps de calcul. */
const IMAGES_DE_CHARGEMENT = 3;

function Animation({ contenu, onPret }: { contenu: Contenu; onPret: () => void }) {
  const images = useRef(0);
  const { piece, lecteur, personnage, imagerie, atmosphere } = contenu;
  useFrame(({ gl, scene, camera, setFrameloop, invalidate }, delta) => {
    // Les premières images comptent le temps du chargement : le personnage ne part qu'une fois la pièce affichée.
    const partir = images.current > IMAGES_DE_CHARGEMENT;
    const { visite, pause, signalerArrivee } = useNavigation.getState();
    lecteur.avancer(partir ? delta : 0, visite, mouvementReduit(), pause);
    signalerArrivee(lecteur.arrivee);
    // En pause, le temps de la télé s'arrête : le jeu en cours finit sa durée à la reprise.
    if (imagerie.avancer(pause ? 0 : delta, mouvementReduit())) invalidate();
    // Première image entièrement dessinée : on relève les compteurs, puis on retire « Chargement… ».
    images.current += 1;
    if (images.current < 2) invalidate();
    if (images.current === 2) {
      publierRoom(
        piece.nom,
        lecteur,
        imagerie,
        atmosphere,
        personnage.clips.map((c) => c.name),
        gl,
        scene,
        camera,
        (actif) => {
          setFrameloop(actif ? "always" : "demand");
          invalidate();
        },
      );
      onPret();
      // La pièce est affichée : les images peuvent partir sans le retarder.
      void imagerie.charger(invalidate);
    }
  });
  return null;
}

export default function Scene() {
  const [contenu, setContenu] = useState<Contenu | null>(null);
  /** Dernière pièce dont une image entière est dessinée. */
  const [dessine, setDessine] = useState<Contenu | null>(null);
  /** Pièce que l'on quitte, en fondu. */
  const [sortie, setSortie] = useState<Contenu | null>(null);
  const [echec, setEchec] = useState<string | null>(null);
  const voulue = useNavigation((s) => s.piece);
  const avis = useNavigation((s) => s.avis);
  const pret = dessine !== null;
  const rendu = useRef<RootState>(null);
  const cadre = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (contenu?.piece.nom === voulue) return;
    let abandonne = false;
    const venir = async () => {
      const suivant = await preparer(voulue, contenu);
      // Matériaux compilés à côté, pièce d'avant encore à l'écran : sinon l'image se fige à l'arrivée.
      if (rendu.current && !abandonne) {
        const { gl, camera, scene } = rendu.current;
        await gl.compileAsync(suivant.piece.scene, camera, scene);
      }
      if (contenu && !abandonne && !mouvementReduit()) {
        // Dans la page tout de suite : le fondu a commencé quand on en attend la fin.
        flushSync(() => setSortie(contenu));
        await finFondu(cadre.current);
      }
      // Un autre choix est arrivé entre-temps : celle-ci ne s'affichera pas.
      if (abandonne) return liberer(suivant.piece);
      const cibles = suivant.piece.zones.map((z) => z.cible);
      const vue = contenu ? ENSEMBLE : lireVue(window.location.search, cibles);
      useNavigation.getState().ouvrir(cibles, vue);
      setContenu(suivant);
    };
    venir().catch((erreur: unknown) => {
      if (abandonne) return;
      console.error(erreur);
      const message = `Le ${leNom(voulue)} n'a pas pu être chargé.`;
      if (contenu) useNavigation.getState().resterDans(contenu.piece.nom, message);
      else setEchec(`${message} Recharge la page pour réessayer.`);
    });
    return () => {
      abandonne = true;
      setSortie(null);
    };
  }, [voulue, contenu]);

  if (echec) return <Repli>{echec}</Repli>;

  const enRoute = contenu !== null && contenu.piece.nom !== voulue;
  const voile = pret && (contenu !== dessine || (enRoute && contenu === sortie));
  const message = enRoute ? `Chargement du ${leNom(voulue)}…` : avis;

  return (
    <>
      {contenu && (
        <div
          ref={cadre}
          // Fondu vers le ciel de la page, puis depuis lui : 0,25 s chacun.
          className={`absolute inset-0 transition-opacity duration-250 motion-reduce:transition-none ${voile ? "motion-safe:opacity-0" : ""}`}
          // Pendant le fondu, un clic ne vise plus rien.
          inert={voile}
          role="img"
          aria-label={`Le ${leNom(contenu.piece.nom)} de Kévin, avec son personnage`}
        >
          {/* « percentage » = PCFShadowMap, l'ombre douce de three r187 (PCFSoftShadowMap n'existe plus). */}
          <Canvas
            shadows="percentage"
            dpr={[1, 2]}
            onCreated={(etat) => {
              rendu.current = etat;
            }}
            gl={{
              antialias: true,
              toneMapping: AgXToneMapping,
              toneMappingExposure: 1,
              outputColorSpace: SRGBColorSpace,
            }}
          >
            <Passage contenu={contenu} />
            {/* Tout ce qui dépend de la pièce repart de zéro avec elle. */}
            <Fragment key={contenu.piece.scene.uuid}>
              {/* Avant la caméra : elle suit la place qu'il a dans cette image. */}
              <Animation
                contenu={contenu}
                onPret={() => {
                  setDessine(contenu);
                  // Déjà un autre choix : elle reste cachée jusqu'à lui.
                  if (useNavigation.getState().piece !== contenu.piece.nom) setSortie(contenu);
                }}
              />
              <Camera piece={contenu.piece} lecteur={contenu.lecteur} />
              <primitive object={contenu.piece.scene} />
              <Interaction visee={contenu.visee} eclairage={contenu.eclairage} />
            </Fragment>
            <Lumieres contenu={contenu} pret={pret} />
            <primitive object={contenu.personnage.support} />
            <ContextePerdu
              onPerdu={() => setEchec("L'affichage 3D s'est arrêté. Recharge la page pour le relancer.")}
            />
          </Canvas>
        </div>
      )}
      {contenu && (
        <>
          <Panneau />
          <Barre scene={contenu.piece.nom} />
          <Ambiance avant={<ChoixPiece />}>
            <PauseAnimations />
            <div className={PASTILLE}>
              {/* Page rechargée : c'est `amorce.ts` qui choisit la version, et la 3D quitte la mémoire. */}
              {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
              <a href="/?texte" className={BOUTON_HAUT}>
                Version texte
              </a>
            </div>
            {/* Toujours dans la page : un lecteur d'écran n'annonce que ce qui change dedans. */}
            <div role="status" className="basis-full">
              {message && (
                // Un chargement court n'affiche rien : le message n'apparaît qu'après un instant.
                <p
                  className={`${PASTILLE} px-4 py-2 text-sm transition-opacity delay-300 motion-reduce:transition-none starting:opacity-0`}
                >
                  {message}
                </p>
              )}
            </div>
          </Ambiance>
          <LienMentions />
          <Annonce />
        </>
      )}
      {!pret && <Message>Chargement…</Message>}
    </>
  );
}
