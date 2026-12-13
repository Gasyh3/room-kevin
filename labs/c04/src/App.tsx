import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrthographicCamera, useGLTF } from "@react-three/drei";
import { EffectComposer } from "@react-three/postprocessing";
import { Object3D, OrthographicCamera as CameraOrtho, Vector3 } from "three";
import { AMBIANCES, type NomAmbiance } from "./ambiances";
import { ContourPost } from "./ContourPost";
import { convertirEnToon, degradeToon } from "./toon";

type Variante = "A" | "B";
type Contour = "coque" | "post" | "les_deux";

const URL_GLB: Record<Variante, string> = { A: "./c04_A.glb", B: "./c04_B.glb" };
const CIBLE = new Vector3(0, 1.15, 0);
const DISTANCE = 20;
const ELEVATION_ISO = Math.atan(1 / Math.SQRT2); // 35,264° : isométrique vraie
const AZIMUT_ISO = Math.PI / 4;
const AMPLITUDE = { azimut: (15 * Math.PI) / 180, elevation: (6 * Math.PI) / 180 };

declare global {
  interface Window {
    __c04?: { pret: boolean; images: number; ips: number };
  }
}

function lireParametres() {
  const p = new URLSearchParams(window.location.search);
  const v = p.get("variante") === "B" ? "B" : "A";
  const a = (["jour", "crepuscule", "nuit"] as const).find((x) => x === p.get("ambiance")) ?? "jour";
  const c = (["coque", "post", "les_deux"] as const).find((x) => x === p.get("contour")) ?? "coque";
  return { variante: v as Variante, ambiance: a as NomAmbiance, contour: c as Contour };
}

function Modele({ variante, contour }: { variante: Variante; contour: Contour }) {
  const gltfA = useGLTF(URL_GLB.A, false, true);
  const gltfB = useGLTF(URL_GLB.B, false, true);
  const degrade = useMemo(() => degradeToon(), []);
  const scenes = useMemo(() => {
    const res: Record<Variante, Object3D> = { A: gltfA.scene.clone(true), B: gltfB.scene.clone(true) };
    convertirEnToon(res.A, degrade);
    convertirEnToon(res.B, degrade);
    return res;
  }, [gltfA, gltfB, degrade]);
  useEffect(() => {
    for (const s of Object.values(scenes)) {
      s.traverse((o) => {
        if (o.userData.encre) o.visible = contour !== "post";
      });
    }
  }, [scenes, contour]);
  useEffect(() => {
    if (window.__c04) window.__c04.pret = true;
  }, [scenes]);
  return <primitive object={scenes[variante]} />;
}

function Camera() {
  const ref = useRef<CameraOrtho>(null);
  const taille = useThree((s) => s.size);
  const pointeur = useRef({ x: 0, y: 0 });
  const angles = useRef({ azimut: AZIMUT_ISO, elevation: ELEVATION_ISO });
  useEffect(() => {
    const bouger = (e: PointerEvent) => {
      pointeur.current = { x: (e.clientX / window.innerWidth) * 2 - 1, y: (e.clientY / window.innerHeight) * 2 - 1 };
    };
    window.addEventListener("pointermove", bouger);
    return () => window.removeEventListener("pointermove", bouger);
  }, []);
  useFrame(() => {
    const cam = ref.current;
    if (!cam) return;
    const a = angles.current;
    a.azimut += (AZIMUT_ISO + pointeur.current.x * AMPLITUDE.azimut - a.azimut) * 0.08;
    a.elevation += (ELEVATION_ISO - pointeur.current.y * AMPLITUDE.elevation - a.elevation) * 0.08;
    cam.position.set(
      CIBLE.x + DISTANCE * Math.cos(a.elevation) * Math.sin(a.azimut),
      CIBLE.y + DISTANCE * Math.sin(a.elevation),
      CIBLE.z + DISTANCE * Math.cos(a.elevation) * Math.cos(a.azimut),
    );
    cam.lookAt(CIBLE);
    // Cadrage : environ 5,4 m de scène sur la plus petite dimension utile
    const zoom = Math.min(taille.width / 5.6, taille.height / 5.2);
    if (Math.abs(cam.zoom - zoom) > 1e-3) {
      cam.zoom = zoom;
      cam.updateProjectionMatrix();
    }
  });
  return <OrthographicCamera ref={ref} makeDefault near={10} far={32} />;
}

