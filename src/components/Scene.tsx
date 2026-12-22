"use client";

import { OrthographicCamera } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useRef, useState } from "react";
import { AgXToneMapping, SRGBColorSpace, Vector3 } from "three";
import { JOUR, OMBRES } from "@/lib/ambiance";
import { hauteurVisible } from "@/lib/cadrage";
import { Lecteur } from "@/lib/lecteur";
import { chargerModeles, type Personnage, type Salon } from "@/lib/modeles";
import { lireParametres } from "@/lib/parametres";
import { publierRoom } from "@/lib/room";
import { Message } from "./Message";

interface Contenu {
  salon: Salon;
  personnage: Personnage;
  lecteur: Lecteur;
}

function webglDisponible(): boolean {
  const gl = document.createElement("canvas").getContext("webgl2");
  gl?.getExtension("WEBGL_lose_context")?.loseContext();
  return gl !== null;
}

async function preparer(): Promise<Contenu> {
  const { salon, personnage } = await chargerModeles();
  const noms = personnage.clips.map((c) => c.name);
  const lecteur = new Lecteur(personnage, salon, lireParametres(window.location.search, noms));
  return { salon, personnage, lecteur };
}

function Camera({ salon }: { salon: Salon }) {
  const taille = useThree((s) => s.size);
  const { cible, vers, distance, orthoHauteur } = salon.camera;
  // Le cadre de la caméra mesure l'écran en pixels : le zoom est le nombre de pixels par mètre.
  const zoom = taille.height / hauteurVisible(orthoHauteur, taille.width, taille.height);
  return (
    <OrthographicCamera
      makeDefault
      position={vers.clone().multiplyScalar(distance).add(cible.position)}
      zoom={zoom}
      near={0.1}
      far={JOUR.brouillard.loin}
      onUpdate={(camera) => camera.lookAt(cible.position)}
    />
  );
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
  const { lecteur, personnage } = contenu;
  useFrame(({ gl, scene, camera, setFrameloop, invalidate }, delta) => {
    lecteur.avancer(delta);
    // Première image entièrement dessinée : on relève les compteurs, puis on retire « Chargement… ».
    images.current += 1;
    if (images.current === 2) {
      publierRoom(
        lecteur,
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
        if (!abandonne) setContenu(c);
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
            <Animation contenu={contenu} onPret={() => setPret(true)} />
          </Canvas>
        </div>
      )}
      {!pret && <Message>Chargement…</Message>}
    </>
  );
}
