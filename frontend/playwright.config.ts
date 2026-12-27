import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  timeout: 60000,
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:8124",
    launchOptions: {
      executablePath: process.env.CHROMIUM_PATH || undefined,
      args: ["--no-sandbox"],
    },
  },
  webServer: {
    command: "python ../run.py",
    url: "http://127.0.0.1:8124",
    reuseExistingServer: false,
    env: {
      LISTEN: "127.0.0.1:8124",
      LITORA_DATA: process.env.LITORA_DATA || "test-data",
    },
  },
});
