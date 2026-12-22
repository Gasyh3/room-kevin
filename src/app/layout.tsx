import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Kevin's Room",
  description:
    "La maison de Kévin en 3D : des pièces en coupe, vues en isométrique, pour découvrir ses hobbys, la guitare, le basket, les mangas et les jeux vidéo.",
};

export const viewport: Viewport = { themeColor: "#9fd3f0" };

export default function RacinePage({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <body className="bg-ciel text-encre">{children}</body>
    </html>
  );
}
