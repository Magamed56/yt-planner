#!/usr/bin/env node
// Общий покадровый рендерер программных сцен (Three.js / Canvas) в mp4.
//
//   node long/render/render.mjs <папка сцены> --out <file.mp4>
//        [--fps 30] [--from 0 --to 30.5] [--workers 3] [--width 1920 --height 1080]
//        [--crf 16] [--tmp <папка для кадров>] [--keep] [--query "tl=timeline-ru.json"]
//
// Доп. режимы для проверки глазами (без сборки mp4):
//   --stills "0.5,2.2,7"  --out <папка>     отдельные кадры t_<сек>.jpg
//   --sheet <sheet.jpg> [--count 16] [--cols 4] [--tile 640]   контактный лист по всей длине
//   --serve [--port 8123]                   просто поднять сервер и открыть сцену в браузере
//
// Контракт сцены: <папка сцены>/index.html с <canvas id="c">; страница получает размер
// из ?w=&h=, выставляет window.ready = true и детерминированную window.renderAt(tSeconds)
// (кадр зависит только от t: никаких Date.now / Math.random без сида).
// Необязательно: window.sceneDuration (сек) — длина по умолчанию для --to.
//
// Сервер отдаёт: /            → папка сцены
//                /vendor/three/ → long/render/node_modules/three/
//                /kit/        → long/render/kit/ (общие модули анимации)
//                /shared/     → --shared <папка относительно сцены> (общие детали эпизода; по умолчанию сама сцена)

import { createRequire } from 'module';
import { spawn } from 'child_process';
import { fileURLToPath } from 'url';
import http from 'http';
import fs from 'fs';
import os from 'os';
import path from 'path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire('/opt/node-tools/node_modules/');
const { chromium } = require('playwright');

// ---------- аргументы ----------
function parseArgs(argv) {
  const a = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (k.startsWith('--')) {
      const next = argv[i + 1];
      if (next === undefined || next.startsWith('--')) a[k.slice(2)] = true;
      else { a[k.slice(2)] = next; i++; }
    } else a._.push(k);
  }
  return a;
}
const args = parseArgs(process.argv.slice(2));
if (!args._[0]) {
  console.error('Использование: node render.mjs <папка сцены> --out <file.mp4> [--fps 30] [--from 0 --to T] [--workers 3] [--width 1920 --height 1080]');
  process.exit(1);
}
const sceneDir = path.resolve(args._[0]);
const fps = Number(args.fps ?? 30);
const width = Number(args.width ?? 1920);
const height = Number(args.height ?? 1080);
const workers = Math.max(1, Number(args.workers ?? 3));
const quality = Number(args.quality ?? 0.93);

// ---------- статический сервер ----------
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.wasm': 'application/wasm' };
const MOUNTS = [
  ['/vendor/three/', path.join(HERE, 'node_modules', 'three')],
  ['/kit/', path.join(HERE, 'kit')],
  ['/shared/', path.resolve(sceneDir, args.shared ?? '.')],   // --shared <папка относительно сцены>: общие детали эпизода
  ['/', sceneDir],
];
function startServer(port = 0) {
  return new Promise((resolve) => {
    const srv = http.createServer((req, res) => {
      let url = decodeURIComponent(req.url.split('?')[0]);
      if (url === '/') url = '/index.html';
      const [prefix, root] = MOUNTS.find(([p]) => url.startsWith(p));
      const file = path.normalize(path.join(root, url.slice(prefix.length)));
      if (!file.startsWith(root)) { res.writeHead(403); res.end(); return; }
      fs.readFile(file, (err, data) => {
        if (err) { res.writeHead(404); res.end('not found: ' + url); return; }
        res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] ?? 'application/octet-stream', 'Cache-Control': 'no-store' });
        res.end(data);
      });
    });
    srv.listen(port, '127.0.0.1', () => resolve(srv));
  });
}

// ---------- страница-рендерер ----------
const GL_ARGS = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
async function openWorker(base) {
  const browser = await chromium.launch({ args: GL_ARGS });
  const page = await browser.newPage({ viewport: { width, height } });
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning' || args.verbose) console.log(`[page ${m.type()}]`, m.text()); });
  page.on('pageerror', (e) => console.log('[page error]', e.message));
  await page.goto(`${base}/index.html?w=${width}&h=${height}${args.query ? '&' + args.query : ''}`);
  await page.waitForFunction('window.ready === true', null, { timeout: 120000 });
  return { browser, page };
}
// Кадр снимается прямо с канваса (toDataURL) — без участия композитора браузера.
async function grab(page, t) {
  const b64 = await page.evaluate(async ([tt, q]) => {
    await window.renderAt(tt);
    return document.getElementById('c').toDataURL('image/jpeg', q).split(',')[1];
  }, [t, quality]);
  return Buffer.from(b64, 'base64');
}

function run(cmd, argv) {
  return new Promise((resolve, reject) => {
    const p = spawn(cmd, argv, { stdio: ['ignore', 'ignore', 'pipe'] });
    let err = '';
    p.stderr.on('data', (d) => { err += d; if (err.length > 20000) err = err.slice(-10000); });
    p.on('close', (code) => (code === 0 ? resolve() : reject(new Error(`${cmd} завершился с кодом ${code}\n${err}`))));
  });
}

