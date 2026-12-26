import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

export default defineConfig({
  plugins: [react(), tailwindcss(), viteSingleFile()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  // `PAGE=approved.html vite build --outDir dist-approved` builds the raw vs styled page
  build: { rollupOptions: { input: process.env.PAGE ?? "index.html" }, assetsInlineLimit: 100_000_000, chunkSizeWarningLimit: 20_000 },
});
