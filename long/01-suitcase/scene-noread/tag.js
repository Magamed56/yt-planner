// Мятая бирка: бумажная полоса, сложенная по косым сгибам и измятая; штрихкод заломлен и стёрт на сгибах.
import * as THREE from 'three';
import { mulberry32 } from 'kit/util.js';
import { shared, shadowed } from '/shared/props.js';

const LEN = 0.285, W = 0.074, R0 = 0.022;
// сгибы от ручки к кончику: [где (доля длины), косина линии сгиба, угол поворота листа, рад]
const FOLDS = [[0.12, 0.25, 0.55], [0.27, -0.55, -0.95], [0.43, 0.5, 1.75], [0.58, -0.35, -2.05], [0.74, 0.7, 1.5], [0.88, -0.6, -1.2]];

/** Текстура: та же бирка, но с серыми заломами и вытертыми на сгибах штрихами. */
function crumpledTexture() {
  const src = shared().tex.tag.image, rng = mulberry32(91);
  const c = document.createElement('canvas'); c.width = 1024; c.height = 256;
  const g = c.getContext('2d');
  g.drawImage(src, 0, 0, 1024, 256);
  const line = (x0, y0, x1, y1, w, col) => { g.strokeStyle = col; g.lineWidth = w; g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke(); };
  for (const [u, k] of FOLDS) {                                         // на сгибе краска стёрлась, рядом — тень залома
    const x = u * 1024, d = k * 128;
    line(x - d, 0, x + d, 256, 15, '#fbfaf5'); line(x - d + 5, 0, x + d + 5, 256, 3, 'rgba(110,112,122,0.7)');
  }
  for (let i = 0; i < 26; i++) {                                         // мелкие заломы
    const x = rng() * 1024, y = rng() * 256, a = rng() * 6.28, l = 30 + rng() * 110;
    line(x, y, x + Math.cos(a) * l, y + Math.sin(a) * l, 5, 'rgba(251,250,245,0.9)');
    line(x + 2, y + 2, x + 2 + Math.cos(a) * l, y + 2 + Math.sin(a) * l, 1.6, 'rgba(95,98,110,0.55)');
  }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  return t;
}

/** Группа с началом на ручке. userData.pose({ alpha, flutter, phase }) — alpha: 0 — вниз, 90° — вперёд, 180° — вверх, 270° — назад. */
export function makeCrumpledTag() {
  const group = new THREE.Group(), rng = mulberry32(17), NU = 44, NV = 11;
  const map = crumpledTexture();
  const paper = new THREE.MeshStandardMaterial({ color: 0xffffff, map, roughness: 0.85, side: THREE.DoubleSide, flatShading: true, emissive: 0xffffff, emissiveMap: map, emissiveIntensity: 0.1 });
  const loop = shadowed(new THREE.Mesh(new THREE.TorusGeometry(R0, 0.004, 6, 18), new THREE.MeshStandardMaterial({ color: 0xfbfaf5, roughness: 0.8 })));
  loop.scale.z = 7; group.add(loop);

  // «рельеф» смятой бумаги: сумма треугольных волн в случайных направлениях — острые рёбра, плоские грани
  const waves = Array.from({ length: 7 }, (_, i) => ({ a: rng() * 6.28, f: 14 + rng() * 26, p: rng(), h: (i < 3 ? 0.0052 : 0.0028) }));
  const tri = (x) => Math.abs(((x % 1) + 1) % 1 - 0.5) * 2;
  const pts = [], uv = [], idx = [], X = new THREE.Vector3(), axis = new THREE.Vector3(), o = new THREE.Vector3(), q = new THREE.Quaternion();
  for (let i = 0; i <= NU; i++) for (let j = 0; j <= NV; j++) {
    const u = i / NU, v = j / NV, x = u * LEN, z = (v - 0.5) * W;
    let h = 0; for (const w of waves) h += w.h * (tri((x * Math.cos(w.a) + z * Math.sin(w.a)) * w.f + w.p) - 0.5);
    X.set(x, h * Math.min(1, u * 6), z);
    for (let k = FOLDS.length - 1; k >= 0; k--) {                        // складываем с конца — как настоящую полоску
      const [fu, sk, ang] = FOLDS[k], fx = fu * LEN + sk * z;
      if (x <= fx) continue;
      axis.set(sk, 0, 1).normalize(); o.set(fu * LEN, 0, 0);
      q.setFromAxisAngle(axis, ang * (1 - Math.exp(-(x - fx) / 0.0035)));   // сгиб чуть скруглён
      X.sub(o).applyQuaternion(q).add(o);
    }
    pts.push(X.clone()); uv.push(u, v);
    if (i < NU && j < NV) { const a = i * (NV + 1) + j, b = a + NV + 1; idx.push(a, a + 1, b + 1, a, b + 1, b); }
  }
  const geo = new THREE.BufferGeometry().setFromPoints(pts);
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); geo.setIndex(idx); geo.computeVertexNormals();
  const tail = shadowed(new THREE.Mesh(geo, paper)), pivot = new THREE.Group();
  tail.position.x = R0; pivot.add(tail); group.add(pivot);
  group.userData.paper = paper; group.userData.tail = tail;
  group.userData.pose = ({ alpha = 3.6, flutter = 0, phase = 0 }) => { pivot.rotation.z = alpha - Math.PI / 2 + flutter * Math.sin(phase); pivot.rotation.x = 0.5 * flutter * Math.sin(phase * 0.73 + 1); };
  group.userData.pose({});
  return group;
}

/** Заменить ровную бирку чемодана героя на мятую. */
export function crumple(hero) {
  const old = hero.userData.tag, tag = makeCrumpledTag();
  tag.position.copy(old.position); tag.position.z = 0.03;
  hero.remove(old); hero.add(tag); hero.userData.tag = tag;
  return tag;
}
