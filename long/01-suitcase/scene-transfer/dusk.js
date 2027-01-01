// Общее для уличных кусков: сумеречное небо, перрон, огни поля, самолёт с тёплым люком.
import * as THREE from 'three';
import { makeJet, makeSky, skyEnvironment, makeApron, groundLine, makeSkyline } from 'kit/airfield.js';
import { makeGlow } from '/shared/props.js';
import { mulberry32 } from 'kit/util.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
export const DUSK = { fog: 0x54608c, far: 260, near: 30, hemiSky: 0xa9c4f5, hemiGround: 0x6a6674, hemi: 1.7, key: 0xffb27c, keyI: 2.3, env: 0.6, sun: V(-0.78, 0.3, 0.55) };
let _sky = null;
export function duskSky(renderer) {
  if (_sky) return _sky;
  const sky = makeSky({ stops: [[0, 0x14265c], [0.42, 0x2f4690], [0.68, 0x6f66a6], [0.86, 0xd98a86], [1, 0xffb070]], glow: { dir: V(-0.3, 0.05, -1), color: 0xffc27a, size: 6, power: 0.55 } });
  return (_sky = { sky, env: skyEnvironment(renderer, sky, 0x4a4358) });
}
/** Перрон с самолётом и огнями. Возвращает { group, jet, sky, update(t, camera) }. */
export function buildField({ renderer, skyline = true, detail = true, holdLight = 26 }) {
  const { sky: s0, env } = duskSky(renderer), g = new THREE.Group(), sky = s0.clone(); sky.renderOrder = 6; g.add(sky);
  const apron = makeApron({ tint: 0xc9d2e6 }); apron.renderOrder = 4; g.add(apron);
  for (const [a, b, w, c] of [[V(-70, 0, 0), V(70, 0, 0), 0.22, 0xd8a01c], [V(-60, 0, 7.6), V(60, 0, 7.6), 0.16, 0xd8a01c], [V(-2.4, 0, 3), V(-2.4, 0, 46), 0.13, 0xd9dcea], [V(2.4, 0, 3), V(2.4, 0, 46), 0.13, 0xd9dcea]]) g.add(groundLine(a, b, w, c));
  const jet = makeJet({ hatch: { w: 2.7, y0: 2.72, y1: 4.5 }, holdLight, holdLightColor: 0xffc98a, detail }); g.add(jet.group);
  const spill = new THREE.Sprite(new THREE.SpriteMaterial({ map: makeGlow(0xffb766, 1, 1).material.map, color: 0xffb766, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false })); spill.scale.set(6.5, 4.6, 1); spill.position.set(0, 3.5, 2.95); g.add(spill);
  if (skyline) { const l = makeSkyline({ body: 0x4d5178, glassColor: 0x2b3560, lit: 0.6, litColor: 0xffc27a, tower: true }); l.position.set(18, 0, -95); g.add(l); }
  // огни поля: синие и тёплые точки
  const r = mulberry32(8), blue = [], warm = [];
  for (let i = 0; i < 26; i++) { blue.push(V(-90 + i * 7.5, 0.35, -34)); blue.push(V(-90 + i * 7.5, 0.35, -44)); } for (let i = 0; i < 16; i++) warm.push(V(-110 + i * 15 + r() * 4, 7 + r() * 5, -80 - r() * 10));
  const pts = (list, color, size) => { const p = new THREE.Points(new THREE.BufferGeometry().setFromPoints(list), new THREE.PointsMaterial({ map: spill.material.map, color, size, transparent: true, opacity: 0.95, blending: THREE.AdditiveBlending, depthWrite: false, fog: false, toneMapped: false })); g.add(p); return p; };
  pts(blue, 0x6fa4ff, 1.5); pts(warm, 0xffc98a, 5);
  return { group: g, jet, sky, env, spill };
}
/** Свет сумерек; возвращает функцию расстановки по цели. */
export function duskLights(scene, ext = 12) {
  const D = DUSK, hemi = new THREE.HemisphereLight(D.hemiSky, D.hemiGround, D.hemi), key = new THREE.DirectionalLight(D.key, D.keyI);
  key.castShadow = true; key.shadow.mapSize.set(1536, 1536); key.shadow.bias = -0.0004; key.shadow.normalBias = 0.025;
  const c = key.shadow.camera; Object.assign(c, { left: -ext, right: ext, top: ext, bottom: -ext, near: 1, far: 90 }); scene.add(hemi, key, key.target);
  return { hemi, key, aim: (p) => { key.target.position.copy(p); key.position.copy(p).addScaledVector(D.sun.clone().normalize(), 45); } };
}
