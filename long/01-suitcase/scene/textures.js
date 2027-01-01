// Все текстуры рисуются кодом (CanvasTexture) — никаких внешних файлов, букв и логотипов.
import * as THREE from 'three';
import { mulberry32, TAU } from 'kit/util.js';

function canvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  return [c, c.getContext('2d')];
}
function toTex(c, { repeat = true, aniso = 8 } = {}) {
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = aniso;
  return t;
}
function speckle(g, w, h, rng, n, colors, size = 2) {
  for (let i = 0; i < n; i++) {
    g.fillStyle = colors[Math.floor(rng() * colors.length)];
    g.globalAlpha = 0.25 + rng() * 0.5;
    g.fillRect(rng() * w, rng() * h, 1 + rng() * size, 1 + rng() * size);
  }
  g.globalAlpha = 1;
}

/** Резиновая лента: x — вдоль (1 повтор = 1 м), y — поперёк. */
export function beltTexture() {
  const [c, g] = canvas(512, 256), rng = mulberry32(11);
  g.fillStyle = '#23262d'; g.fillRect(0, 0, 512, 256);
  speckle(g, 512, 256, rng, 2600, ['#2c3038', '#1b1d23', '#343842'], 2);
  for (let i = 0; i < 8; i++) {                      // мелкий поперечный рубчик
    g.fillStyle = i === 0 ? '#4a505c' : '#2b2f37';
    g.fillRect(i * 64, 0, i === 0 ? 5 : 2, 256);
  }
  g.fillStyle = 'rgba(255,255,255,0.05)';            // потёртая середина
  g.fillRect(0, 70, 512, 116);
  g.fillStyle = '#15171b'; g.fillRect(0, 0, 512, 6); g.fillRect(0, 250, 512, 6);
  return toTex(c);
}

/** Жёлто-чёрная разметка, диагональные полосы. */
export function hazardTexture() {
  const [c, g] = canvas(128, 128);
  g.fillStyle = '#f0b400'; g.fillRect(0, 0, 128, 128);
  g.fillStyle = '#16171a';
  for (let i = -2; i < 4; i++) {
    g.beginPath(); g.moveTo(i * 64, 0); g.lineTo(i * 64 + 32, 0); g.lineTo(i * 64 + 32 + 128, 128); g.lineTo(i * 64 + 128, 128); g.closePath(); g.fill();
  }
  return toTex(c);
}

/** Багажная бирка: белая бумага и штрихкоды (x — вдоль бирки, y — поперёк). */
export function tagTexture() {
  const [c, g] = canvas(512, 128), rng = mulberry32(5);
  g.fillStyle = '#fbfaf5'; g.fillRect(0, 0, 512, 128);
  g.fillStyle = '#1c1c1e';
  let x = 90;                                         // основной штрихкод: штрихи поперёк бирки
  while (x < 310) { const w = 2 + Math.floor(rng() * 3) * 2; g.fillRect(x, 26, w, 76); x += w + 2 + Math.floor(rng() * 3) * 2; }
  let y = 30;                                         // второй, повёрнутый (как на настоящих бирках)
  while (y < 98) { const h = 2 + Math.floor(rng() * 2) * 2; g.fillRect(350, y, 84, h); y += h + 2 + Math.floor(rng() * 3) * 2; }
  return toTex(c, { repeat: false });
}

/** Чёрная матовая резина шторки: почти ровный тон, светлые срезы по краям (x — поперёк полосы, y — вдоль). */
export function rubberTexture() {
  const [c, g] = canvas(128, 512), rng = mulberry32(17);
  g.fillStyle = '#414247'; g.fillRect(0, 0, 128, 512);
  for (let i = 0; i < 14; i++) { g.fillStyle = rng() < 0.5 ? 'rgba(255,255,255,0.012)' : 'rgba(0,0,0,0.03)'; g.fillRect(rng() * 128, 0, 10 + rng() * 26, 512); }
  speckle(g, 128, 512, rng, 500, ['#45464b', '#3b3c41'], 1.5);
  const gr = g.createLinearGradient(0, 0, 128, 0);
  gr.addColorStop(0, 'rgba(255,255,255,0.34)'); gr.addColorStop(0.03, 'rgba(255,255,255,0.05)'); gr.addColorStop(0.6, 'rgba(0,0,0,0)'); gr.addColorStop(0.94, 'rgba(0,0,0,0.16)'); gr.addColorStop(0.985, 'rgba(0,0,0,0.3)'); gr.addColorStop(1, 'rgba(255,255,255,0.12)');
  g.fillStyle = gr; g.fillRect(0, 0, 128, 512);
  return toTex(c, { repeat: false });
}

