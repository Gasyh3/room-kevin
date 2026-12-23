import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrthographicCamera, useGLTF } from "@react-three/drei";
import {
  AgXToneMapping,
  DirectionalLight,
  Mesh,
  MeshStandardMaterial,
  OrthographicCamera as CameraOrtho,
  SRGBColorSpace,
  Vector3,
} from "three";
import { KTX2Loader } from "three/examples/jsm/loaders/KTX2Loader.js";
import { AMBIANCES, type NomAmbiance } from "./ambiances";

type Version = "webp" | "ktx2";
type Vue = "iso" | "proche";

const URL_GLB: Record<Version, string> = { webp: "./c09_webp.glb", ktx2: "./c09_ktx2.glb" };
// Vue isométrique : tout le morceau de maison. Vue proche : coin mur-toit (bout +X du mur, sous le débord).
const VUES: Record<Vue, { cible: Vector3; largeur: number; hauteur: number }> = {
  iso: { cible: new Vector3(0, 1.15, 0), largeur: 5.6, hauteur: 5.2 },
  proche: { cible: new Vector3(0.7, 2.0, 0.1), largeur: 2.4, hauteur: 1.5 },
};
const DISTANCE = 20;
const ELEVATION_ISO = Math.atan(1 / Math.SQRT2); // 35,264° : isométrique vraie
const AZIMUT_ISO = Math.PI / 4;
const AMPLITUDE = { azimut: (15 * Math.PI) / 180, elevation: (6 * Math.PI) / 180 };

declare global {
  interface Window {
    __c09?: { pret: boolean; images: number; ips: number; ktx2: boolean | null; materiaux: string[] };
  }
}

function lireParametres() {
  const p = new URLSearchParams(window.location.search);
  const version = (p.get("version") === "ktx2" ? "ktx2" : "webp") as Version;
  const ambiance = ((["jour", "crepuscule", "nuit"] as const).find((x) => x === p.get("ambiance")) ??
    "jour") as NomAmbiance;
  const ao = p.get("ao") !== "non";
  const vue = (p.get("vue") === "proche" ? "proche" : "iso") as Vue;
  return { version, ambiance, ao, vue };
}

// Le serveur de Vite renvoie index.html (200) pour un fichier absent : on regarde le type de contenu.
async function ktx2Disponible(): Promise<boolean> {
  try {
    const r = await fetch(URL_GLB.ktx2, { method: "HEAD" });
    const type = r.headers.get("content-type") ?? "";
    return r.ok && !type.includes("text/html");
  } catch {
    return false;
  }
}

function Modele({ version, ao }: { version: Version; ao: boolean }) {
  const gl = useThree((s) => s.gl);
  // Transcodeur Basis copié dans public/basis/ (npm run transcodeur) : aucun CDN.
  const ktx2 = useMemo(() => new KTX2Loader().setTranscoderPath("./basis/").detectSupport(gl), [gl]);
  useEffect(() => () => ktx2.dispose(), [ktx2]);
  // Décodeur meshopt (3e argument) ; KTX2 branché sur le GLTFLoader (4e argument).
  // drei passe le GLTFLoader de three-stdlib : son type attend le KTX2Loader de three-stdlib, mais il appelle
  // seulement detectSupport/load du chargeur fourni ; celui de three (r187, à jour) convient.
  const gltf = useGLTF(URL_GLB[version], false, true, (loader) => {
    loader.setKTX2Loader(ktx2 as unknown as Parameters<typeof loader.setKTX2Loader>[0]);
  });
  const scene = useMemo(() => {
    const s = gltf.scene.clone(true);
    s.traverse((o) => {
      if ((o as Mesh).isMesh) {
        o.castShadow = true;
        o.receiveShadow = true;
      }
    });
    return s;
  }, [gltf]);
  useEffect(() => {
    const types = new Set<string>();
    scene.traverse((o) => {
      const m = (o as Mesh).material as MeshStandardMaterial | undefined;
      if (!m) return;
      types.add(`${m.name}:${m.type}`);
      // Matériaux tels qu'exportés : on ne fait que couper / rétablir l'AO cuite (aoMap, canal UV 1).
      m.aoMapIntensity = ao ? 1 : 0;
    });
    if (window.__c09) {
      window.__c09.materiaux = [...types].sort();
      window.__c09.pret = true;
    }
  }, [scene, ao]);
  return <primitive object={scene} />;
}

