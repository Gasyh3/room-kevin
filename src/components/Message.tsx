/** Message centré par-dessus la scène, pendant son chargement. Absent de la version texte, donc aussi sans JavaScript. */
export function Message({ children }: { children: React.ReactNode }) {
  return (
    <div
      role="status"
      className="bg-ciel text-sur-ciel salon:flex absolute inset-0 z-10 hidden items-center justify-center p-6 text-center text-lg"
    >
      <p className="max-w-md">{children}</p>
    </div>
  );
}
