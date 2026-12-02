import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // Lets any host reach this dev server -- needed for the ngrok tunnel
    // (see project notes on sharing the site publicly for testing), whose
    // Host header Vite would otherwise reject. Fine for a temporary public
    // test; not something to leave on for a real deployment.
    allowedHosts: true,
    // Proxies backend API calls through this SAME origin instead of
    // pointing the frontend at a second, separately-tunneled backend URL.
    // ngrok's free tier only allows one tunnel/session at a time, so a
    // second public tunnel for the backend isn't an option here -- this
    // also means the backend itself never has to be exposed publicly,
    // and there's no CORS to configure since everything's same-origin
    // from the browser's point of view. See services/api.ts's
    // VITE_API_BASE_URL=/api-proxy.
    proxy: {
      "/api-proxy": {
        target: "http://127.0.0.1:8001",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api-proxy/, ""),
      },
    },
  },
});
