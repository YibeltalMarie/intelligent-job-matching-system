import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the API runs on port 8000; the proxy avoids CORS issues.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": { target: "http://localhost:8000", changeOrigin: true } },
  },
  build: {
    rollupOptions: {
      output: {
        // charts are only used on the admin Benchmarks page, so they ship in their own file
        manualChunks: { charts: ["recharts"], react: ["react", "react-dom", "react-router-dom"] },
      },
    },
  },
});
