const { spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

const testDirectory = __dirname;
const apiDirectory = path.resolve(testDirectory, '..');
const workspaceRoot = path.resolve(testDirectory, '../../..');
const workspacePython = path.join(workspaceRoot, 'work', 'venv312', 'Scripts', 'python.exe');
const python = process.env.PYTHON || (fs.existsSync(workspacePython) ? workspacePython : 'python');
const port = process.env.TURTLE_TEST_PORT || '8000';
const healthUrl = `http://127.0.0.1:${port}/api/v1/health`;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function healthy(timeout = 1200) {
  try {
    const response = await fetch(healthUrl, { signal: AbortSignal.timeout(timeout) });
    return response.ok;
  } catch { return false; }
}

async function main() {
  let server = null;
  let runner = null;
  try {
    if (!(await healthy())) {
      server = spawn(python, ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', port], {
        cwd: apiDirectory,
        env: process.env,
        stdio: 'inherit',
        windowsHide: true,
      });
      let ready = false;
      for (let attempt = 0; attempt < 60; attempt++) {
        if (server.exitCode !== null) throw new Error(`Local API exited during startup (${server.exitCode}).`);
        if (await healthy()) { ready = true; break; }
        await sleep(500);
      }
      if (!ready) throw new Error(`Local API did not become healthy at ${healthUrl}.`);
    }

    const cli = path.join(testDirectory, 'node_modules', '@playwright', 'test', 'cli.js');
    runner = spawn(process.execPath, [cli, 'test'], {
      cwd: testDirectory,
      env: { ...process.env, TURTLE_TEST_PORT: port },
      stdio: 'inherit',
      windowsHide: true,
    });
    process.exitCode = await new Promise((resolve, reject) => {
      runner.once('error', reject);
      runner.once('exit', (code) => resolve(code ?? 1));
    });
  } finally {
    if (runner && runner.exitCode === null) runner.kill();
    if (server && server.exitCode === null) server.kill();
  }
}

main().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
