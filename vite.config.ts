import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  // The site address follows the repo name automatically, so renaming the repo never breaks it.
  // BASE_PATH (set by the publish workflow from GitHub's own Pages settings) wins; locally it's "/".
  base: process.env.BASE_PATH
    ? process.env.BASE_PATH.replace(/\/?$/, "/")
    : process.env.GITHUB_REPOSITORY
      ? `/${process.env.GITHUB_REPOSITORY.split("/")[1]}/`
      : "/",
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": path.resolve(__dirname, "./src") },
  },
  server: { host: "127.0.0.1", port: 5183, strictPort: true },
});
