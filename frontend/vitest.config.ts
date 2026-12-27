import { defineConfig } from "vitest/config";
export default defineConfig({ test: { environment: "jsdom", include: ["tests-ui/**/*.test.tsx"], globals: false, pool: "forks", maxWorkers: 1 } });
