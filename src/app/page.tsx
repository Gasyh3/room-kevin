import { VersionTexte } from "@/components/VersionTexte";
import { Vitrine } from "@/components/Vitrine";

export default function Accueil() {
  return (
    <main className="salon:h-dvh salon:max-w-none salon:overflow-hidden salon:bg-transparent salon:p-0 relative mx-auto min-h-dvh max-w-2xl bg-white px-5 py-8">
      <h1 className="salon:sr-only text-3xl font-semibold">Kevin&apos;s Room</h1>
      <Vitrine />
      <noscript>
        <p className="mt-2">Le salon en 3D a besoin de JavaScript. Voici la version texte.</p>
      </noscript>
      <VersionTexte />
    </main>
  );
}
