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
    // No pool config - let vitest choose the best default for the environment
    // This avoids worker startup issues with undici in CI (Node 24)
  },
});
