import { defineConfig } from "vite";
import { readFileSync } from "node:fs";
// Only the search index is bundled. Home Assistant renders the icons.
const icons = JSON.parse(
  readFileSync(
    new URL("./node_modules/@mdi/svg/meta.json", import.meta.url),
    "utf8",
  ),
);
export default defineConfig({
  define: {
    __MDI_NAMES__: JSON.stringify(
      icons.map((icon: { name: string }) => icon.name),
    ),
  },
  build: {
    target: "es2022",
    outDir: "../custom_components/callbridge/frontend",
    emptyOutDir: true,
    lib: { entry: "src/panel.ts", formats: ["es"], fileName: () => "panel.js" },
    rollupOptions: { output: { inlineDynamicImports: true } },
  },
});
