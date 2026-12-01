const { defineConfig } = require('@playwright/test');
const port = process.env.TURTLE_TEST_PORT || '8000';
const executablePath = process.env.TURTLE_BROWSER_EXECUTABLE;

module.exports = defineConfig({
  testDir: './tests',
  timeout: 30_000,
  use: { baseURL: `http://127.0.0.1:${port}`, headless: true,
    ...(executablePath ? { launchOptions: { executablePath } } : {}) },
  reporter: 'list',
});
