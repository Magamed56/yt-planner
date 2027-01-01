// Светлый зал выдачи — под картинку-соседа frames/s03-carousel.png: окна от пола до потолка, круглые колонны, светлая плитка,
// деревья в стальных кадках, синие кресла, стальная карусель с тёмной лентой, белый блок с проёмом и шторками.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { std, shadowed, shared } from 'shared/props.js';
import { brushedTexture } from 'shared/textures.js';
import { makeFrames, sweep } from 'kit/sweep.js';
import { mulberry32, TAU } from 'kit/util.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

export const HALL = {
  beltY: 0.52, openW: 1.14, openH: 0.8,        // проём тот же, что в первой сцене
  backX: -5.2,                                 // дальняя стена; лицо портала — x = 0, зал — x > 0
  turnX: 2.15, R: 2.1,                         // карусель: прямая → дуга радиуса R → обратно в стену
  halfW: 0.52, skirt: 0.07,
  winZ: 12.5, winX: 19, ceil: 5.4,
};

function canvasTex(w, h, draw, { repeat = false, aniso = 8 } = {}) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = aniso; if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
}

/** Резиновые «чешуи» карусели: дуги внахлёст, как на картинке. u — вдоль (1 повтор = 1,2 м), v — поперёк. */
const slatTexture = () => canvasTex(512, 256, (g, w, h) => {
  const rng = mulberry32(4); g.fillStyle = '#2f3034'; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 1500; i++) { g.fillStyle = rng() < 0.5 ? 'rgba(255,255,255,0.03)' : 'rgba(0,0,0,0.08)'; g.fillRect(rng() * w, rng() * h, 2, 1); }
  for (let k = -1; k < 5; k++) { const x = k * 128; for (const [dx, col, lw] of [[0, '#101114', 7], [6, 'rgba(255,255,255,0.13)', 3], [-7, 'rgba(0,0,0,0.25)', 9]]) { g.strokeStyle = col; g.lineWidth = lw; g.beginPath(); g.moveTo(x + dx, -4); g.quadraticCurveTo(x + dx + 70, h / 2, x + dx, h + 4); g.stroke(); } }
}, { repeat: true });

const skyTexture = () => canvasTex(2048, 512, (g, w, h) => {
  const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, '#8fb9ec'); gr.addColorStop(0.5, '#bdd7f5'); gr.addColorStop(0.74, '#e6eef8'); gr.addColorStop(0.78, '#dfe3e6'); gr.addColorStop(0.8, '#b9c2c4'); gr.addColorStop(1, '#a7adb2'); g.fillStyle = gr; g.fillRect(0, 0, w, h);
  const rng = mulberry32(9); g.filter = 'blur(7px)';
  for (let i = 0; i < 16; i++) { const x = rng() * w, y = 60 + rng() * 210; g.fillStyle = 'rgba(255,255,255,0.35)'; for (let k = 0; k < 6; k++) { g.beginPath(); g.ellipse(x + (k - 3) * 36, y + rng() * 14, 50, 11 + rng() * 9, 0, 0, TAU); g.fill(); } }
  g.filter = 'blur(2.2px)'; g.fillStyle = '#93a4b4'; for (let i = 0; i < 26; i++) g.fillRect(rng() * w, 388 - rng() * 12, 50 + rng() * 120, 26);       // дальние постройки
  for (const x of [520, 1480]) { g.fillStyle = '#7f95ad'; g.fillRect(x - 7, 262, 14, 136); g.fillStyle = '#56789a'; g.beginPath(); g.moveTo(x - 26, 262); g.lineTo(x + 26, 262); g.lineTo(x + 19, 236); g.lineTo(x - 19, 236); g.fill(); g.fillStyle = '#dfe8f0'; g.fillRect(x - 21, 230, 42, 7); }   // башня
  const plane = (x, y, s, f) => { g.save(); g.translate(x, y); g.scale(s * f, s); g.fillStyle = '#eef2f6'; g.beginPath(); g.ellipse(0, 0, 120, 15, 0, 0, TAU); g.fill(); g.beginPath(); g.moveTo(-118, -4); g.lineTo(-142, -52); g.lineTo(-118, -52); g.lineTo(-84, -8); g.fill(); g.fillStyle = '#c5cfda'; g.beginPath(); g.moveTo(-6, 2); g.lineTo(-66, 24); g.lineTo(-40, 24); g.lineTo(34, 4); g.fill(); g.fillStyle = '#9fb0c0'; g.fillRect(-16, 14, 26, 10); g.fillStyle = '#7e93a8'; g.fillRect(96, -7, 14, 5); g.fillStyle = '#8b98a5'; g.fillRect(60, 14, 4, 15); g.fillRect(-30, 14, 4, 15); g.restore(); };
  plane(840, 392, 1.0, 1); plane(1790, 394, 0.85, -1); plane(180, 392, 0.7, 1);
}, { aniso: 4 });