/** Матовая шлифованная сталь: тонкие штрихи вдоль детали и мягкие тёплые и холодные отсветы. along: 'v' — штрихи вдоль v, 'u' — вдоль u. */
export function brushedTexture(along = 'v') {
  const S = 256, [c, g] = canvas(S, S), rng = mulberry32(23);
  const bar = (p, w) => (along === 'v' ? g.fillRect(p, 0, w, S) : g.fillRect(0, p, S, w));
  g.fillStyle = '#b9b7b8'; g.fillRect(0, 0, S, S);
  const gr = along === 'v' ? g.createLinearGradient(0, 0, 0, S) : g.createLinearGradient(0, 0, S, 0);      // отсветы поперёк штрихов
  for (const [k, col] of [[0, '#b4b5ba'], [0.16, '#cfcbc9'], [0.3, '#b0b3ba'], [0.5, '#abafb8'], [0.66, '#bfbfc2'], [0.78, '#d9d4d0'], [0.9, '#b7b8bc'], [1, '#b4b5ba']]) gr.addColorStop(k, col);
  g.fillStyle = gr; g.fillRect(0, 0, S, S);
  for (let i = 0; i < 420; i++) { g.fillStyle = rng() < 0.5 ? `rgba(255,255,255,${0.015 + rng() * 0.035})` : `rgba(40,42,50,${0.01 + rng() * 0.025})`; bar(rng() * S, 0.5 + rng() * 1.2); }
  return toTex(c);
}

/** Светлая плитка терминала (повтор 2×2 м). */
export function tileTexture() {
  const [c, g] = canvas(512, 512), rng = mulberry32(3);
  for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) {
    const v = 214 + Math.floor(rng() * 14);
    g.fillStyle = `rgb(${v},${v + 2},${v + 6})`; g.fillRect(i * 256, j * 256, 256, 256);
  }
  speckle(g, 512, 512, rng, 1500, ['#c9ccd2', '#eceef1'], 2);
  g.strokeStyle = '#aeb3ba'; g.lineWidth = 3;
  for (let i = 0; i <= 2; i++) { g.beginPath(); g.moveTo(i * 256, 0); g.lineTo(i * 256, 512); g.stroke(); g.beginPath(); g.moveTo(0, i * 256); g.lineTo(512, i * 256); g.stroke(); }
  return toTex(c);
}

/** Тёмный бетонный пол техэтажа: пятна света, жёлтые дорожки (повтор 12×12 м). */
export function hallFloorTexture() {
  const S = 1024, [c, g] = canvas(S, S), rng = mulberry32(8);
  g.fillStyle = '#121a2a'; g.fillRect(0, 0, S, S);
  speckle(g, S, S, rng, 5000, ['#17213a', '#0e1522', '#1b2744'], 3);
  for (const [x, y] of [[S * 0.25, S * 0.25], [S * 0.75, S * 0.25], [S * 0.25, S * 0.75], [S * 0.75, S * 0.75]]) {   // пятна света под лампами
    const gr = g.createRadialGradient(x, y, 0, x, y, S * 0.21);
    gr.addColorStop(0, 'rgba(120,150,205,0.34)'); gr.addColorStop(0.5, 'rgba(90,120,180,0.12)'); gr.addColorStop(1, 'rgba(70,110,170,0)');
    g.fillStyle = gr; g.fillRect(0, 0, S, S);
  }
  g.fillStyle = '#c99a10';                            // дорожки для персонала
  g.fillRect(0, S * 0.5 - 40, S, 6); g.fillRect(0, S * 0.5 + 34, S, 6);
  g.fillRect(S * 0.5 - 40, 0, 6, S); g.fillRect(S * 0.5 + 34, 0, 6, S);
  g.fillStyle = '#121a2a'; g.fillRect(S * 0.5 - 34, S * 0.5 - 34, 68, 68);
  return toTex(c);
}

