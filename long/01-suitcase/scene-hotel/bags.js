// Чужие сумки для стеллажа и лент: тысячи штук через InstancedMesh.
// Геометрия каждого типа собирается в один меш с цветами вершин (тёмные детали темнее цвета корпуса), в двух уровнях
// подробности: hi — вблизи (рёбра, колёса, ручки), lo — вдали. Система координат — как в props.js: +X к ручке, низ в y = 0.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { roundedRectShape, COLORS } from 'shared/props.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

/** Подготовить деталь к слиянию: сдвиг, цвет вершин, без uv. */
function part(geo, shade, [x, y, z] = [0, 0, 0]) {
  const g = geo.index ? geo.toNonIndexed() : geo.clone();
  for (const k of Object.keys(g.attributes)) if (k !== 'position' && k !== 'normal') g.deleteAttribute(k);
  g.translate(x, y, z);
  const n = g.attributes.position.count, c = new Float32Array(n * 3), s = Array.isArray(shade) ? shade : [shade, shade, shade];
  for (let i = 0; i < n; i++) c.set(s, i * 3);
  g.setAttribute('color', new THREE.BufferAttribute(c, 3));
  return g;
}
const fuse = (list) => mergeVertices(mergeGeometries(list), 1e-4);
const box = (w, h, d) => new THREE.BoxGeometry(w, h, d);
const rbox = (w, h, d, s, r) => new RoundedBoxGeometry(w, h, d, s, r);

const DARK = 0.08, MID = 0.5, CHROME = [0.9, 0.95, 1.05];

function suitcase(hi) {
  const L = 0.66, W = 0.44, T = 0.26, R = 0.07, p = [];
  p.push(part(rbox(L, T, W, hi ? 4 : 2, R), 1, [0, T / 2, 0]));
  const n = 7, step = (L - 2 * R - 0.06) / (n - 1);
  for (let i = 0; i < n; i++) p.push(part(hi ? rbox(step * 0.62, 0.014, W - 2 * R + 0.01, 1, 0.004) : box(step * 0.6, 0.012, W - 2 * R), hi ? 1.04 : 1.1, [(i - (n - 1) / 2) * step, T + 0.001, 0]));
  p.push(part(hi ? new THREE.ExtrudeGeometry(roundedRectShape(L + 0.007, W + 0.007, R), { depth: 0.018, bevelEnabled: false, curveSegments: 5 }).rotateX(-Math.PI / 2).translate(0, -0.009, 0) : rbox(L + 0.006, 0.02, W + 0.006, 1, 0.009), DARK, [0, T / 2, 0]));
  for (const y of [0.055, T - 0.055]) for (const z of [-0.158, 0.158]) {
    p.push(part(box(0.05, 0.056, 0.06), DARK, [-L / 2 - 0.002, y, z]));
    p.push(part(new THREE.CylinderGeometry(0.03, 0.03, 0.042, hi ? 14 : 7).rotateX(Math.PI / 2), 0.08, [-L / 2 - 0.04, y, z]));
  }
  p.push(part(rbox(0.03, 0.034, 0.22, 1, 0.01), DARK, [L / 2 - 0.01, T - 0.032, 0]));
  for (const z of [-0.08, 0.08]) p.push(part(new THREE.CylinderGeometry(0.009, 0.009, 0.06, 6).rotateZ(Math.PI / 2), CHROME, [L / 2 + 0.02, T - 0.03, z]));
  p.push(part(rbox(0.03, 0.028, 0.22, 1, 0.01), DARK, [L / 2 + 0.05, T - 0.03, 0]));
  if (hi) for (const s of [-1, 1]) p.push(part(new THREE.TorusGeometry(0.055, 0.009, 6, 14, Math.PI).rotateX(s * Math.PI / 2).scale(1, 1, 0.5), DARK, [0, T / 2 + 0.03, s * (W / 2 - 0.002)]));
  return fuse(p);
}
function soft(hi) {                                         // тканевый чемодан: карман, канты, боковая ручка
  const L = 0.62, W = 0.42, T = 0.25, p = [];
  p.push(part(rbox(L, T, W, hi ? 3 : 2, 0.045), 0.95, [0, T / 2, 0]));
  p.push(part(rbox(L * 0.62, 0.05, W * 0.8, hi ? 3 : 1, 0.02), 0.8, [-L * 0.1, T + 0.005, 0]));
  p.push(part(rbox(L * 0.2, 0.035, W * 0.8, 1, 0.014), 0.72, [L * 0.35, T, 0]));
  p.push(part(rbox(L + 0.008, 0.012, W + 0.008, 1, 0.005), MID * 0.5, [0, T * 0.28, 0]));
  p.push(part(rbox(L + 0.008, 0.012, W + 0.008, 1, 0.005), MID * 0.5, [0, T * 0.74, 0]));
  for (const z of [-0.14, 0.14]) p.push(part(new THREE.CylinderGeometry(0.03, 0.03, 0.05, hi ? 14 : 7).rotateX(Math.PI / 2), 0.08, [-L / 2 - 0.02, 0.05, z]));
  p.push(part(rbox(0.05, 0.03, 0.16, 1, 0.01), DARK, [L / 2 + 0.01, T * 0.55, 0]));
  for (const s of [-1, 1]) p.push(part(rbox(0.17, 0.028, 0.03, 1, 0.01), DARK, [0, T * 0.52, s * (W / 2 + 0.004)]));
  return fuse(p);
}
function duffel(hi) {
  const r = 0.155, len = 0.4, p = [];
  p.push(part(new THREE.CapsuleGeometry(r, len, hi ? 7 : 3, hi ? 20 : 10).rotateZ(Math.PI / 2).scale(1, 0.84, 1), 1, [0, r * 0.84, 0]));
  for (const x of [-0.14, 0.14]) p.push(part(new THREE.TorusGeometry(r * 0.985, 0.014, 5, hi ? 22 : 10).rotateY(Math.PI / 2).scale(1, 0.84, 1), 0.35, [x, r * 0.84, 0]));
  for (const s of [-1, 1]) p.push(part(new THREE.TorusGeometry(0.1, 0.011, 5, hi ? 14 : 7, Math.PI).scale(1, 0.55, 1).rotateX(s * 0.6), 0.35, [0, r * 1.56, s * 0.05]));
  return fuse(p);
}
function backpack(hi) {
  const L = 0.52, W = 0.35, T = 0.2, p = [];
  p.push(part(rbox(L, T, W, hi ? 4 : 2, T * 0.42), 1, [0, T / 2, 0]));
  p.push(part(rbox(L * 0.5, T * 0.5, W * 0.72, hi ? 3 : 1, T * 0.2), 0.6, [-L * 0.14, T * 0.86, 0]));
  p.push(part(new THREE.TorusGeometry(0.038, 0.009, 5, 10, Math.PI).rotateZ(-Math.PI / 2), 0.4, [L / 2 - 0.01, T / 2, 0]));
  return fuse(p);
}
function carton(hi) {
  const L = 0.5, W = 0.38, T = 0.29, p = [];
  p.push(part(rbox(L, T, W, 1, 0.01), 1, [0, T / 2, 0]));
  p.push(part(box(L + 0.006, T + 0.006, 0.06), [1.5, 1.5, 1.45], [0, T / 2, 0]));
  return fuse(p);
}
export const KINDS = { suitcase, soft, duffel, backpack, carton };
const BOX_COLOR = 0x8d6b4a;
/** Цвета корпуса: те же приглушённые, что в первой главе, — ни одного жёлтого. */
export function bagLook(rng) {
  const kind = rng.pick(['suitcase', 'suitcase', 'suitcase', 'soft', 'soft', 'duffel', 'backpack', 'carton']);
  return { kind, color: kind === 'carton' ? BOX_COLOR : rng.pick(COLORS.bags), scale: rng.range(0.88, 1.06) };
}

