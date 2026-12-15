import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: {
    // Same as "paths" in tsconfig.json
    alias: { "@": fileURLToPath(new URL(".", import.meta.url)) },
  },
});
