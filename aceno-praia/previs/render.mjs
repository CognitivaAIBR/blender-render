// Renderiza previs/index.html quadro a quadro em Chromium headless via CDP puro
// (sem biblioteca Playwright — so o binario em ~/.cache/ms-playwright + WebSocket nativo do Node).
// Uso: node previs/render.mjs   (a partir da pasta do projeto)
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync, readdirSync } from 'node:fs';
import { homedir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const proj = dirname(here);
const outDir = join(here, 'frames');
mkdirSync(outDir, { recursive: true });

const pw = join(homedir(), '.cache/ms-playwright');
const shell = readdirSync(pw).filter(d => d.startsWith('chromium_headless_shell-')).sort().pop();
const chrome = join(pw, shell, 'chrome-headless-shell-linux64', 'chrome-headless-shell');

const HTTP = 8765, CDP = 9333;
const server = spawn('python3', ['-m', 'http.server', String(HTTP), '--bind', '127.0.0.1'], { cwd: proj, stdio: 'ignore' });
const browser = spawn(chrome, [
  `--remote-debugging-port=${CDP}`, '--headless', '--no-sandbox', '--hide-scrollbars',
  '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist',
  '--window-size=1920,1080', `--user-data-dir=/tmp/previs-chrome-${process.pid}`, 'about:blank',
], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const cleanup = () => { try { browser.kill('SIGKILL'); } catch {} try { server.kill(); } catch {} };
process.on('exit', cleanup);

let targets;
for (let i = 0; i < 50; i++) {
  try { targets = await (await fetch(`http://127.0.0.1:${CDP}/json`)).json(); if (targets.length) break; } catch {}
  await sleep(200);
}
const page = targets.find(t => t.type === 'page');
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise(r => ws.addEventListener('open', r));
let id = 0; const pending = new Map();
ws.addEventListener('message', ev => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { const { res, rej } = pending.get(m.id); pending.delete(m.id); m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result); }
});
const send = (method, params = {}) => new Promise((res, rej) => { const i = ++id; pending.set(i, { res, rej }); ws.send(JSON.stringify({ id: i, method, params })); });
const evaluate = async expr => {
  const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails));
  return r.result.value;
};

await send('Page.enable');
await send('Runtime.enable');
await send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: `http://127.0.0.1:${HTTP}/previs/index.html?render=1` });
for (let i = 0; i < 100 && !(await evaluate('!!window.previsReady').catch(() => false)); i++) await sleep(200);
if (!(await evaluate('!!window.previsReady'))) { console.error('pagina nao ficou pronta'); process.exit(1); }

const N = await evaluate('240');
const t0 = Date.now();
for (let f = 0; f < N; f++) {
  await evaluate(`window.setFrame(${f})`);
  const shot = await send('Page.captureScreenshot', { format: 'png', clip: { x: 0, y: 0, width: 1920, height: 1080, scale: 1 } });
  writeFileSync(join(outDir, String(f).padStart(5, '0') + '.png'), Buffer.from(shot.data, 'base64'));
  if (f % 40 === 0) console.log(`quadro ${f} (${((Date.now() - t0) / 1000).toFixed(1)} s)`);
}
console.log(`ok: ${N} quadros em ${((Date.now() - t0) / 1000).toFixed(1)} s -> ${outDir}`);
ws.close(); cleanup(); process.exit(0);
