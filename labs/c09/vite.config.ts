import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Page de test jetable C09 : chemins relatifs pour pouvoir ouvrir dist/ depuis n'importe où.
export default defineConfig({
  base: "./",
  plugins: [react()],
});
