"use client";

import { MENTIONS } from "@/lib/mentions";
import { useNavigation } from "@/lib/navigation";
import { ENSEMBLE } from "@/lib/vues";

/**
 * Lien discret vers la page des droits, dans le coin de ciel en bas à gauche de la vue d'ensemble : il ne cache rien du
 * salon. Sur un écran étroit, il passe au-dessus de la barre. Dans une zone, le lien est au bas du panneau.
 */
export function LienMentions() {
  const vue = useNavigation((s) => s.vue);
  if (vue !== ENSEMBLE) return null;
  return (
    <a
      href={MENTIONS}
      className="text-sur-ciel absolute bottom-[calc(4rem+max(0.75rem,env(safe-area-inset-bottom)))] left-2 flex h-11 items-center rounded px-3 text-xs underline underline-offset-2 focus-visible:outline-3 focus-visible:-outline-offset-3 focus-visible:outline-current min-[640px]:bottom-[max(0.75rem,env(safe-area-inset-bottom))]"
    >
      Mentions
    </a>
  );
}
