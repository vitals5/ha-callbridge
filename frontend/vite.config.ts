import { defineConfig } from "vite";
export default defineConfig({
  build: {
    target: "es2022",
    outDir: "../custom_components/callbridge/frontend",
    emptyOutDir: true,
    lib: { entry: "src/panel.ts", formats: ["es"], fileName: () => "panel.js" },
    rollupOptions: { output: { inlineDynamicImports: true } },
  },
});