function Camera({ vue }: { vue: Vue }) {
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
    const { cible, largeur, hauteur } = VUES[vue];
    const a = angles.current;
    a.azimut += (AZIMUT_ISO + pointeur.current.x * AMPLITUDE.azimut - a.azimut) * 0.08;
    a.elevation += (ELEVATION_ISO - pointeur.current.y * AMPLITUDE.elevation - a.elevation) * 0.08;
    cam.position.set(
      cible.x + DISTANCE * Math.cos(a.elevation) * Math.sin(a.azimut),
      cible.y + DISTANCE * Math.sin(a.elevation),
      cible.z + DISTANCE * Math.cos(a.elevation) * Math.cos(a.azimut),
    );
    cam.lookAt(cible);
    const zoom = Math.min(taille.width / largeur, taille.height / hauteur);
    if (Math.abs(cam.zoom - zoom) > 1e-3) {
      cam.zoom = zoom;
      cam.updateProjectionMatrix();
    }
  });
  return <OrthographicCamera ref={ref} makeDefault near={10} far={32} />;
}

function Lumieres({ ambiance }: { ambiance: NomAmbiance }) {
  const a = AMBIANCES[ambiance];
  const gl = useThree((s) => s.gl);
  const soleil = useRef<DirectionalLight>(null);
  useEffect(() => {
    gl.toneMappingExposure = a.exposition;
  }, [gl, a.exposition]);
  useEffect(() => {
    // Ombres temps réel de la directionnelle : cadre de la caméra d'ombre serré sur la scène (≈ 3,2 m).
    const s = soleil.current;
    if (!s) return;
    const c = s.shadow.camera;
    c.left = -2.6;
    c.right = 2.6;
    c.top = 2.6;
    c.bottom = -2.6;
    c.near = 1;
    c.far = 30;
    c.updateProjectionMatrix();
  }, [ambiance]);
  return (
    <>
      <color attach="background" args={[a.fond]} />
      <fog attach="fog" args={[a.brouillard.couleur, a.brouillard.pres, a.brouillard.loin]} />
      <hemisphereLight args={[a.hemispherique.ciel, a.hemispherique.sol, a.hemispherique.intensite]} />
      <directionalLight
        ref={soleil}
        color={a.directionnelle.couleur}
        intensity={a.directionnelle.intensite}
        position={a.directionnelle.position}
        castShadow
        shadow-mapSize={[2048, 2048]}
        shadow-bias={-0.0003}
        shadow-normalBias={0.015}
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
      if (window.__c09) {
        window.__c09.ips = ips;
        window.__c09.images += e.images;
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
  options: [T, string, boolean?][];
  changer: (v: T) => void;
}) {
  return (
    <fieldset>
      <legend>{titre}</legend>
      {options.map(([v, libelle, inactif]) => (
        <label key={v} className={inactif ? "inactif" : undefined}>
          <input type="radio" name={nom} checked={valeur === v} disabled={inactif} onChange={() => changer(v)} />{" "}
          {libelle}
        </label>
      ))}
    </fieldset>
  );
}

export function App() {
  const depart = useMemo(lireParametres, []);
  const [version, setVersion] = useState<Version>(depart.version);
  const [ambiance, setAmbiance] = useState<NomAmbiance>(depart.ambiance);
  const [ao, setAo] = useState(depart.ao);
  const [vue, setVue] = useState<Vue>(depart.vue);
  const [ktx2, setKtx2] = useState<boolean | null>(null);
  const ips = useRef<HTMLSpanElement>(null);
  if (!window.__c09) window.__c09 = { pret: false, images: 0, ips: 0, ktx2: null, materiaux: [] };

  useEffect(() => {
    ktx2Disponible().then((dispo) => {
      setKtx2(dispo);
      if (window.__c09) window.__c09.ktx2 = dispo;
      if (!dispo) setVersion("webp");
    });
  }, []);

  return (
    <>
      {/* Sortie sRGB ; tone mapping AgX (voir docs/rapports/C09.md) ; ombres PCF douces. */}
      <Canvas
        shadows="soft"
        dpr={1}
        gl={{ antialias: true, toneMapping: AgXToneMapping, outputColorSpace: SRGBColorSpace }}
      >
        <Camera vue={vue} />
        <Lumieres ambiance={ambiance} />
        <Suspense fallback={null}>
          {ktx2 !== null && <Modele version={version} ao={ao} />}
        </Suspense>
        <Compteur sortie={ips} />
      </Canvas>
      <div className="panneau">
        <Choix
          titre="Textures"
          nom="version"
          valeur={version}
          options={[
            ["webp", "WebP"],
            ["ktx2", ktx2 === false ? "KTX2 (absent)" : "KTX2", ktx2 !== true],
          ]}
          changer={setVersion}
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
          titre="AO cuite"
          nom="ao"
          valeur={ao ? "oui" : "non"}
          options={[
            ["oui", "Oui"],
            ["non", "Non"],
          ]}
          changer={(v) => setAo(v === "oui")}
        />
        <Choix
          titre="Vue"
          nom="vue"
          valeur={vue}
          options={[
            ["iso", "Isométrique"],
            ["proche", "Coin mur-toit"],
          ]}
          changer={setVue}
        />
        <div>
          Images/s : <span className="ips" ref={ips}>…</span>
        </div>
      </div>
    </>
  );
}