// Параллельный рендер списка кадров [{t, file}]
async function renderFrames(base, jobs, label) {
  const n = Math.min(workers, jobs.length);
  const pool = await Promise.all(Array.from({ length: n }, () => openWorker(base)));
  let next = 0, done = 0;
  const t0 = Date.now();
  let lastLog = 0;
  await Promise.all(pool.map(async ({ page }) => {
    for (;;) {
      const i = next++;
      if (i >= jobs.length) break;
      fs.writeFileSync(jobs[i].file, await grab(page, jobs[i].t));
      done++;
      const now = Date.now();
      if (now - lastLog > 5000 || done === jobs.length) {
        lastLog = now;
        const el = (now - t0) / 1000;
        console.log(`${label}: ${done}/${jobs.length} кадров, ${(el / done).toFixed(2)} с/кадр (стена), осталось ~${Math.round((el / done) * (jobs.length - done))} с`);
      }
    }
  }));
  const wall = (Date.now() - t0) / 1000;
  await Promise.all(pool.map(({ browser }) => browser.close()));
  return { wall, perFrame: wall / jobs.length, workers: n };
}

// ---------- основной сценарий ----------
const srv = await startServer(args.serve ? Number(args.port ?? 8123) : 0);
const base = `http://127.0.0.1:${srv.address().port}`;

if (args.serve) {
  console.log(`Сцена: ${base}/index.html?w=${width}&h=${height}  (Ctrl+C — остановить)`);
  await new Promise(() => {});
}

// длина сцены по умолчанию
let duration = args.to !== undefined ? Number(args.to) : null;
if (duration === null) {
  const { browser, page } = await openWorker(base);
  duration = await page.evaluate(() => window.sceneDuration ?? null);
  await browser.close();
  if (duration === null) { console.error('Не задан --to, а сцена не сообщает window.sceneDuration'); process.exit(1); }
}
const from = Number(args.from ?? 0);
const to = duration;

try {
  if (args.stills) {
    const outDir = path.resolve(args.out ?? '.');
    fs.mkdirSync(outDir, { recursive: true });
    const jobs = String(args.stills).split(',').map(Number).map((t) => ({ t, file: path.join(outDir, `t_${t.toFixed(2).padStart(6, '0')}.jpg`) }));
    const r = await renderFrames(base, jobs, 'кадры');
    console.log(`Готово: ${jobs.length} кадров в ${outDir} (${r.perFrame.toFixed(2)} с/кадр)`);
  } else if (args.sheet) {
    const count = Number(args.count ?? 16), cols = Number(args.cols ?? 4), tile = Number(args.tile ?? 640);
    const tmp = fs.mkdtempSync(path.join(args.tmp ? path.resolve(args.tmp) : os.tmpdir(), 'sheet-'));
    const jobs = Array.from({ length: count }, (_, i) => ({ t: from + ((i + 0.5) / count) * (to - from), file: path.join(tmp, `s_${String(i).padStart(3, '0')}.jpg`) }));
    await renderFrames(base, jobs, 'лист');
    const rows = Math.ceil(count / cols);
    await run('ffmpeg', ['-y', '-framerate', '1', '-i', path.join(tmp, 's_%03d.jpg'), '-vf', `scale=${tile}:-2,tile=${cols}x${rows}:padding=6:margin=6:color=0x101010`, '-frames:v', '1', '-q:v', '3', path.resolve(args.sheet)]);
    fs.rmSync(tmp, { recursive: true, force: true });
    console.log(`Контактный лист: ${path.resolve(args.sheet)}; времена: ${jobs.map((j) => j.t.toFixed(2)).join(', ')}`);
  } else {
    if (!args.out) { console.error('Нужен --out <file.mp4>'); process.exit(1); }
    const out = path.resolve(args.out);
    fs.mkdirSync(path.dirname(out), { recursive: true });
    const tmp = fs.mkdtempSync(path.join(args.tmp ? path.resolve(args.tmp) : os.tmpdir(), 'frames-'));
    const total = Math.round((to - from) * fps);
    const jobs = Array.from({ length: total }, (_, i) => ({ t: from + i / fps, file: path.join(tmp, `f_${String(i).padStart(5, '0')}.jpg`) }));
    console.log(`Рендер ${sceneDir}: ${from}–${to} с, ${total} кадров ${width}×${height} @${fps}, потоков: ${workers}`);
    const r = await renderFrames(base, jobs, 'рендер');
    const t1 = Date.now();
    await run('ffmpeg', ['-y', '-framerate', String(fps), '-i', path.join(tmp, 'f_%05d.jpg'),
      '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
      '-c:v', 'libx264', '-preset', 'slow', '-crf', String(args.crf ?? 16), '-pix_fmt', 'yuv420p',
      '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
      '-movflags', '+faststart', '-an', out]);
    if (!args.keep) fs.rmSync(tmp, { recursive: true, force: true });
    console.log(`Готово: ${out}`);
    console.log(`Кадры: ${r.wall.toFixed(0)} с всего, ${r.perFrame.toFixed(2)} с/кадр по стене (${(r.perFrame * r.workers).toFixed(2)} с/кадр на поток, потоков ${r.workers}); ffmpeg: ${((Date.now() - t1) / 1000).toFixed(0)} с${args.keep ? `; кадры оставлены в ${tmp}` : ''}`);
  }
} finally {
  srv.close();
}
