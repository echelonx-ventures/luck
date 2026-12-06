import { defineConfig } from "vitest/config";
import path from "path";

export default defineConfig({
  test: {
    environment: "jsdom",
    globals: true,
    include: ["**/*.test.{ts,tsx}"],
    exclude: ["**/e2e/**", "**/node_modules/**"],
    setupFiles: ["./vitest.setup.ts"],
    alias: {
      "@": path.resolve(__dirname, "./"),
    },
    pool: "vmThreads",
    poolOptions: {
      threads: {
        singleThread: true,
      },
    },
  },
});
