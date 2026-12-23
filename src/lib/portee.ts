import { ShaderChunk } from "three";

const MORCEAU = "lights_physical_pars_fragment";
const COULEUR = "vec3 lightColor = rectAreaLight.color;";
const origine = ShaderChunk[MORCEAU];

/**
 * Donne une portée aux lumières rectangulaires, que three n'a pas : leur force s'annule à `portee` mètres de la bande,
 * par la même courbe que la `distance` d'une lumière ponctuelle. À appeler avant le premier rendu : la valeur entre
 * dans le programme des matériaux.
 */
export function limiterPortee(portee: number) {
  if (!origine.includes(COULEUR)) throw new Error("three a changé : la portée des LED ne s'applique plus");
  ShaderChunk[MORCEAU] = origine.replace(
    COULEUR,
    `vec3 versPoint = geometryPosition - rectAreaLight.position;
		vec3 demiBande = rectAreaLight.halfWidth;
		versPoint -= demiBande * clamp( dot( versPoint, demiBande ) / dot( demiBande, demiBande ), - 1.0, 1.0 );
		vec3 lightColor = rectAreaLight.color * pow2( saturate( 1.0 - pow4( length( versPoint ) / ${portee.toFixed(3)} ) ) );`,
  );
}
