// Платформа-погрузчик: шасси, ножничный подъёмник, рабочий стол с роликами. Ось X — ширина, Z — длина (самолёт в −Z).
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { shared, std, shadowed, makeGlow } from '/shared/props.js';

export const DECK = { x: 1.28, z0: 2.08, z1: 7.55, roller: 0.036 };
export function makeLoader() {
  const { mat, tex } = shared(), g = new THREE.Group(), D = DECK, L = D.z1 - D.z0, zc = (D.z0 + D.z1) / 2, body = std(0xe9ecef, 0.4, 0.1), teal = std(0x1c8fa8, 0.42), dark = std(0x2c333f, 0.55, 0.3), steel = std(0xb7c0ca, 0.32, 0.8);
  const put = (p, geo, m, x, y, z) => { const o = shadowed(new THREE.Mesh(geo, m)); o.position.set(x, y, z); p.add(o); return o; };
  const rb = (w, h, d, r = 0.04) => new RoundedBoxGeometry(w, h, d, 3, r);
  // шасси
  put(g, rb(2.1, 0.3, L - 0.9), body, 0, 0.5, zc + 0.25); put(g, rb(2.14, 0.1, L - 0.86, 0.02), teal, 0, 0.42, zc + 0.25);
  for (const x of [-1.2, 1.2]) for (const z of [D.z0 + 1.35, D.z1 - 0.9]) { put(g, new THREE.CylinderGeometry(0.36, 0.36, 0.3, 28).rotateZ(Math.PI / 2), mat.rubber, x, 0.36, z); put(g, new THREE.CylinderGeometry(0.18, 0.18, 0.32, 20).rotateZ(Math.PI / 2), steel, x, 0.36, z); }
  // стол
  const deck = new THREE.Group(); g.add(deck);
  put(deck, rb(2 * D.x + 0.16, 0.2, L, 0.03), dark, 0, -0.13, zc);
  for (const s of [-1, 1]) {
    put(deck, rb(0.1, 0.16, L, 0.03), body, s * (D.x + 0.05), 0.02, zc);
    const ht = tex.hazard.clone(); ht.repeat.set(L / 0.5, 0.35); const hz = new THREE.Mesh(new THREE.PlaneGeometry(L - 0.06, 0.1), new THREE.MeshStandardMaterial({ map: ht, roughness: 0.5 })); hz.position.set(s * (D.x + 0.103), 0.02, zc); hz.rotation.y = (s * Math.PI) / 2; deck.add(hz);
  }
  const nR = 34, rollers = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.045, 0.045, 1.16, 12).rotateZ(Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0xcfd6de, roughness: 0.28, metalness: 0.8 }), nR * 2), m4 = new THREE.Matrix4();
  for (let i = 0; i < nR; i++) for (let k = 0; k < 2; k++) rollers.setMatrixAt(i * 2 + k, m4.makeTranslation((k - 0.5) * 1.22, -0.012, D.z0 + 0.09 + (i * (L - 0.18)) / (nR - 1)));
  rollers.receiveShadow = true; deck.add(rollers);
  // пульт с маячком и поручни у задней кромки
  const post = put(deck, rb(0.34, 0.95, 0.3, 0.05), teal, D.x + 0.34, 0.35, D.z1 - 0.45); void post; put(deck, rb(0.36, 0.06, 0.4, 0.02), dark, D.x + 0.34, 0.85, D.z1 - 0.45).rotation.x = 0.35;
  put(deck, rb(0.6, 0.06, 1.3, 0.02), dark, D.x + 0.4, -0.1, D.z1 - 0.7);
  for (const z of [D.z1 - 0.08, D.z1 - 1.3]) put(deck, new THREE.CylinderGeometry(0.022, 0.022, 1.0, 10), steel, D.x + 0.66, 0.4, z); put(deck, new THREE.CylinderGeometry(0.022, 0.022, 1.24, 10).rotateX(Math.PI / 2), steel, D.x + 0.66, 0.9, D.z1 - 0.69); put(deck, new THREE.CylinderGeometry(0.018, 0.018, 1.24, 10).rotateX(Math.PI / 2), steel, D.x + 0.66, 0.5, D.z1 - 0.69);
  const bm = new THREE.MeshStandardMaterial({ color: 0xff8a1f, emissive: 0xff7a10, emissiveIntensity: 1, roughness: 0.3 }); put(deck, new THREE.CapsuleGeometry(0.05, 0.05, 6, 14), bm, D.x + 0.34, 0.98, D.z1 - 0.45);
  const glow = makeGlow(0xff9a3a, 0.8, 0.5); glow.position.set(D.x + 0.34, 0.99, D.z1 - 0.45); deck.add(glow);
  // ножницы
  const LA = 2.95, arms = []; for (const x of [-0.82, 0.82]) for (const s of [-1, 1]) for (const c of [-1, 1]) arms.push({ m: put(g, rb(0.09, 0.15, LA, 0.03), s > 0 ? body : teal, x + s * 0.05, 1, zc + 0.25 + c * 1.02), s });
  const pins = [-1, 1].map((c) => ({ m: put(g, new THREE.CylinderGeometry(0.06, 0.06, 1.9, 14).rotateZ(Math.PI / 2), steel, 0, 1, zc + 0.25 + c * 1.02) }));
  /** h — высота верха роликов над землёй. */
  const set = (h, t = 0) => {
    deck.position.y = h - D.roller; const y0 = 0.64, y1 = Math.max(y0 + 0.05, h - 0.28), a = Math.asin(Math.min(0.95, (y1 - y0) / LA));
    for (const { m, s } of arms) { m.position.y = (y0 + y1) / 2; m.rotation.x = s * a; } for (const p of pins) p.m.position.y = (y0 + y1) / 2;
    const b = Math.pow(Math.max(0, Math.sin(t * 4.2)), 3); bm.emissiveIntensity = 0.5 + 2.2 * b; glow.material.opacity = 0.15 + 0.6 * b;
  };
  /** Ролики крутятся — сдвиг d метров (видно по блику, метка не нужна). */
  set(1);
  return { group: g, set, deck };
}
