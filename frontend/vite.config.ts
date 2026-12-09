/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In development the browser talks to Vite only; /api is proxied to FastAPI,
// so no CORS round-trips and the same relative URLs work behind nginx in Docker.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Pre-bundle the 3D stack at server start so the first page load is not blocked compiling it.
  optimizeDeps: { include: ["three", "@react-three/fiber", "@react-three/drei", "motion/react", "maath"] },
  server: {
    port: 5173,
    proxy: {
      "/api": {
        // Keep local development isolated from the Lumen service on port 8000.
        target: process.env.VITE_PROXY_TARGET ?? "http://localhost:8010",
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