/** Рой сумок: begin() → add(matrix, look, near) … → end(). Сколько добавили, столько и рисуется. */
export class BagSwarm {
  constructor(material, { maxHi = 420, maxLo = 2600, cast = true } = {}) {
    this.group = new THREE.Group();
    this.mesh = {};
    for (const k of Object.keys(KINDS)) for (const d of ['hi', 'lo']) {
      const geo = KINDS[k](d === 'hi'), max = d === 'hi' ? maxHi : maxLo;
      const m = new THREE.InstancedMesh(geo, material, max);
      m.setColorAt(0, new THREE.Color(1, 1, 1));
      m.castShadow = cast && d === 'hi'; m.receiveShadow = true; m.frustumCulled = false; m.count = 0; m.renderOrder = d === 'hi' ? -3 : -2;      // сначала ближнее: меньше лишних пикселей
      this.mesh[k + d] = m; this.group.add(m);
    }
    this.tmp = new THREE.Color();
    this.cache = new Map();
  }
  begin() { for (const k in this.mesh) this.mesh[k].count = 0; this.n = 0; }
  add(matrix, look, near) {
    const m = this.mesh[look.kind + (near ? 'hi' : 'lo')];
    if (m.count >= m.instanceMatrix.count) return;
    m.setMatrixAt(m.count, matrix);
    let c = this.cache.get(look.color);
    if (!c) { c = new THREE.Color(look.color).multiplyScalar(0.85); this.cache.set(look.color, c); }
    m.setColorAt(m.count, c);
    m.count++; this.n++;
  }
  end() { for (const k in this.mesh) { const m = this.mesh[k]; m.visible = m.count > 0; if (m.visible) { m.instanceMatrix.needsUpdate = true; m.instanceColor.needsUpdate = true; } } }
}
void V;