/** Мягкое свечение (для ламп, лазеров, индикаторов). */
export function glowTexture() {
  const [c, g] = canvas(128, 128);
  const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.25, 'rgba(255,255,255,0.55)'); gr.addColorStop(0.6, 'rgba(255,255,255,0.12)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
  return toTex(c, { repeat: false, aniso: 1 });
}

/** Окна терминала: небо + импосты. */
export function windowTexture() {
  const [c, g] = canvas(512, 256);
  const gr = g.createLinearGradient(0, 0, 0, 256);
  gr.addColorStop(0, '#8cc8ff'); gr.addColorStop(0.65, '#d9efff'); gr.addColorStop(1, '#fff4dc');
  g.fillStyle = gr; g.fillRect(0, 0, 512, 256);
  g.fillStyle = 'rgba(255,255,255,0.8)';              // облака
  for (const [x, y, r] of [[90, 70, 26], [120, 78, 20], [64, 80, 18], [350, 120, 30], [390, 128, 22], [318, 130, 18]]) { g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill(); }
  g.fillStyle = '#5b6470';
  for (let i = 0; i <= 4; i++) g.fillRect(i * 128 - 4, 0, 8, 256);
  g.fillRect(0, 150, 512, 6);
  return toTex(c);
}

/** Панель-пиктограмма над стойкой (чемодан/стрелка/самолёт) — без текста. */
export function signTexture(kind) {
  const [c, g] = canvas(256, 128);
  g.fillStyle = '#1f3a5f'; g.fillRect(0, 0, 256, 128);
  g.fillStyle = '#ffffff'; g.strokeStyle = '#ffffff'; g.lineWidth = 10; g.lineJoin = 'round'; g.lineCap = 'round';
  if (kind === 'bag') {
    g.fillRect(78, 48, 100, 58); g.strokeRect(104, 26, 48, 24);
    g.fillStyle = '#1f3a5f'; g.fillRect(100, 48, 8, 58); g.fillRect(148, 48, 8, 58);
  } else {
    g.beginPath(); g.moveTo(60, 64); g.lineTo(186, 64); g.stroke();
    g.beginPath(); g.moveTo(150, 30); g.lineTo(190, 64); g.lineTo(150, 98); g.stroke();
  }
  return toTex(c, { repeat: false });
}

// ---------- семисегментное табло (только цифры) ----------
const SEG = { 0: 'abcdef', 1: 'bc', 2: 'abged', 3: 'abgcd', 4: 'fgbc', 5: 'afgcd', 6: 'afgedc', 7: 'abc', 8: 'abcdefg', 9: 'abfgcd' };
function drawDigit(g, d, x, y, w, h, on, off) {
  const t = Math.max(2, w * 0.2), segs = {
    a: [x + t, y, w - 2 * t, t], g: [x + t, y + h / 2 - t / 2, w - 2 * t, t], d: [x + t, y + h - t, w - 2 * t, t],
    f: [x, y + t, t, h / 2 - 1.5 * t], b: [x + w - t, y + t, t, h / 2 - 1.5 * t],
    e: [x, y + h / 2 + t / 2, t, h / 2 - 1.5 * t], c: [x + w - t, y + h / 2 + t / 2, t, h / 2 - 1.5 * t],
  };
  for (const k of 'abcdefg') {
    const lit = d !== null && SEG[d].includes(k);
    if (!lit && !off) continue;
    g.fillStyle = lit ? on : off;
    const [sx, sy, sw, sh] = segs[k];
    g.beginPath(); g.roundRect(sx, sy, sw, sh, t / 2.5); g.fill();
  }
}

/**
 * Табло: digits — массив цифр (null = ещё не пришла), state: 'scan' | 'ok'.
 * Возвращает { texture, draw(digits, state, pulse) }.
 */
