// Авиационный багажный контейнер со скошенным нижним углом (форма LD3) и опускающейся шторкой.
// Начало — центр основания; открытая сторона смотрит в −X, скошенный угол — внизу со стороны +Z.
import * as THREE from 'three';
import { clamp, lerp } from 'kit/util.js';
import { shadowed, std } from '/shared/props.js';

export const BOX = { d: 1.56, h: 1.64, z0: -1.0, zb: 0.56, z1: 1.0, ys: 0.48, base: 0.07, wall: 0.03 };
const V = (x, y, z) => new THREE.Vector3(x, y, z);
/** Правая граница профиля на высоте y (со скосом). */
const right = (y) => (y >= BOX.ys ? BOX.z1 : lerp(BOX.zb, BOX.z1, clamp(y / BOX.ys)));

function clothTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 512; const g = c.getContext('2d');
  g.fillStyle = '#2f6fa8'; g.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 128; i++) { g.fillStyle = i % 2 ? 'rgba(255,255,255,0.025)' : 'rgba(0,0,0,0.035)'; g.fillRect(i * 4, 0, 2, 512); g.fillRect(0, i * 4, 512, 2); }
  for (const p of [64, 320]) { g.fillStyle = '#e8ebef'; g.fillRect(p, 0, 26, 512); g.fillStyle = 'rgba(60,70,90,0.35)'; g.fillRect(p + 4, 0, 2, 512); g.fillRect(p + 20, 0, 2, 512); }      // вертикальные ремни
  g.fillStyle = '#e8ebef'; g.fillRect(0, 170, 512, 24); g.fillStyle = 'rgba(60,70,90,0.35)'; g.fillRect(0, 174, 512, 2); g.fillRect(0, 188, 512, 2);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; return t;
}
let _mats = null;
const mats = () => (_mats ??= {
  alu: std(0xd3d8de, 0.38, 0.55), edge: std(0xf0f2f5, 0.3, 0.6), inner: new THREE.MeshLambertMaterial({ color: 0xaab2bc, side: THREE.DoubleSide }), base: std(0x8a929d, 0.45, 0.6),
  cloth: new THREE.MeshLambertMaterial({ map: clothTexture(), side: THREE.DoubleSide }), roll: new THREE.MeshLambertMaterial({ color: 0x2f6fa8 }),
});

