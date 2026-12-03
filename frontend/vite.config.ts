import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The API target is configurable so the dev server and preview server can reach a native API on 8244.
const apiTarget = process.env.P44_API_URL || "http://127.0.0.1:8244";
const proxy = Object.fromEntries(
  ["/api", "/health", "/openapi.json", "/docs", "/metrics", "/redoc"].map((path) => [path, apiTarget]),
);

export default defineConfig({
  plugins: [react()],
  server: { host: "127.0.0.1", port: 5244, proxy },
  preview: { host: "127.0.0.1", port: 5244, proxy },
});
