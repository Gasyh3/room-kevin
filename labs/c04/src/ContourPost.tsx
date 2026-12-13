import { useContext, useEffect, useMemo } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import { EffectComposerContext } from "@react-three/postprocessing";
import { Effect, EffectAttribute } from "postprocessing";
import { Color, OrthographicCamera, Texture, Uniform } from "three";
import { CONTOUR_POST } from "./ambiances";

// Détection des bords : laplacien de la profondeur (en mètres : caméra orthographique, profondeur linéaire)
// et filtre de Sobel sur les normales (NormalPass) : trait aux silhouettes ET aux arêtes vives (faîtage,
// ressauts des planches). Le laplacien est nul sur un plan, même vu de biais : un premier essai avec un Sobel
// sur la profondeur noircissait tout le pan arrière du toit (vu en rasant).
const fragment = /* glsl */ `
uniform sampler2D tNormales;
uniform vec3 couleur;
uniform float epaisseur;
uniform float seuilProfondeur;
uniform float seuilNormale;
uniform float plage;

float prof(vec2 uv) { return readDepth(uv) * plage; }
vec3 nrm(vec2 uv) { return texture2D(tNormales, uv).xyz * 2.0 - 1.0; }

void mainImage(const in vec4 inputColor, const in vec2 uv, const in float depth, out vec4 outputColor) {
  vec2 t = texelSize * epaisseur;
  float d0 = prof(uv + vec2(-t.x, -t.y)), d1 = prof(uv + vec2(0.0, -t.y)), d2 = prof(uv + vec2(t.x, -t.y));
  float d3 = prof(uv + vec2(-t.x, 0.0)),                                    d5 = prof(uv + vec2(t.x, 0.0));
  float d6 = prof(uv + vec2(-t.x, t.y)),  d7 = prof(uv + vec2(0.0, t.y)),  d8 = prof(uv + vec2(t.x, t.y));
  vec3 n0 = nrm(uv + vec2(-t.x, -t.y)), n1 = nrm(uv + vec2(0.0, -t.y)), n2 = nrm(uv + vec2(t.x, -t.y));
  vec3 n3 = nrm(uv + vec2(-t.x, 0.0)),                                  n5 = nrm(uv + vec2(t.x, 0.0));
  vec3 n6 = nrm(uv + vec2(-t.x, t.y)),  n7 = nrm(uv + vec2(0.0, t.y)),  n8 = nrm(uv + vec2(t.x, t.y));
  float d4 = prof(uv);
  float lap = abs(d0 + d1 + d2 + d3 + d5 + d6 + d7 + d8 - 8.0 * d4);
  vec3 hx = -n0 - 2.0 * n3 - n6 + n2 + 2.0 * n5 + n8;
  vec3 hy = -n0 - 2.0 * n1 - n2 + n6 + 2.0 * n7 + n8;
  float gn = sqrt(dot(hx, hx) + dot(hy, hy));
  float bord = max(smoothstep(seuilProfondeur, seuilProfondeur * 1.4, lap),
                   smoothstep(seuilNormale, seuilNormale * 1.4, gn));
  outputColor = vec4(mix(inputColor.rgb, couleur, bord), inputColor.a);
}
`;

class EffetContour extends Effect {
  constructor() {
    super("EffetContour", fragment, {
      attributes: EffectAttribute.DEPTH,
      uniforms: new Map<string, Uniform>([
        ["tNormales", new Uniform(null as Texture | null)],
        ["couleur", new Uniform(new Color(CONTOUR_POST.couleur))],
        ["epaisseur", new Uniform(CONTOUR_POST.epaisseurPx)],
        ["seuilProfondeur", new Uniform(CONTOUR_POST.seuilProfondeur)],
        ["seuilNormale", new Uniform(CONTOUR_POST.seuilNormale)],
        ["plage", new Uniform(100)],
      ]),
    });
  }
}

export function ContourPost() {
  const { normalPass } = useContext(EffectComposerContext);
  const camera = useThree((s) => s.camera) as OrthographicCamera;
  const effet = useMemo(() => new EffetContour(), []);
  useEffect(() => {
    if (normalPass) effet.uniforms.get("tNormales")!.value = normalPass.texture;
  }, [normalPass, effet]);
  useFrame(() => {
    effet.uniforms.get("plage")!.value = camera.far - camera.near;
  });
  return <primitive object={effet} dispose={null} />;
}
