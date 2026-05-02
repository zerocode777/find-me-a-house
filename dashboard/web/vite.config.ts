import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:4567",
      "/images": "http://localhost:4567",
    },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});
