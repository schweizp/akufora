// SPDX-License-Identifier: GPL-3.0-or-later
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  build: { assetsInlineLimit: 0 }, // die Schutzregeln (CSP) erlauben nur eigene Dateien
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});
