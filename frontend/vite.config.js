import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server proxies /api straight to FastAPI so the frontend never needs
// to know the backend's host/port; nginx does the same job in production
// (see docker/nginx.conf) so the app talks to the same relative path in
// both environments.
export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    proxy: {
      "/api": {
        target: process.env.VITE_API_PROXY_TARGET || "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
