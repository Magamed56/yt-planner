// Робот-кран (стакер): тележка на рельсе, мачта, каретка с телескопическими вилами и фарой.
// Начало координат каретки — там, где стоит центр дна сумки; +X — от мачты, вилы выезжают по Z.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { RACK, TOP, withCells } from './cells.js';
import { std, makeGlow } from 'shared/props.js';
import { Boxes } from './rack.js';

export const STROKE = RACK.face + RACK.depth / 2;          // ход вил: от оси прохода до середины ячейки
export const MAST_X = -0.84;

export function makeCrane(U, { shadows = true } = {}) {
  const g = new THREE.Group(), car = new THREE.Group(); g.add(car);
  const M = {
    mast: withCells(std(0x8296b4, 0.45, 0.1), U), dark: withCells(std(0x2b3750, 0.5, 0.2), U), teal: withCells(std(0x1c9ab4, 0.42), U),
    steel: withCells(std(0x9aa8bc, 0.4, 0.2), U), fork: withCells(std(0xe3e8ee, 0.35, 0.2), U), rubber: withCells(std(0x1c1e23, 0.7), U), amber: withCells(std(0xe88f2a, 0.45), U),
  };
  const rb = (parent, w, h, d, m, x, y, z, r = 0.015) => { const b = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 2, Math.min(r, w / 2.2, h / 2.2, d / 2.2)), m); b.position.set(x, y, z); b.castShadow = shadows; b.receiveShadow = true; parent.add(b); return b; };
  // тележка
  rb(g, 2.3, 0.2, 0.34, M.dark, MAST_X + 0.55, 0.24, 0, 0.03);
  rb(g, 0.55, 0.42, 0.42, M.teal, MAST_X - 0.42, 0.5, 0, 0.05);
  rb(g, 0.36, 0.9, 0.34, M.dark, MAST_X - 0.32, 1.1, 0, 0.03);
  const wheels = [];
  for (const x of [MAST_X - 0.35, MAST_X + 1.5]) { const w = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.07, 20).rotateX(Math.PI / 2), M.rubber); w.position.set(x, 0.2, 0.19); g.add(w); wheels.push(w); }
  // мачта: две стойки, между ними перекладины — по ним видно, как едет каретка
  for (const z of [-0.13, 0.13]) rb(g, 0.16, TOP + 0.3, 0.07, M.mast, MAST_X, (TOP + 0.3) / 2 + 0.3, z, 0.012);
  const rungs = new Boxes(M.steel); for (let y = 0.7; y < TOP + 0.5; y += 0.32) rungs.add(0.05, 0.035, 0.2, MAST_X, y, 0); rungs.build(g);
  rb(g, 0.5, 0.16, 0.4, M.teal, MAST_X, TOP + 0.5, 0, 0.03);
  // каретка
  rb(car, 0.3, 0.72, 0.46, M.teal, MAST_X + 0.0, 0.2, 0, 0.04);
  rb(car, 0.05, 0.74, 0.56, M.dark, -0.645, 0.2, 0, 0.02);
  for (const z of [-0.33, 0.33]) rb(car, 1.25, 0.07, 0.05, M.dark, -0.02, -0.145, z);
  rb(car, 0.05, 0.16, 0.7, M.teal, 0.6, -0.1, 0, 0.02);
  for (const x of [-0.14, 0.14]) rb(car, 0.13, 0.045, 0.84, M.dark, x, -0.088, 0, 0.01);
  const mids = [], tops = [];
  for (const x of [-0.14, 0.14]) { mids.push(rb(car, 0.1, 0.017, 0.66, M.steel, x, -0.027, 0, 0.005)); tops.push(rb(car, 0.1, 0.017, 0.7, M.fork, x, -0.0085, 0, 0.005)); }
  // стрела с фарой над сумкой
  rb(car, 0.95, 0.055, 0.09, M.dark, -0.2, 0.6, 0, 0.02);
  const bulb = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.016, 0.05), new THREE.MeshBasicMaterial({ color: 0xfff3d8, toneMapped: false })); bulb.position.set(-0.12, 0.566, 0); car.add(bulb);
  const glow = makeGlow(0xffe2ae, 1.5, 0.5); glow.position.set(-0.1, 0.55, 0); car.add(glow);
  const led = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.05, 0.3), new THREE.MeshBasicMaterial({ color: 0x6fe3ff, toneMapped: false })); led.position.set(-0.613, 0.42, 0); car.add(led);
  const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.045, 12, 8), new THREE.MeshBasicMaterial({ color: 0xffb347, toneMapped: false })); beacon.position.set(MAST_X, 0.62, 0); car.add(beacon);

  /** x — центр каретки вдоль прохода, y — высота опоры ячейки, e — вылет вил (−1 дальняя сторона … +1 ближняя), h — подъём вил. */
  const state = { x: 0, y: 0, e: 0, h: 0 };
  function pose({ x, y, e = 0, h = -0.02, light = 1, side = e < 0 ? -1 : 1 }) {
    Object.assign(state, { x, y, e, h });
    g.position.x = x; car.position.y = y + h;
    for (const t of tops) t.position.z = e * STROKE;
    for (const m of mids) m.position.z = e * STROKE / 2;
    for (const w of wheels) w.rotation.z = -x / 0.12;
    bulb.material.color.setRGB(1.0, 0.93, 0.8).multiplyScalar(0.35 + 0.75 * light); glow.material.opacity = 0.45 * light;
    void side;
  }
  return { group: g, car, pose, state, led, glow, lightPos: (out) => out.set(state.x - 0.05, state.y + 0.5, 0) };
}
