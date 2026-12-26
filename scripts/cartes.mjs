// Dessine les cartes typographiques des hobbys : une par titre de src/lib/hobbys.ts qui a une image, à la taille et à
// l'adresse qu'il annonce. Compositions abstraites faites pour ce site : aucun logo, personnage, jaquette ni pochette.
//   npm run cartes                     écrit dans public/
//   npm run cartes -- --vers <dossier> écrit ailleurs, avec une planche des cartes (planche.png)
import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { basename, dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";
import { HOBBYS } from "../src/lib/hobbys.ts";

/** Police libre du système (paquet `fonts-ubuntu`) : seule l'image dessinée est publiée, pas la police. */
const POLICE = "Ubuntu Sans";
const QUALITE = 0.92;

// Couleurs du salon : tapis, tissu, bois, murs, livres. Les jeux vidéo ont les leurs, plus vives, écrites dans leur
// composition : choix de Kévin, à partir des teintes dominantes des images que ces cartes remplacent.
const OLIVE = "#3F5039";
const SAUGE = "#5F7A55";
const MOUSSE = "#8FA37F";
const CREME = "#E6D7B9";
const IVOIRE = "#EEE9E0";
const BOIS = "#A8754A";
const NOYER = "#5E3F2B";
const BRUN = "#3A2619";
const OR = "#C9A24A";
const BORDEAUX = "#7A2E2E";

const rect = (x, y, l, h, c) => `<rect x="${x}" y="${y}" width="${l}" height="${h}" fill="${c}"/>`;
const poly = (points, c) => `<polygon points="${points}" fill="${c}"/>`;
/** Quart de disque de rayon r, dont l'angle droit est en (x, y) ; sx et sy : côté où il s'étend. */
const quart = (x, y, r, sx, sy, c) =>
  `<path d="M${x} ${y}h${sx * r}A${r} ${r} 0 0 ${sx * sy > 0 ? 1 : 0} ${x} ${y + sy * r}z" fill="${c}"/>`;

/**
 * Une composition par image. `lignes` : le titre coupé en lignes. `cadre` : place du texte [x, y, largeur, hauteur],
 * calé en bas à gauche. `auteur` : lignes du nom, si une seule est trop longue. Les formes sont décalées d'un côté :
 * une carte en miroir ou tête en bas se voit tout de suite, à l'œil et dans les tests.
 */
const CARTES = {
  "elden-ring": {
    fond: "#0B3F3A",
    encre: "#F0E3C4",
    lignes: ["Elden", "Ring"],
    cadre: [44, 40, 400, 325],
    formes:
      rect(500, 0, 220, 95, "#17897A") +
      rect(555, 95, 165, 95, "#DE8A3C") +
      rect(610, 190, 110, 95, "#F0D69C") +
      rect(665, 285, 55, 120, "#F2BE45"),
  },
  "league-of-legends": {
    fond: "#1B5480",
    encre: "#FFF4E6",
    lignes: ["League of", "Legends"],
    cadre: [44, 90, 480, 275],
    formes:
      poly("400,0 720,0 720,100", "#E88A4F") +
      poly("720,100 720,405 560,405", "#F2C558") +
      poly("720,100 720,250 640,250", "#A02B4E"),
  },
  "gta-vi": {
    fond: "#FF8FB3",
    encre: "#2B0F45",
    lignes: ["Grand Theft", "Auto VI"],
    cadre: [44, 100, 510, 265],
    formes:
      rect(0, 0, 420, 44, "#6A45D9") +
      rect(420, 0, 300, 90, "#3F7BEA") +
      rect(590, 90, 130, 205, "#FFB454") +
      rect(590, 295, 130, 110, "#7A2BB8"),
  },
  "nba-2k27": {
    fond: "#5438C4",
    encre: "#FFF3F6",
    lignes: ["NBA", "2K27"],
    cadre: [44, 40, 400, 325],
    formes: [0, 1, 2, 3, 4]
      .flatMap((l) =>
        [0, 1, 2]
          .filter((c) => c + 4 - l >= 2)
          .map((c) =>
            rect(477 + 81 * c, 81 * l, 81, 81, ["#FFD3DC", "#B06BEA", "#FF7FA6", "#FFAE73"][(2 * l + c) % 4]),
          ),
      )
      .join(""),
  },
  slime: {
    fond: CREME,
    encre: BRUN,
    lignes: ["Moi, quand", "je me", "réincarne", "en Slime"],
    auteur: ["Fuse et", "Taiki Kawakami"],
    cadre: [26, 170, 312, 344],
    formes:
      poly("120,0 360,0 360,150", BORDEAUX) +
      poly("120,0 240,75 180,150", OR) +
      poly("240,75 360,150 180,150", BOIS),
  },
  kingdom: {
    fond: SAUGE,
    encre: IVOIRE,
    lignes: ["Kingdom"],
    cadre: [26, 330, 308, 184],
    formes:
      rect(180, 0, 180, 160, OLIVE) +
      rect(0, 160, 180, 160, CREME) +
      poly("180,160 360,160 360,320", OR) +
      poly("0,0 180,0 180,160", BOIS),
  },
  "ao-ashi": {
    fond: NOYER,
    encre: IVOIRE,
    lignes: ["Ao", "Ashi"],
    cadre: [26, 170, 308, 344],
    formes:
      rect(60, 0, 300, 40, OR) +
      rect(130, 40, 230, 40, BOIS) +
      rect(200, 80, 160, 40, MOUSSE) +
      rect(270, 120, 90, 40, CREME),
  },
  "luv-sic-part-2": {
    fond: OR,
    encre: BRUN,
    lignes: ["Luv(sic)", "Part 2"],
    cadre: [22, 120, 316, 220],
    formes:
      quart(360, 0, 110, -1, 1, OLIVE) +
      quart(140, 110, 110, 1, -1, IVOIRE) +
      quart(140, 0, 80, -1, 1, BORDEAUX),
  },
  starboy: {
    fond: IVOIRE,
    encre: OLIVE,
    lignes: ["Starboy"],
    auteur: ["The Weeknd,", "avec Daft Punk"],
    cadre: [22, 170, 316, 172],
    formes:
      rect(0, 0, 120, 160, MOUSSE) +
      poly("120,0 360,0 360,160", SAUGE) +
      poly("120,0 360,160 120,160", CREME) +
      rect(300, 160, 60, 40, OR),
  },
  "live-love-asap": {
    fond: BORDEAUX,
    encre: IVOIRE,
    lignes: ["LIVE.", "LOVE.", "A$AP"],
    cadre: [18, 14, 200, 270],
    formes: rect(228, 0, 72, 120, OR) + rect(228, 120, 72, 60, OLIVE) + quart(300, 300, 72, -1, -1, CREME),
  },
};

const sansEspace = (texte) => texte.replaceAll(/\s/g, "");

/** Titres imagés de HOBBYS avec leur composition ; toute différence arrête le script avant la première écriture. */
function preparer() {
  const titres = Object.values(HOBBYS)
    .flat()
    .filter((t) => t.image);
  const cartes = titres.map(({ titre, detail, image }) => {
    const nom = basename(image.src, ".webp");
    const carte = CARTES[nom];
    if (!carte) throw new Error(`Aucune composition pour ${image.src}`);
    // Le détail est « auteur ou studio · année ou éditeur ».
    const auteur = detail.split(" · ")[0];
    const lignesAuteur = carte.auteur ?? [auteur];
    if (sansEspace(carte.lignes.join("")) !== sansEspace(titre)) throw new Error(`Titre changé : ${titre}`);
    if (sansEspace(lignesAuteur.join("")) !== sansEspace(auteur))
      throw new Error(`Auteur changé : ${auteur}`);
    return { ...carte, ...image, nom, auteur: lignesAuteur };
  });
  const inutiles = Object.keys(CARTES).filter((nom) => !cartes.some((c) => c.nom === nom));
  if (inutiles.length > 0) throw new Error(`Composition sans titre : ${inutiles.join(", ")}`);
  return cartes;
}

/** Dans la page : dessine une carte et la rend en base64 (WebP avec pertes, sans transparence). */
async function dessiner({ carte, police, qualite }) {
  const { largeur, hauteur, fond, encre, lignes, auteur, cadre, formes } = carte;
  const toile = document.createElement("canvas");
  toile.width = largeur;
  toile.height = hauteur;
  const p = toile.getContext("2d", { alpha: false });
  p.fillStyle = fond;
  p.fillRect(0, 0, largeur, hauteur);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${largeur}" height="${hauteur}" shape-rendering="geometricPrecision">${formes}</svg>`;
  const image = new Image();
  image.src = `data:image/svg+xml,${encodeURIComponent(svg)}`;
  await image.decode();
  p.drawImage(image, 0, 0);

  const [x, y, l, h] = cadre;
  const large = (textes, graisse) => {
    p.font = `${graisse} 100px "${police}"`;
    return Math.max(...textes.map((t) => p.measureText(t).width)) / 100;
  };
  const INTERLIGNE = 1.02;
  // Nom : le plus grand possible dans la largeur, sans concurrencer le titre.
  const petit = Math.min(
    l / large(auteur, 600),
    largeur === hauteur ? 0.085 * largeur : 0.0615 * Math.max(largeur, 1.1 * hauteur),
  );
  const reste = h - petit * 1.15 * auteur.length - petit * 0.5;
  const grand = Math.min(l / large(lignes, 800), reste / (lignes.length * INTERLIGNE));
  p.fillStyle = encre;
  p.textBaseline = "alphabetic";
  let bas = y + h - petit * 0.2;
  p.font = `600 ${petit}px "${police}"`;
  for (const t of auteur.toReversed()) {
    p.fillText(t, x, bas);
    bas -= petit * 1.15;
  }
  bas -= petit * 0.35;
  p.font = `800 ${grand}px "${police}"`;
  for (const t of lignes.toReversed()) {
    p.fillText(t, x - grand * 0.05, bas);
    bas -= grand * INTERLIGNE;
  }
  return { url: toile.toDataURL("image/webp", qualite), grand, petit };
}

/** Une police absente serait remplacée sans rien dire. */
function policePresente(police) {
  const p = document.createElement("canvas").getContext("2d");
  const mesurer = (f) => ((p.font = `800 100px ${f}`), p.measureText("Kingdom, réincarne").width);
  return ["monospace", "serif"].every((f) => mesurer(`"${police}", ${f}`) !== mesurer(f));
}

/** Chromium ajoute un profil de couleur sRGB, inutile ici : ne garde que l'image, dans un WebP simple. */
function webpSimple(octets) {
  for (let i = 12; i < octets.length;) {
    const taille = octets.readUInt32LE(i + 4);
    const fin = i + 8 + taille + (taille % 2);
    if (octets.toString("latin1", i, i + 4) === "VP8 ") {
      const entete = Buffer.from("RIFF\0\0\0\0WEBP", "latin1");
      entete.writeUInt32LE(4 + fin - i, 4);
      return Buffer.concat([entete, octets.subarray(i, fin)]);
    }
    i = fin;
  }
  throw new Error("Image WebP avec pertes attendue");
}

async function produire(vers) {
  const cartes = preparer();
  // Bibliothèques de Chromium sans droits d'administrateur, comme dans playwright.config.ts.
  const libs = join(homedir(), ".cache/ms-playwright/libs-systeme/usr/lib/x86_64-linux-gnu");
  const env = { ...process.env };
  if (existsSync(libs)) env.LD_LIBRARY_PATH = [libs, env.LD_LIBRARY_PATH].filter(Boolean).join(":");
  const navigateur = await chromium.launch({ env });
  try {
    const page = await navigateur.newPage({ viewport: { width: 1520, height: 1240 } });
    if (!(await page.evaluate(policePresente, POLICE))) throw new Error(`Police absente : ${POLICE}`);
    const images = [];
    for (const carte of cartes) {
      const { url, grand, petit } = await page.evaluate(dessiner, {
        carte,
        police: POLICE,
        qualite: QUALITE,
      });
      images.push({ carte, url, octets: webpSimple(Buffer.from(url.split(",")[1], "base64")) });
      console.log(
        `${carte.nom} : ${carte.largeur} × ${carte.hauteur}, titre ${grand.toFixed(0)} px, nom ${petit.toFixed(0)} px`,
      );
    }
    for (const { carte, octets } of images) {
      const fichier = join(vers.dossier, carte.src);
      mkdirSync(dirname(fichier), { recursive: true });
      writeFileSync(fichier, octets);
    }
    if (!vers.planche) return;
    const bloc = (filtre, l) =>
      `<p>${images
        .filter(({ carte }) => filtre(carte))
        .map(({ carte, url }) => `<img src="${url}" width="${l ?? carte.largeur / 2}">`)
        .join("")}</p>`;
    const jeu = (c) => c.largeur === 720;
    const manga = (c) => c.hauteur === 540;
    const disque = (c) => c.largeur === c.hauteur;
    await page.setContent(
      `<style>body{margin:24px;background:#fff;font:15px "${POLICE}"}p{display:flex;gap:16px;margin:6px 0 20px;align-items:end}</style>` +
        `Jeux vidéo${bloc(jeu, 352)}Manga et musique<p style="gap:16px">${bloc(manga, 220)}${bloc(disque, 220)}</p>` +
        `Petites tailles : télé (110 px), vignettes du téléphone (96 et 80 px), pochettes (48 px)` +
        `<p>${bloc(jeu, 110)}${bloc(manga, 96)}${bloc(disque, 80)}${bloc(disque, 48)}</p>`,
    );
    await page.screenshot({ path: join(vers.dossier, "planche.png"), fullPage: true });
  } finally {
    await navigateur.close();
  }
}

const rang = process.argv.indexOf("--vers");
const ailleurs = rang === -1 ? undefined : process.argv[rang + 1];
if (rang !== -1 && !ailleurs) throw new Error("--vers attend un dossier");
await produire(
  ailleurs
    ? { dossier: resolve(ailleurs), planche: true }
    : { dossier: resolve(fileURLToPath(new URL("../public", import.meta.url))), planche: false },
);
