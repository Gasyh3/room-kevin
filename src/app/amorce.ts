import { AMBIANCES, NOMS_AMBIANCES } from "@/lib/ambiance";

/**
 * Colore la page selon l'heure avant le premier affichage, sans attendre l'application : sinon « Chargement… » serait
 * toujours sur un ciel de jour. Choisit aussi entre le salon et la version texte (`?texte`), pour qu'aucun des deux
 * n'apparaisse un instant à la place de l'autre. Texte d'un script en ligne, que la CSP permet déjà pour ceux de Next.js.
 */
export function scriptAmorce(): string {
  const reglages = NOMS_AMBIANCES.map((n) => [AMBIANCES[n].debut, AMBIANCES[n].fond, AMBIANCES[n].texte]);
  return `(function(a){var h=new Date().toTimeString().slice(0,5),r=a[a.length-1];a.forEach(function(x){if(x[0]<=h)r=x});var d=document.documentElement,s=d.style;d.dataset.mode=new URLSearchParams(location.search).has("texte")?"texte":"salon";s.setProperty("--color-ciel",r[1]);s.setProperty("--color-sur-ciel",r[2])})(${JSON.stringify(reglages)})`;
}
