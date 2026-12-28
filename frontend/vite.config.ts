import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  // The server forbids inline content, so small files must stay files.
  build: { assetsInlineLimit: 0 },
  server: { cors: false, host: "127.0.0.1", proxy: { "/api": "http://127.0.0.1:8000" } },
  test: { environment: "jsdom" },
});
