"use client";

import { OrthographicCamera } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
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
import { chargerModeles, type Personnage, type Salon } from "@/lib/modeles";
import { mouvementReduit } from "@/lib/mouvement";
import { useNavigation } from "@/lib/navigation";
import { estEssai, lireParametres, lireVue } from "@/lib/parametres";
import { publierRoom } from "@/lib/room";
import { SCENE_DEPART } from "@/lib/scenes";
import { Trajet } from "@/lib/trajet";
import { Visee } from "@/lib/visee";
import { ZONE_MANGA } from "@/lib/visite";
import type { Cible } from "@/lib/vues";
import { Ambiance, BOUTON_HAUT, PASTILLE } from "./Ambiance";
import { Annonce } from "./Annonce";
import { Barre } from "./Barre";
import { ContextePerdu } from "./ContextePerdu";
import { Interaction } from "./Interaction";
import { LienMentions } from "./LienMentions";
import { Message } from "./Message";
import { Panneau } from "./Panneau";
import { PauseAnimations } from "./PauseAnimations";
import { Repli } from "./Repli";

interface Contenu {
  salon: Salon;
  personnage: Personnage;
  lecteur: Lecteur;
  visee: Visee;
  eclairage: Eclairage;
  imagerie: Imagerie;
  atmosphere: Atmosphere;
}

async function preparer(): Promise<Contenu> {
  const { salon, personnage } = await chargerModeles(SCENE_DEPART);
  const noms = personnage.clips.map((c) => c.name);
  const marches = noms.filter((n) => personnage.extras.animations[n]?.vitesse_m_s !== undefined);
  const { search } = window.location;
  const lecteur = new Lecteur(
    personnage,
    salon,
    lireParametres(search, noms, marches),
    estEssai(search, noms),
  );
  const atmosphere = new Atmosphere(salon.decor, ambianceVoulue(useHorloge.getState()), tailleOmbres());
  return {
    salon,
    personnage,
    lecteur,
    visee: new Visee(salon.scene, salon.zones, personnage.support),
    eclairage: new Eclairage(salon.zones, atmosphere.survol),
    imagerie: new Imagerie(salon),
    atmosphere,
  };
}

/** Zones où il s'arrête à côté : sur un petit écran, ou panneau ouvert, une image serrée sur la zone le couperait. */
const ZONES_A_COTE: readonly Cible[] = ["musique"];

/**
 * Caméra orthographique, d'azimut et d'élévation fixes : seuls changent le point visé et la hauteur visible. Dans la
 * vue Manga, elle suit le personnage dès qu'il quitte la bibliothèque avec son tome.
 */
function Camera({ salon, lecteur }: { salon: Salon; lecteur: Lecteur }) {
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
      const { cible, vers, distance } = salon.camera;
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
    [salon, height],
  );

  /** Ce que la caméra doit montrer maintenant. */
  const viser = useCallback((): Cadre => {
    const { cible, vers, orthoHauteur } = salon.camera;
    const ecran = { largeur: width, hauteur: height, barre, panneau };
    const petit = estPetit(width, height);
    const suivi = lecteur.suivi(vue);
    const boite = suivi ?? salon.zones.find((z) => z.cible === vue)?.boite;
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
      const { min, max } = salon.decor.boite;
      return cadrerSerre({ min: min.toArray(), max: max.toArray() }, vers.toArray(), ecran, MARGE_SERREE);
    }
    return { centre: cible.position.toArray(), hauteur: hauteurVisible(orthoHauteur, width, height) };
  }, [salon, lecteur, vue, barre, panneau, width, height]);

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
  const { salon, atmosphere, eclairage } = contenu;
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
      <primitive object={salon.lumieres} />
    </>
  );
}

/** La deuxième image retire « Chargement… » ; la troisième compte encore son temps de calcul. */
const IMAGES_DE_CHARGEMENT = 3;

function Animation({ contenu, onPret }: { contenu: Contenu; onPret: () => void }) {
  const images = useRef(0);
  const { lecteur, personnage, imagerie, atmosphere } = contenu;
  useFrame(({ gl, scene, camera, setFrameloop, invalidate }, delta) => {
    // Les premières images comptent le temps du chargement : le personnage ne part qu'une fois le salon affiché.
    const partir = images.current > IMAGES_DE_CHARGEMENT;
    const { visite, pause, signalerArrivee } = useNavigation.getState();
    lecteur.avancer(partir ? delta : 0, visite, mouvementReduit(), pause);
    signalerArrivee(lecteur.arrivee);
    // En pause, le temps de la télé s'arrête : le jeu en cours finit sa durée à la reprise.
    if (imagerie.avancer(pause ? 0 : delta, mouvementReduit())) invalidate();
    // Première image entièrement dessinée : on relève les compteurs, puis on retire « Chargement… ».
    images.current += 1;
    if (images.current === 2) {
      publierRoom(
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
      // Le salon est affiché : les images peuvent partir sans le retarder.
      void imagerie.charger(invalidate);
    }
  });
  return null;
}

export default function Scene() {
  const [contenu, setContenu] = useState<Contenu | null>(null);
  const [echec, setEchec] = useState<string | null>(null);
  const [pret, setPret] = useState(false);

  useEffect(() => {
    let abandonne = false;
    let lecteur: Lecteur | undefined;
    preparer().then(
      (c) => {
        lecteur = c.lecteur;
        if (abandonne) return;
        const cibles = c.salon.zones.map((z) => z.cible);
        useNavigation.getState().ouvrir(cibles, lireVue(window.location.search, cibles));
        setContenu(c);
      },
      (erreur: unknown) => {
        if (abandonne) return;
        console.error(erreur);
        setEchec("Le salon n'a pas pu être chargé. Recharge la page pour réessayer.");
      },
    );
    return () => {
      abandonne = true;
      lecteur?.arreter();
    };
  }, []);

  if (echec) return <Repli>{echec}</Repli>;

  return (
    <>
      {contenu && (
        <div className="absolute inset-0" role="img" aria-label="Le salon de Kévin, avec son personnage">
          {/* « percentage » = PCFShadowMap, l'ombre douce de three r187 (PCFSoftShadowMap n'existe plus). */}
          <Canvas
            shadows="percentage"
            dpr={[1, 2]}
            gl={{
              antialias: true,
              toneMapping: AgXToneMapping,
              toneMappingExposure: 1,
              outputColorSpace: SRGBColorSpace,
            }}
          >
            {/* Avant la caméra : elle suit la place qu'il a dans cette image. */}
            <Animation contenu={contenu} onPret={() => setPret(true)} />
            <Camera salon={contenu.salon} lecteur={contenu.lecteur} />
            <Lumieres contenu={contenu} pret={pret} />
            <primitive object={contenu.salon.scene} />
            <primitive object={contenu.personnage.support} />
            <ContextePerdu
              onPerdu={() => setEchec("L'affichage 3D s'est arrêté. Recharge la page pour le relancer.")}
            />
            <Interaction visee={contenu.visee} eclairage={contenu.eclairage} />
          </Canvas>
        </div>
      )}
      {contenu && (
        <>
          <Panneau />
          <Barre scene={SCENE_DEPART} />
          <Ambiance>
            <PauseAnimations />
            <div className={PASTILLE}>
              {/* Page rechargée : c'est `amorce.ts` qui choisit la version, et la 3D quitte la mémoire. */}
              {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
              <a href="/?texte" className={BOUTON_HAUT}>
                Version texte
              </a>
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
