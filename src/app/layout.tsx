import type { Metadata, Viewport } from "next";
import { scriptAmorce } from "./amorce";
import "./globals.css";

const title = "Kevin's Room";
const description =
  "Le salon et le bureau de Kévin en 3D, avec son personnage : découvre ses hobbys, les jeux vidéo, les mangas et la musique.";

// Image et icônes : fichiers `opengraph-image`, `icon` et `apple-icon` de ce dossier. Next.js donne leur adresse complète
// à partir du domaine que Vercel fournit pendant le build (VERCEL_PROJECT_PRODUCTION_URL).
export const metadata: Metadata = {
  title,
  description,
  openGraph: { title, description, type: "website", locale: "fr_FR", siteName: title },
  twitter: { card: "summary_large_image" },
};

export const viewport: Viewport = { themeColor: "#9fd3f0" };

export default function RacinePage({ children }: { children: React.ReactNode }) {
  return (
    // Le script ajoute les attributs `style` et `data-mode` avant React : l'écart est voulu.
    <html lang="fr" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: scriptAmorce() }} />
      </head>
      <body className="bg-ciel text-encre">{children}</body>
    </html>
  );
}