function Lumieres({ ambiance }: { ambiance: NomAmbiance }) {
  const a = AMBIANCES[ambiance];
  return (
    <>
      <color attach="background" args={[a.fond]} />
      <fog attach="fog" args={[a.brouillard.couleur, a.brouillard.pres, a.brouillard.loin]} />
      <ambientLight color={a.ambiante.couleur} intensity={a.ambiante.intensite} />
      <directionalLight
        color={a.directionnelle.couleur}
        intensity={a.directionnelle.intensite}
        position={a.directionnelle.position}
      />
      {a.ponctuelles.map((p, i) => (
        <group key={i} position={p.position}>
          <pointLight color={p.couleur} intensity={p.intensite} distance={p.distance} decay={2} />
          <mesh>
            <sphereGeometry args={[0.035, 12, 8]} />
            <meshBasicMaterial color={p.couleur} toneMapped={false} />
          </mesh>
        </group>
      ))}
    </>
  );
}

function Compteur({ sortie }: { sortie: React.RefObject<HTMLSpanElement | null> }) {
  const etat = useRef({ images: 0, depuis: performance.now() });
  useFrame(() => {
    const e = etat.current;
    e.images++;
    const maintenant = performance.now();
    if (maintenant - e.depuis >= 500) {
      const ips = (e.images * 1000) / (maintenant - e.depuis);
      if (sortie.current) sortie.current.textContent = ips.toFixed(0);
      if (window.__c04) {
        window.__c04.ips = ips;
        window.__c04.images += e.images;
      }
      e.images = 0;
      e.depuis = maintenant;
    }
  });
  return null;
}

function Choix<T extends string>({
  titre,
  nom,
  valeur,
  options,
  changer,
}: {
  titre: string;
  nom: string;
  valeur: T;
  options: [T, string][];
  changer: (v: T) => void;
}) {
  return (
    <fieldset>
      <legend>{titre}</legend>
      {options.map(([v, libelle]) => (
        <label key={v}>
          <input type="radio" name={nom} checked={valeur === v} onChange={() => changer(v)} /> {libelle}
        </label>
      ))}
    </fieldset>
  );
}

export function App() {
  const depart = useMemo(lireParametres, []);
  const [variante, setVariante] = useState<Variante>(depart.variante);
  const [ambiance, setAmbiance] = useState<NomAmbiance>(depart.ambiance);
  const [contour, setContour] = useState<Contour>(depart.contour);
  const ips = useRef<HTMLSpanElement>(null);
  if (!window.__c04) window.__c04 = { pret: false, images: 0, ips: 0 };

  const post = contour !== "coque";
  return (
    <>
      <Canvas flat dpr={1} gl={{ antialias: true }}>
        <Camera />
        <Lumieres ambiance={ambiance} />
        <Suspense fallback={null}>
          <Modele variante={variante} contour={contour} />
        </Suspense>
        {post && (
          <EffectComposer enableNormalPass multisampling={4}>
            <ContourPost />
          </EffectComposer>
        )}
        <Compteur sortie={ips} />
      </Canvas>
      <div className="panneau">
        <Choix
          titre="Variante"
          nom="variante"
          valeur={variante}
          options={[
            ["A", "A texture BlendKit"],
            ["B", "B aplats"],
          ]}
          changer={setVariante}
        />
        <Choix
          titre="Ambiance"
          nom="ambiance"
          valeur={ambiance}
          options={[
            ["jour", "Jour"],
            ["crepuscule", "Crépuscule"],
            ["nuit", "Nuit"],
          ]}
          changer={setAmbiance}
        />
        <Choix
          titre="Contours"
          nom="contour"
          valeur={contour}
          options={[
            ["coque", "Coque"],
            ["post", "Post-traitement"],
            ["les_deux", "Les deux"],
          ]}
          changer={setContour}
        />
        <div>
          Images/s : <span className="ips" ref={ips}>…</span>
        </div>
      </div>
    </>
  );
}

useGLTF.preload(URL_GLB.A, false, true);
useGLTF.preload(URL_GLB.B, false, true);
