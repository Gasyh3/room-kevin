import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

export default defineConfig([
  ...nextVitals,
  ...nextTs,
  globalIgnores([
    "assets-3d/**",
    "labs/**",
    "docs/**",
    ".claude/**",
    ".next/**",
    "public/**",
    "src/genere/**",
    "test-results/**",
    "next-env.d.ts",
  ]),
]);