export function makeDisplay(count = 10, { w = 640, h = 176 } = {}) {
  const [c, g] = canvas(w, h);
  const texture = toTex(c, { repeat: false, aniso: 4 });
  const draw = (digits, state = 'scan', pulse = 0) => {
    const ok = state === 'ok';
    g.fillStyle = ok ? '#0d8f3f' : '#0a0d12'; g.fillRect(0, 0, w, h);
    if (ok) { g.fillStyle = `rgba(150,255,170,${0.25 * pulse})`; g.fillRect(0, 0, w, h); }
    const checkW = ok ? h * 0.9 : 0, pad = 20, dw = (w - 2 * pad - checkW) / count, dh = h - 2 * 36;
    for (let i = 0; i < count; i++) {
      drawDigit(g, digits[i] ?? null, pad + i * dw + dw * 0.14, 36, dw * 0.72, dh, ok ? '#eaffea' : '#ff5a36', ok ? null : '#2a1512');
    }
    if (ok) {                                           // галочка
      g.strokeStyle = '#ffffff'; g.lineWidth = 18; g.lineCap = 'round'; g.lineJoin = 'round';
      const x0 = w - checkW - 2, cy = h / 2;
      g.beginPath(); g.moveTo(x0 + checkW * 0.2, cy + 2); g.lineTo(x0 + checkW * 0.42, cy + 30); g.lineTo(x0 + checkW * 0.82, cy - 38); g.stroke();
    }
    texture.needsUpdate = true;
  };
  draw(new Array(count).fill(null));
  return { texture, draw };
}

/** Маленькое табло весов на стойке: число с одной «десятой» (точка — не буква). */
export function makeScaleDisplay() {
  const [c, g] = canvas(256, 112);
  const texture = toTex(c, { repeat: false, aniso: 4 });
  const draw = (value) => {
    g.fillStyle = '#07120c'; g.fillRect(0, 0, 256, 112);
    const s = value.toFixed(1).padStart(4, ' ');
    let x = 26;
    for (const ch of s) {
      if (ch === '.') { g.fillStyle = '#5dff8a'; g.beginPath(); g.arc(x + 2, 88, 6, 0, TAU); g.fill(); x += 20; continue; }
      drawDigit(g, ch === ' ' ? null : Number(ch), x, 20, 46, 72, '#5dff8a', '#0f2a19');
      x += 62;
    }
    texture.needsUpdate = true;
  };
  draw(0);
  return { texture, draw };
}

/** Платформа «томографа»: кольца и риски на прозрачном фоне. */
export function xrayGridTexture() {
  const S = 1024, [c, g] = canvas(S, S);
  g.clearRect(0, 0, S, S);
  g.strokeStyle = 'rgba(90,200,255,0.55)';
  for (const [r, lw] of [[500, 3], [420, 1.5], [330, 1.5], [230, 1.5], [120, 1.5]]) { g.lineWidth = lw; g.beginPath(); g.arc(S / 2, S / 2, r, 0, TAU); g.stroke(); }
  for (let i = 0; i < 72; i++) {
    const a = (i / 72) * TAU, r0 = i % 6 === 0 ? 440 : 468, r1 = 500;
    g.lineWidth = i % 6 === 0 ? 4 : 2;
    g.beginPath(); g.moveTo(S / 2 + r0 * Math.cos(a), S / 2 + r0 * Math.sin(a)); g.lineTo(S / 2 + r1 * Math.cos(a), S / 2 + r1 * Math.sin(a)); g.stroke();
  }
  g.lineWidth = 1.5; g.strokeStyle = 'rgba(90,200,255,0.3)';
  g.beginPath(); g.moveTo(S / 2, 12); g.lineTo(S / 2, S - 12); g.moveTo(12, S / 2); g.lineTo(S - 12, S / 2); g.stroke();
  return toTex(c, { repeat: false });
}

/** Вертикальный градиент (фон «рентгеновского» экрана, небо зала). */
export function gradientTexture(stops, h = 256) {
  const [c, g] = canvas(4, h);
  const gr = g.createLinearGradient(0, 0, 0, h);
  for (const [k, col] of stops) gr.addColorStop(k, col);
  g.fillStyle = gr; g.fillRect(0, 0, 4, h);
  return toTex(c, { repeat: false, aniso: 1 });
}
