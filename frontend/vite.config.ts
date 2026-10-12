import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";
import { defineConfig } from "vitest/config";

// Backend (python -m asystent) działa na 8765; w trybie deweloperskim Vite przekazuje do niego /api.
const backend = process.env.ASYSTENT_BACKEND ?? "http://127.0.0.1:8765";

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["icon.svg"],
      manifest: {
        name: "Osobisty asystent",
        short_name: "Asystent",
        description: "Grafik, kalendarz, zadania i poczta w jednym miejscu",
        lang: "pl",
        theme_color: "#050b18",
        background_color: "#050b18",
        display: "standalone",
        start_url: "/",
        icons: [
          { src: "icon-192.png", sizes: "192x192", type: "image/png" },
          { src: "icon-512.png", sizes: "512x512", type: "image/png" },
          { src: "icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
        ],
      },
      workbox: {
        navigateFallback: "/index.html",
        navigateFallbackDenylist: [/^\/api\//, /^\/ics\//],
        globPatterns: ["**/*.{js,css,html,svg,png,woff2}"],
        runtimeCaching: [
          {
            // Ostatnie znane dane, gdy serwer (komputer w domu) jest wyłączony. Bez logowania, kopii bazy
            // i plików do pobrania (.ics, .csv, .json): te nie powinny leżeć w pamięci przeglądarki.
            urlPattern: ({ url }) =>
              url.pathname.startsWith("/api/") &&
              !url.pathname.startsWith("/api/auth") &&
              !url.pathname.startsWith("/api/backups") &&
              !/\.(ics|csv|json)$/.test(url.pathname),
            handler: "NetworkFirst",
            options: { cacheName: "api", networkTimeoutSeconds: 4, expiration: { maxEntries: 200, maxAgeSeconds: 60 * 60 * 24 * 60 } },
          },
        ],
      },
    }),
  ],
  server: { proxy: { "/api": backend, "/ics": backend } },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["src/test-setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
