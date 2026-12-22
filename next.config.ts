import type { NextConfig } from "next";

const dev = process.env.NODE_ENV === "development";

// Raison de chaque exception : docs/rapports/P01.md, « CSP ».
const csp = [
  "default-src 'self'",
  // 'unsafe-inline' : scripts d'amorçage de Next.js, la page reste statique (pas de nonce possible).
  // 'wasm-unsafe-eval' : décodeur meshopt. 'unsafe-eval' : outils de développement de React seulement.
  `script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'${dev ? " 'unsafe-eval'" : ""}`,
  // En développement, Next.js injecte les styles dans la page.
  `style-src 'self'${dev ? " 'unsafe-inline'" : ""}`,
  // blob: : GLTFLoader sort les textures du GLB en blob:, puis les lit par fetch (connect-src),
  // ou par une balise image sur les navigateurs anciens (img-src).
  "img-src 'self' blob:",
  "connect-src 'self' blob:",
  "font-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'self'",
].join("; ");

const nextConfig: NextConfig = {
  // Sinon `next dev` écrit un AGENTS.md dans le dépôt ; les consignes sont dans CLAUDE.md.
  agentRules: false,
  experimental: { agentUpgrade: false },
  async headers() {
    return [
      { source: "/:chemin*", headers: [{ key: "Content-Security-Policy", value: csp }] },
      {
        // Le nom de chaque modèle contient son empreinte : il ne change jamais de contenu.
        source: "/modeles/:fichier*",
        headers: [{ key: "Cache-Control", value: "public, max-age=31536000, immutable" }],
      },
    ];
  },
};

export default nextConfig;
