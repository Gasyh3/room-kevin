"use client";

import { OrthographicCamera } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { AgXToneMapping, type OrthographicCamera as CameraOrtho, SRGBColorSpace, Vector3 } from "three";
import { JOUR, OMBRES } from "@/lib/ambiance";
import { type Cadre, cadrerBoite, hauteurVisible } from "@/lib/cadrage";
import { Eclairage } from "@/lib/eclairage";
import { Imagerie } from "@/lib/imagerie";
import { Lecteur } from "@/lib/lecteur";
import { chargerModeles, type Personnage, type Salon } from "@/lib/modeles";
import { mouvementReduit } from "@/lib/mouvement";
import { useNavigation } from "@/lib/navigation";
import { lireParametres, lireVue } from "@/lib/parametres";
import { publierRoom } from "@/lib/room";
import { SCENE_DEPART } from "@/lib/scenes";
import { Trajet } from "@/lib/trajet";
import { Visee } from "@/lib/visee";
import { Barre } from "./Barre";
import { Interaction } from "./Interaction";
import { Message } from "./Message";
import { Panneau } from "./Panneau";

interface Contenu {
  salon: Salon;
  personnage: Personnage;
  lecteur: Lecteur;
  visee: Visee;
  eclairage: Eclairage;
  imagerie: Imagerie;
}

function webglDisponible(): boolean {
  const gl = document.createElement("canvas").getContext("webgl2");
  gl?.getExtension("WEBGL_lose_context")?.loseContext();
  return gl !== null;
}

async function preparer(): Promise<Contenu> {
  const { salon, personnage } = await chargerModeles(SCENE_DEPART);
  const noms = personnage.clips.map((c) => c.name);
  const marches = noms.filter((n) => personnage.extras.animations[n]?.vitesse_m_s !== undefined);
  const lecteur = new Lecteur(personnage, salon, lireParametres(window.location.search, noms, marches));
  return {
    salon,
    personnage,
    lecteur,
    visee: new Visee(salon.scene, salon.zones, personnage.support),
    eclairage: new Eclairage(salon.zones),
    imagerie: new Imagerie(salon),
  };
}

/** Caméra orthographique, d'azimut et d'élévation fixes : seuls changent le point visé et la hauteur visible. */
function Camera({ salon }: { salon: Salon }) {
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

  useLayoutEffect(() => {
    const { cible, vers, orthoHauteur } = salon.camera;
    const zone = salon.zones.find((z) => z.cible === vue);
    const cadre = zone
      ? cadrerBoite(zone.boite, vers.toArray(), { largeur: width, hauteur: height, barre, panneau })
      : { centre: cible.position.toArray(), hauteur: hauteurVisible(orthoHauteur, width, height) };
    trajet.current ??= new Trajet(cadre);
    const ouvert = panneau !== undefined;
    const demande = vue !== cadree.current.vue || ouvert !== cadree.current.ouvert;
    if (demande && !mouvementReduit()) trajet.current.aller(cadre);
    else trajet.current.poser(cadre);
    cadree.current = { vue, ouvert };
    appliquer(trajet.current.cadre);
    invalidate();
  }, [salon, vue, barre, panneau, width, height, appliquer, invalidate]);

  useFrame((_, delta) => {
    if (!trajet.current || !useNavigation.getState().enTransition) return;
    trajet.current.avancer(delta);
    appliquer(trajet.current.cadre);
    if (trajet.current.fini) useNavigation.getState().arriver();
    else invalidate();
  });

  return <OrthographicCamera ref={camera} makeDefault near={0.1} far={JOUR.brouillard.loin} />;
}

function Lumieres({ salon }: { salon: Salon }) {
  const { soleil, ciel, fond, brouillard } = JOUR;
  const { cible } = salon.camera;
  const { demiCadre: d, distance } = OMBRES;
  const position = new Vector3(...soleil.direction).setLength(distance).add(cible.position);
  return (
    <>
      <color attach="background" args={[fond]} />
      <fog attach="fog" args={[fond, brouillard.pres, brouillard.loin]} />
      <hemisphereLight args={[ciel.haut, ciel.bas, ciel.intensite]} />
      <directionalLight
        color={soleil.couleur}
        intensity={soleil.intensite}
        position={position}
        target={cible}
        castShadow
        shadow-mapSize={[OMBRES.taille, OMBRES.taille]}
        shadow-bias={OMBRES.biais}
        shadow-normalBias={OMBRES.biaisNormale}
      >
        <orthographicCamera attach="shadow-camera" args={[-d, d, d, -d, 1, 2 * distance]} />
      </directionalLight>
      <primitive object={salon.lumieres} />
    </>
  );
}

function Animation({ contenu, onPret }: { contenu: Contenu; onPret: () => void }) {
  const images = useRef(0);
  const { lecteur, personnage, imagerie } = contenu;
  useFrame(({ gl, scene, camera, setFrameloop, invalidate }, delta) => {
    lecteur.avancer(delta);
    if (imagerie.avancer(delta, mouvementReduit())) invalidate();
    // Première image entièrement dessinée : on relève les compteurs, puis on retire « Chargement… ».
    images.current += 1;
    if (images.current === 2) {
      publierRoom(
        lecteur,
        imagerie,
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
  const [webgl] = useState(webglDisponible);
  const [contenu, setContenu] = useState<Contenu | null>(null);
  const [echec, setEchec] = useState(false);
  const [pret, setPret] = useState(false);

  useEffect(() => {
    if (!webgl) return;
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
        setEchec(true);
      },
    );
    return () => {
      abandonne = true;
      lecteur?.arreter();
    };
  }, [webgl]);

  if (!webgl)
    return (
      <Message erreur>
        Ton navigateur ne peut pas afficher la 3D (WebGL 2 est absent ou désactivé). Essaie avec un navigateur
        à jour.
      </Message>
    );
  if (echec)
    return <Message erreur>Le salon n&apos;a pas pu être chargé. Recharge la page pour réessayer.</Message>;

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
            <Camera salon={contenu.salon} />
            <Lumieres salon={contenu.salon} />
            <primitive object={contenu.salon.scene} />
            <primitive object={contenu.personnage.support} />
            <Interaction visee={contenu.visee} eclairage={contenu.eclairage} />
            <Animation contenu={contenu} onPret={() => setPret(true)} />
          </Canvas>
        </div>
      )}
      {contenu && (
        <>
          <Panneau />
          <Barre scene={SCENE_DEPART} />
        </>
      )}
      {!pret && <Message>Chargement…</Message>}
    </>
  );
}
