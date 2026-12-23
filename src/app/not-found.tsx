import Link from "next/link";

export default function PageIntrouvable() {
  return (
    <main className="flex h-dvh flex-col items-center justify-center gap-4 p-6 text-center">
      <h1 className="text-2xl font-semibold">Page introuvable</h1>
      <Link href="/" className="flex min-h-11 items-center underline">
        Revenir au salon
      </Link>
    </main>
  );
}
