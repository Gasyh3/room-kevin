import { Message } from "@/components/Message";
import { Vitrine } from "@/components/Vitrine";

export default function Accueil() {
  return (
    <main className="relative h-dvh w-full overflow-hidden">
      <h1 className="sr-only">Kevin&apos;s Room</h1>
      <Vitrine />
      <noscript>
        <Message>Cette page a besoin de JavaScript pour afficher le salon en 3D.</Message>
      </noscript>
    </main>
  );
}