export function makeContainer() {
  const M = mats(), B = BOX, g = new THREE.Group(), prof = [[B.z0, 0], [B.zb, 0], [B.z1, B.ys], [B.z1, B.h], [B.z0, B.h]];
  const put = (geo, m, p = null) => { const o = shadowed(new THREE.Mesh(geo, m)); if (p) o.position.copy(p); g.add(o); return o; };
  // стенки: профиль, вытянутый по глубине; снаружи — рифление
  const inset = [[B.z0 + B.wall, B.base], [B.zb + 0.005, B.base], [B.z1 - B.wall, B.ys + 0.01], [B.z1 - B.wall, B.h - B.wall], [B.z0 + B.wall, B.h - B.wall]];
  const sh = new THREE.Shape(prof.map(([z, y]) => new THREE.Vector2(z, y))), hole = new THREE.Path(inset.map(([z, y]) => new THREE.Vector2(z, y)).reverse()); sh.holes.push(hole);
  const tube = put(new THREE.ExtrudeGeometry(sh, { depth: B.d, bevelEnabled: false }).rotateY(-Math.PI / 2), M.alu); tube.position.x = B.d / 2;      // плоскость фигуры (z, y), вытяжка → −X
  const back = new THREE.Shape(inset.map(([z, y]) => new THREE.Vector2(z, y))); put(new THREE.ShapeGeometry(back).rotateY(-Math.PI / 2), M.inner, V(B.d / 2 - 0.03, 0, 0));
  const backOut = put(new THREE.ShapeGeometry(new THREE.Shape(prof.map(([z, y]) => new THREE.Vector2(z, y)))).rotateY(Math.PI / 2), M.alu, V(B.d / 2 + 0.001, 0, 0)); backOut.scale.z = -1; backOut.material = M.inner;
  put(new THREE.BoxGeometry(B.d + 0.03, B.base - 0.006, B.zb - B.z0 + 0.03), M.base, V(0, B.base / 2 - 0.003, (B.z0 + B.zb) / 2));
  // рёбра каркаса
  const bar = (a, b, w) => { const o = put(new THREE.BoxGeometry(w, w, a.distanceTo(b) + w), M.edge); o.position.copy(a).lerp(b, 0.5); o.lookAt(b); };
  prof.forEach(([z, y], i) => { const [z2, y2] = prof[(i + 1) % prof.length]; for (const x of [-B.d / 2, B.d / 2]) bar(V(x, y, z), V(x, y2, z2), 0.05); bar(V(-B.d / 2, y, z), V(B.d / 2, y, z), 0.05); });
  for (let i = 1; i < 5; i++) { const x = -B.d / 2 + (i * B.d) / 5; put(new THREE.BoxGeometry(0.05, B.h - B.ys - 0.1, 0.022), M.alu, V(x, (B.h + B.ys) / 2, B.z1 + 0.008)); put(new THREE.BoxGeometry(0.05, B.h - 0.1, 0.022), M.alu, V(x, B.h / 2, B.z0 - 0.008)); put(new THREE.BoxGeometry(0.05, 0.022, 1.9), M.alu, V(x, B.h + 0.008, 0)); }

  // невидимая «крышка» чуть больше крыши: тень без светлых точек вдоль внутренних рёбер
  { const lid = new THREE.Mesh(new THREE.BoxGeometry(B.d + 0.08, 0.16, B.z1 - B.z0 + 0.08), new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false })); lid.position.set(0, B.h + 0.1, 0); lid.castShadow = true; g.add(lid); }

  // ---------- шторка ----------
  const NX = 22, NY = 18, top = B.h - 0.05, bot = B.base + 0.02, xC = -B.d / 2 - 0.012, geo = new THREE.BufferGeometry(), pos = new Float32Array((NX + 1) * (NY + 1) * 3), uv = new Float32Array((NX + 1) * (NY + 1) * 2), idx = [];
  for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) { const a = j * (NX + 1) + i, b = a + NX + 1; idx.push(a, b, a + 1, a + 1, b, b + 1); }
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.setIndex(idx);
  const cloth = put(geo, M.cloth); cloth.frustumCulled = false;
  const roll = put(new THREE.CylinderGeometry(1, 1, B.z1 - B.z0 - 0.1, 20).rotateX(Math.PI / 2), M.roll, V(xC - 0.03, top - 0.02, 0)), batten = put(new THREE.BoxGeometry(0.035, 0.05, 1), M.edge);
  /** k: 0 — скатана под крышей, 1 — закрыта; wave — рябь ткани (м); t — фаза. */
  g.userData.curtain = (k, wave = 0, t = 0) => {
    const yb = lerp(top - 0.06, bot, k);
    for (let j = 0; j <= NY; j++) for (let i = 0; i <= NX; i++) {
      const f = j / NY, y = lerp(top, yb, f), zL = B.z0 + 0.03, zR = right(y) - 0.03, z = lerp(zL, zR, i / NX), n = (j * (NX + 1) + i) * 3, free = Math.sin(Math.PI * Math.min(1, f * 0.9 + 0.05));
      pos[n] = xC - 0.006 - Math.abs(wave) * 0.4 - wave * free * (0.6 * Math.sin(z * 5.5 + t * 9 + f * 3) + 0.4 * Math.sin(z * 11 - t * 13)) - 0.006 * Math.sin(z * 24) * k; pos[n + 1] = y; pos[n + 2] = z;
      const u = (j * (NX + 1) + i) * 2; uv[u] = (z + 1) * 0.95; uv[u + 1] = (y - yb) * 0.95;
    }
    geo.attributes.position.needsUpdate = geo.attributes.uv.needsUpdate = true; geo.computeVertexNormals();
    const r = lerp(0.075, 0.035, k); roll.scale.set(r, r, 1); roll.rotation.z = k * 14;
    const zR = right(yb) - 0.03, zL = B.z0 + 0.03; batten.position.set(xC - 0.012 - Math.abs(wave) * 0.4, yb, (zL + zR) / 2); batten.scale.z = zR - zL;
  };
  g.userData.curtain(0);
  return g;
}