const floorTexture = () => canvasTex(1024, 1024, (g, w, h) => {
  const rng = mulberry32(3);
  for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { const v = 128 + Math.floor(rng() * 6); g.fillStyle = `rgb(${v + 6},${v},${v})`; g.fillRect(i * 256, j * 256, 256, 256); }
  for (let i = 0; i < 2600; i++) { g.fillStyle = rng() < 0.5 ? 'rgba(255,255,255,0.05)' : 'rgba(70,60,60,0.04)'; g.fillRect(rng() * w, rng() * h, 2, 2); }
  g.strokeStyle = 'rgba(88,82,84,0.6)'; g.lineWidth = 2; for (let i = 0; i <= 4; i++) { g.beginPath(); g.moveTo(i * 256, 0); g.lineTo(i * 256, h); g.moveTo(0, i * 256); g.lineTo(w, i * 256); g.stroke(); }
}, { repeat: true });

export function buildHall() {
  const P = HALL, group = new THREE.Group(), { tex } = shared();
  const add = (m) => { group.add(m); return m; };
  const box = (w, h, d, m, x, y, z, cast = false) => { const b = add(shadowed(new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m), cast)); b.position.set(x, y, z); return b; };
  const brushV = brushedTexture('v'), brushU = brushedTexture('u');
  const steelV = new THREE.MeshStandardMaterial({ color: 0xcfd1d6, map: brushV, roughness: 0.4, metalness: 0.4 }), steelU = new THREE.MeshStandardMaterial({ color: 0xcfcdcc, map: brushU, roughness: 0.34, metalness: 0.45, side: THREE.DoubleSide });
  const wallM = std(0xbfc0c7, 0.6), winM = std(0x76879c, 0.5, 0.1);

  // ---------- пол, потолок ----------
  const ft = floorTexture(); ft.repeat.set(16, 16);
  const floor = add(new THREE.Mesh(new THREE.PlaneGeometry(64, 64), new THREE.MeshStandardMaterial({ map: ft, roughness: 0.24 }))); floor.rotation.x = -Math.PI / 2; floor.position.set(8, 0, 2); floor.receiveShadow = true;
  // блики окон на полированном полу: светлые размытые полосы, уходящие к окнам
  const streak = canvasTex(1024, 256, (g, w, h) => { g.filter = 'blur(9px)'; const rng = mulberry32(6); for (let i = 0; i < 22; i++) { const x = i * 48 + rng() * 10, gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, 'rgba(255,255,255,0.85)'); gr.addColorStop(0.5, 'rgba(255,250,242,0.35)'); gr.addColorStop(1, 'rgba(255,245,235,0)'); g.fillStyle = gr; g.fillRect(x, 0, 24 + rng() * 12, h); } });
  const sheen = (w, d, x, z, ry) => { const m = add(new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshBasicMaterial({ map: streak, transparent: true, opacity: 0.5, depthWrite: false, toneMapped: false, fog: false }))); m.rotation.set(-Math.PI / 2, 0, ry); m.position.set(x, 0.004, z); };
  sheen(40, 9, 6, P.winZ - 4.5, 0); sheen(30, 11, P.winX - 5.5, 2, -Math.PI / 2);
  const ceil = add(new THREE.Mesh(new THREE.PlaneGeometry(64, 64), std(0xa9a8ac, 0.95))); ceil.rotation.x = Math.PI / 2; ceil.position.set(8, P.ceil, 2);
  const m4 = new THREE.Matrix4(), pan = []; for (let x = 1.5; x < P.winX; x += 2.6) for (let z = -11; z < P.winZ; z += 2.6) pan.push([x + (Math.round(z / 2.6) % 2) * 1.3, z]);
  const panels = add(new THREE.InstancedMesh(new THREE.BoxGeometry(1.15, 0.04, 0.3), new THREE.MeshBasicMaterial({ color: 0xfff6e6, toneMapped: false }), pan.length)); pan.forEach(([x, z], i) => panels.setMatrixAt(i, m4.makeTranslation(x, P.ceil - 0.02, z)));

  // ---------- окна: небо с аэродромом за переплётом ----------
  const sky = skyTexture(), skyM = new THREE.MeshBasicMaterial({ map: sky, toneMapped: false, fog: false });
  const s1 = add(new THREE.Mesh(new THREE.PlaneGeometry(60, 15), skyM)); s1.position.set(4, 4.1, P.winZ + 9); s1.rotation.y = Math.PI;
  const s2 = add(new THREE.Mesh(new THREE.PlaneGeometry(60, 15), skyM)); s2.position.set(P.winX + 9, 4.1, 0); s2.rotation.y = -Math.PI / 2;
  const bars = [], bar = (w, h, d, x, y, z) => bars.push([w, h, d, x, y, z]);
  for (let x = -6.5; x <= P.winX + 0.1; x += 1.5) bar(0.085, P.ceil, 0.16, x, P.ceil / 2, P.winZ);
  for (let z = -16; z <= P.winZ + 0.1; z += 1.5) bar(0.16, P.ceil, 0.085, P.winX, P.ceil / 2, z);
  for (const y of [0.12, 1.25, 2.4, 3.55, 4.7]) { bar(P.winX + 7, 0.07, 0.12, P.winX / 2 - 3.5, y, P.winZ); bar(0.12, 0.07, 30, P.winX, y, -2); }
  const bm = add(new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), winM, bars.length)); bars.forEach(([w, h, d, x, y, z], i) => bm.setMatrixAt(i, m4.makeScale(w, h, d).setPosition(x, y, z)));

  // колонны
  const colM = std(0xb5afac, 0.8); for (const [x, z] of [[-0.6, 9.2], [4.6, 8.6], [10.2, 8.6], [15.4, 8.6], [9.6, -5.6], [15.4, -5.6]]) { const c = add(shadowed(new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.46, P.ceil, 32), colM), false)); c.position.set(x, P.ceil / 2, z); const r = add(new THREE.Mesh(new THREE.CylinderGeometry(0.48, 0.48, 0.16, 32), steelV)); r.position.set(x, 0.08, z); }

  // ---------- деревья: листья — инстансы складных ромбов ----------
  const trees = [[-2.6, 7.9, 1.05], [2.2, 9.9, 1.0], [7.3, 9.6, 1.12], [12.6, 9.8, 1.0], [16.8, 3.4, 1.1], [16.6, -2.6, 1.0]], N = 430;
  const leafG = new THREE.BufferGeometry(); leafG.setAttribute('position', new THREE.Float32BufferAttribute([0, 0, 0, 0.1, 0.03, 0.17, 0, -0.012, 0.19, 0, 0, 0.4, -0.1, 0.03, 0.17], 3)); leafG.setIndex([0, 1, 2, 2, 1, 3, 0, 2, 4, 2, 3, 4]); leafG.computeVertexNormals();
  const leaves = add(new THREE.InstancedMesh(leafG, new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.55, side: THREE.DoubleSide }), trees.length * N)), rngL = mulberry32(12), q = new THREE.Quaternion(), e = new THREE.Euler(), col = new THREE.Color(); let li = 0;
  for (const [x, z, s] of trees) {
    const pot = add(shadowed(new THREE.Mesh(new THREE.CylinderGeometry(0.42 * s, 0.4 * s, 0.72 * s, 32), steelV))); pot.position.set(x, 0.36 * s, z);
    const soil = add(new THREE.Mesh(new THREE.CylinderGeometry(0.38 * s, 0.38 * s, 0.02, 24), std(0x3b2c22, 0.95))); soil.position.set(x, 0.725 * s, z);
    for (const [dx, tilt] of [[-0.05, 0.05], [0.06, -0.07]]) { const tr = add(new THREE.Mesh(new THREE.CylinderGeometry(0.03 * s, 0.05 * s, 1.7 * s, 8), std(0x7a5a3e, 0.85))); tr.position.set(x + dx, 1.5 * s, z); tr.rotation.z = tilt; }
    for (let i = 0; i < N; i++) {
      const low = i < N * 0.16, th = rngL() * TAU, ph = Math.acos(2 * rngL() - 1), r = 0.55 + 0.45 * Math.cbrt(rngL()), lump = 1 + 0.22 * Math.sin(th * 3 + x) * Math.sin(ph * 4);
      const p = low ? V(x + Math.cos(th) * 0.33 * s * r, 0.82 * s + rngL() * 0.16, z + Math.sin(th) * 0.33 * s * r) : V(x + Math.sin(ph) * Math.cos(th) * 0.92 * s * r * lump, 2.72 * s + Math.cos(ph) * 0.95 * s * r * lump, z + Math.sin(ph) * Math.sin(th) * 0.92 * s * r * lump);
      e.set(rngL.range(-0.4, 1.1), -th + Math.PI / 2 + rngL.range(-0.7, 0.7), rngL.range(-0.5, 0.5), 'YXZ'); q.setFromEuler(e);
      leaves.setMatrixAt(li, m4.compose(p, q, V(1, 1, 1).setScalar(s * rngL.range(0.62, 1.05)))); leaves.setColorAt(li++, col.setHSL(0.27 + rngL() * 0.05, 0.42 + rngL() * 0.16, (low ? 0.15 : 0.12) + 0.17 * rngL() * (0.5 + 0.5 * Math.cos(ph) + 0.25)));
    }
  }
  leaves.frustumCulled = false;

  // ---------- кресла ----------
  const seatM = std(0x2c3c5c, 0.7), legM = std(0xb8bec8, 0.35, 0.6), seatG = new RoundedBoxGeometry(0.54, 0.09, 0.5, 2, 0.035), backG = new RoundedBoxGeometry(0.54, 0.56, 0.08, 2, 0.035);
  const rows = [[0.9, 7.6, Math.PI, 4], [6.1, 7.2, Math.PI, 5], [11.3, 7.2, Math.PI, 5], [13.6, 0.6, -Math.PI / 2, 5], [13.6, -7.4, -Math.PI / 2, 4]], seats = [];
  for (const [x, z, ry, n] of rows) for (let i = 0; i < n; i++) seats.push(new THREE.Matrix4().makeRotationY(ry).setPosition(x + Math.cos(ry) * (i - (n - 1) / 2) * 0.6, 0, z - Math.sin(ry) * (i - (n - 1) / 2) * 0.6));
  const sm = add(new THREE.InstancedMesh(seatG, seatM, seats.length)), bk = add(new THREE.InstancedMesh(backG, seatM, seats.length)), lg = add(new THREE.InstancedMesh(new THREE.BoxGeometry(0.05, 0.4, 0.4), legM, seats.length)), t1 = new THREE.Matrix4();
  seats.forEach((m, i) => { sm.setMatrixAt(i, t1.copy(m).multiply(m4.makeTranslation(0, 0.43, 0))); bk.setMatrixAt(i, t1.copy(m).multiply(m4.makeRotationX(-0.16).setPosition(0, 0.76, -0.27))); lg.setMatrixAt(i, t1.copy(m).multiply(m4.makeTranslation(0, 0.2, 0))); });

  // ---------- карусель ----------
  const pts = []; for (let x = -7; x < P.turnX; x += 0.2) pts.push(V(x, P.beltY, 0));
  const arc = Math.PI * P.R, n = Math.round(arc / 0.12); for (let i = 0; i <= n; i++) { const a = (i / n) * Math.PI; pts.push(V(P.turnX + P.R * Math.sin(a), P.beltY, P.R - P.R * Math.cos(a))); }
  for (let x = P.turnX - 0.2; x > P.backX - 3; x -= 0.2) pts.push(V(x, P.beltY, 2 * P.R));
  const frames = makeFrames(pts), h = P.halfW, out = frames.filter((f) => f.p.x > (f.p.z < 1 ? -0.02 : P.backX - 0.02));
  const slat = slatTexture(), beltM = new THREE.MeshStandardMaterial({ map: slat, roughness: 0.5 });
  const belt = add(new THREE.Mesh(sweep(frames, [[-h, 0], [h, 0]], { uScale: 1.2 }), beltM)); belt.receiveShadow = true;
  const k = P.skirt, B = P.beltY;       // борт: внутренняя кромка, скруглённый верх, стальная юбка, утопленный тёмный цоколь
  const rim = (s) => [[h, -0.01], [h, 0.045], [h + 0.014, 0.064], [h + 0.034, 0.072], [h + k - 0.014, 0.066], [h + k, 0.046], [h + k, -0.1], [h + k + 0.012, -B + 0.13]].map(([x, y]) => [x * s, y]);
  const plinth = (s) => [[h + k - 0.03, -B + 0.14], [h + k - 0.03, -B]].map(([x, y]) => [x * s, y]);
  const side = (s) => { const a = rim(s), b = plinth(s); if (s < 0) { a.reverse(); b.reverse(); } return [sweep(out, a, { uScale: 1.6 }), sweep(out, b)]; };
  const [ro, po] = side(1), [ri, pi] = side(-1);
  const rimMesh = add(shadowed(new THREE.Mesh(mergeGeometries([ro, ri]), steelU))), plMesh = add(new THREE.Mesh(mergeGeometries([po, pi]), std(0x4b474a, 0.6, 0.2, { side: THREE.DoubleSide }))); void rimMesh; void plMesh;

  // ---------- портал: светлый блок со скруглёнными углами, в нём проём; обратная ветка уходит мимо него в дальнюю стену ----------
  const top = B + P.openH, zA = -1.5, zB = 1.34, bH = 2.3, cr = 0.42;
  const shape = new THREE.Shape(); shape.moveTo(zA, -0.15); shape.lineTo(zB, -0.15); shape.lineTo(zB, bH - cr); shape.absarc(zB - cr, bH - cr, cr, 0, Math.PI / 2, false); shape.lineTo(zA + cr, bH); shape.absarc(zA + cr, bH - cr, cr, Math.PI / 2, Math.PI, false); shape.lineTo(zA, -0.15);
  const hw = P.openW / 2 + 0.035, holeAt = (z) => { const h = new THREE.Path(); h.moveTo(z - hw, 0.02); h.lineTo(z - hw, top + 0.035); h.lineTo(z + hw, top + 0.035); h.lineTo(z + hw, 0.02); h.lineTo(z - hw, 0.02); return h; };      // края проёма прячутся под стальной рамкой
  shape.holes.push(holeAt(0));
  const R0 = 0.05, blk = add(shadowed(new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth: -P.backX - R0, bevelEnabled: true, bevelThickness: R0, bevelSize: R0, bevelOffset: -R0, bevelSegments: 6, curveSegments: 18 }).rotateY(-Math.PI / 2), wallM))); blk.position.x = -R0;
  const ws = new THREE.Shape(); ws.moveTo(-22, 0); ws.lineTo(P.winZ + 0.2, 0); ws.lineTo(P.winZ + 0.2, P.ceil); ws.lineTo(-22, P.ceil); ws.lineTo(-22, 0); ws.holes.push(holeAt(0), holeAt(2 * P.R));
  const back = add(new THREE.Mesh(new THREE.ShapeGeometry(ws).rotateY(-Math.PI / 2), std(0xb9bac2, 0.8, 0, { side: THREE.DoubleSide }))); back.position.x = P.backX; back.receiveShadow = true;
  for (const [x, z] of [[0, 0], [P.backX, 2 * P.R]]) {      // рамки проёмов: шлифованная сталь, стойки до пола
    const FT = 0.1, FD = 0.16, FX = x + 0.03;
    for (const s of [-1, 1]) { const b = add(shadowed(new THREE.Mesh(new RoundedBoxGeometry(FD, top, FT, 3, 0.008), steelV))); b.position.set(FX, top / 2, z + s * (P.openW / 2 + FT / 2)); }
    const bw = P.openW / 2 + FT - 0.006, bh = FT - 0.006, br = 0.062, bs = new THREE.Shape(); bs.moveTo(-bw, 0.006); bs.lineTo(bw, 0.006); bs.lineTo(bw, bh - br); bs.absarc(bw - br, bh - br, br, 0, Math.PI / 2, false); bs.lineTo(-bw + br, bh); bs.absarc(-bw + br, bh - br, br, Math.PI / 2, Math.PI, false); bs.lineTo(-bw, 0.006);
    const bt = brushU.clone(); bt.repeat.set(0.8, 5); const bmat = steelV.clone(); bmat.map = bt;
    const beam = add(shadowed(new THREE.Mesh(new THREE.ExtrudeGeometry(bs, { depth: FD - 0.012, bevelEnabled: true, bevelThickness: 0.006, bevelSize: 0.006, bevelSegments: 3, curveSegments: 10 }).rotateY(-Math.PI / 2), bmat))); beam.position.set(FX + FD / 2 - 0.006, top, z);
  }
  // тоннели за проёмами: внутри всегда темно
  const darkM = new THREE.MeshBasicMaterial({ color: 0x07080b, side: THREE.BackSide, fog: false }), tunnelMat = std(0x565c68, 0.85, 0, { side: THREE.BackSide }), none = new THREE.MeshBasicMaterial({ visible: false });
  for (const [x, z] of [[0, 0], [P.backX, 2 * P.R]]) { const tn = add(new THREE.Mesh(new THREE.BoxGeometry(6.4, 1.3, P.openW + 0.05), x === 0 ? [none, darkM, tunnelMat, tunnelMat, tunnelMat, tunnelMat] : [none, darkM, darkM, darkM, darkM, darkM])); tn.position.set(x - 0.045 - 3.2, top + 0.02 - 0.65, z); }
  void tex;
  return { group, frames, belt: slat, beltMat: beltM, tunnelMat, sZero: 7 };      // sZero — путь до плоскости стены (x = 0)
}
