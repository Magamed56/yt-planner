// Укладка: раскладка чемоданов в контейнере («тетрис») и их полёт в свои места.
import * as THREE from 'three';
import { clamp, lerp, ramp, ease, dampedCos, mulberry32 } from 'kit/util.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { bakedMesh, weld } from 'kit/bake.js';
import { makeBag, makeSuitcase, COLORS } from '/shared/props.js';
import { BOX } from './container.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z), B = BOX, F = B.base + 0.004;
const basis = (x, y, z) => new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, z));
// ориентации багажа: локально +X — к ручке, +Y — крышка, +Z — вправо
const ORI = {
  end: basis(V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)),            // лежит, колёсами к нам
  endH: basis(V(-1, 0, 0), V(0, 1, 0), V(0, 0, -1)),         // лежит, ручкой к нам
  up: basis(V(1, 0, 0), V(0, 0, -1), V(0, 1, 0)),            // на ребре, колёсами к нам
  side: basis(V(0, 0, 1), V(0, 1, 0), V(-1, 0, 0)),          // лежит боком, ручка вправо
  face: basis(V(0, 0, 1), V(-1, 0, 0), V(0, -1, 0)),         // на ребре, крышкой (наклейками) к нам
};
// [вид, цвет, масштаб, ориентация, z центра, y низа, прилетает ли (порядок) ]
const LAYOUT = [
  ['suitcase', 2, 1.0, 'end', -0.735, 0, null], ['suitcase', 7, 1.0, 'endH', -0.265, 0, null], ['suitcase', 9, 1.0, 'end', 0.2, 0, null],
  ['suitcase', 1, 1.04, 'side', -0.52, 0.275, null], ['suitcase', 4, 1.0, 'end', 0.14, 0.27, null], ['suitcase', 0, 0.98, 'endH', 0.6, 0.27, null],
  ['suitcase', 5, 1.02, 'endH', -0.72, 0.56, null], ['suitcase', 3, 1.04, 'side', -0.03, 0.545, 0], ['suitcase', 7, 1.04, 'end', 0.62, 0.545, 1],
  ['suitcase', 6, 1.0, 'up', -0.815, 0.835, 2], ['suitcase', 0, 1.0, 'up', -0.54, 0.835, 3], ['box', 2, 1.12, 'end', 0.715, 0.825, 4], ['backpack', 1, 0.9, 'end', -0.68, 1.285, 5], ['duffel', 4, 0.74, 'end', 0.73, 1.17, 6],
];
const HERO = { z: 0.055, y: 0.835 + 0.23 };                   // место героя: верхний ряд, в середине

