/** Message centré par-dessus la scène : chargement ou erreur. */
export function Message({ erreur = false, children }: { erreur?: boolean; children: React.ReactNode }) {
  return (
    <div
      role={erreur ? "alert" : "status"}
      className="bg-ciel text-sur-ciel absolute inset-0 z-10 flex items-center justify-center p-6 text-center text-lg"
    >
      <p className="max-w-md">{children}</p>
    </div>
  );
}
