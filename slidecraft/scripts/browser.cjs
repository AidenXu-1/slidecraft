// Both layout checks use the same local Chrome. No download is needed.
const { homedir } = require('node:os');
const path = require('node:path');

module.exports = function loadChromium(local = require) {
  const override = process.env.PAPER_DECK_PLAYWRIGHT;
  if (override) return local(override).chromium;
  const shared = path.join(homedir(), '.cache', 'codex-runtimes', 'codex-primary-runtime',
    'dependencies', 'node', 'node_modules');
  for (const name of ['playwright', 'playwright-core', path.join(shared, 'playwright')]) {
    let entry;
    try { entry = local.resolve(name); }
    catch (error) {
      if (error.code === 'MODULE_NOT_FOUND') continue;
      throw error;
    }
    return local(entry).chromium;
  }
  throw new Error('未找到 Playwright。请将 PAPER_DECK_PLAYWRIGHT 指向已安装的 playwright 或 playwright-core 目录。');
};