/** Группа с багажом в координатах контейнера. update(t, {from, hero}) — раскладывает по времени. */
export function makePacking() {
  const g = new THREE.Group(), items = [], r = mulberry32(12);
  const half = { end: (d) => d.T / 2, endH: (d) => d.T / 2, side: (d) => d.T / 2, up: (d) => d.W / 2, face: (d) => d.W / 2 };
  // тень отбрасывает простая «болванка», а не тысячи граней чемодана — вдвое дешевле кадр
  const ghost = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false });
  const local = (o, d) => {                                                                                   // поворот вокруг центра предмета
    const q = new THREE.Group(), b = new THREE.Mesh(new RoundedBoxGeometry(d.L * 0.985, d.T * 0.985, d.W * 0.985, 2, Math.min(0.07, d.T * 0.25)), ghost);
    o.traverse((m) => { if (m.isMesh) m.castShadow = false; }); o.position.y = -d.T / 2; b.castShadow = true; q.add(o, b); return q;
  };
  for (const [kind, c, s, ori, z, y, order] of LAYOUT) {
    const src = makeBag(kind, { color: COLORS.bags[c], scale: s }), d = src.userData.dims, o = local(bakedMesh(src), d), depth = ori === 'side' ? d.W : d.L;
    g.add(o); items.push({ o, q: ORI[ori], slot: V(-B.d / 2 + 0.085 + depth / 2 + (ori === 'end' || ori === 'up' ? 0.045 : ori === 'endH' ? 0.02 : 0), F + y + half[ori](d), z), order });
  }
  // второй ряд в глубине — чтобы пустые места не были дырами
  const back = new THREE.InstancedMesh(new RoundedBoxGeometry(0.66, 0.26, 0.44, 3, 0.07).translate(0, 0.13, 0), new THREE.MeshStandardMaterial({ roughness: 0.5 }), 12), m4 = new THREE.Matrix4(), col = new THREE.Color();
  [[-0.73, 0], [-0.25, 0], [0.22, 0], [-0.73, 1], [-0.25, 1], [0.24, 1], [-0.7, 2], [-0.22, 2], [0.26, 2], [0.72, 2], [-0.45, 3], [0.35, 3]].forEach(([z, k], i) => { back.setMatrixAt(i, m4.makeTranslation(0.37, F + k * 0.285, z)); back.setColorAt(i, col.setHex(COLORS.bags[(i * 3 + 1) % 10]).multiplyScalar(0.7)); });
  back.receiveShadow = true; g.add(back);
  const hero = weld(makeSuitcase({ hero: true })), hd = hero.userData.dims, hg = local(hero, hd); g.add(hg);
  items.push({ o: hg, q: ORI.face, slot: V(-B.d / 2 + 0.07 + hd.T / 2, F + HERO.y, HERO.z), order: 'hero', hero: true });

  const P = [V(0, 0, 0), V(0, 0, 0), V(0, 0, 0)], e = new THREE.Euler(), q = new THREE.Quaternion(), fly = items.filter((i) => i.order !== null && !i.hero).length;
  for (const it of items) { it.sz = it.order === null ? 0 : it.hero ? 1.5 : (it.slot.z > 0 ? 1 : -1) * r.range(1.6, 2.1); it.rot = [r.range(-0.7, 0.7), r.range(-0.9, 0.9), r.range(-0.5, 0.5)]; }
  const hang = new THREE.Quaternion().setFromAxisAngle(V(0, 0, 1), 1.25).multiply(new THREE.Quaternion().setFromAxisAngle(V(1, 0, 0), -Math.PI / 2));   // бирка висит вниз, лицом к нам
  function update(t, { from, heroAt }) {
    let shake = 0;
    const step = (heroAt - 0.45 - from) / fly, dur = clamp(step * 1.9, 0.3, 0.75);
    for (const it of items) {
      if (it.order === null) { it.o.position.copy(it.slot); it.o.quaternion.copy(it.q); continue; }
      const tEnd = it.hero ? heroAt : from + step * (it.order + 0.7), D = it.hero ? Math.min(0.95, (heroAt - from) * 0.5) : dur, u = ramp(tEnd - D, tEnd, t), k = it.hero ? ease.inOut2(u) : ease.out2(u), s = it.slot;
      it.o.visible = u > 0;
      P[0].set(s.x - 2.5, s.y - 0.75, s.z + it.sz); P[1].set(s.x - 1.5, s.y + 0.3, s.z + it.sz * 0.07); P[2].set(s.x - 0.85, s.y + 0.012, s.z);
      const a = (1 - k) ** 3, b = 3 * k * (1 - k) ** 2, c = 3 * k * k * (1 - k), d = k ** 3, hit = dampedCos(t - tEnd, 5, 11);
      it.o.position.set(0, 0, 0).addScaledVector(P[0], a).addScaledVector(P[1], b).addScaledVector(P[2], c).addScaledVector(s, d); it.o.position.x += 0.012 * hit * (t > tEnd ? 1 : 0);
      const w = Math.pow(1 - clamp(k * 1.35), 1.5); q.setFromEuler(e.set(it.rot[0] * w, it.rot[1] * w, it.rot[2] * w)); it.o.quaternion.copy(q).multiply(it.q);
      if (t > tEnd) shake += hit * (it.hero ? 1 : 0.5);
      if (it.hero) { const tag = hero.userData.tag; tag.quaternion.copy(hang); tag.userData.pose({ alpha: 0.05 + 0.5 * w + 0.55 * dampedCos(t - tEnd + 0.1, 1.5, 2.4) * (t > tEnd - 0.1 ? 1 : 0), curl: 0.05, twist: 0.25, flutter: 0.03 + 0.15 * w, phase: t * 8 }); }
    }
    return shake;
  }
  return { group: g, update, hero };
}
