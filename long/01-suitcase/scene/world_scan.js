// Мир C+D1: досмотровая линия. Рамка-сканер бирок (лазеры, табло с цифрами) и въезд в томограф.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { Line2 } from 'three/addons/lines/Line2.js';
import { LineMaterial } from 'three/addons/lines/LineMaterial.js';
import { LineGeometry } from 'three/addons/lines/LineGeometry.js';
import { straightFrames } from 'kit/sweep.js';
import { clamp, lerp, smooth, ramp, monotone, wobble, mulberry32, ease, TAU, hash } from 'kit/util.js';
import { shared, makeSuitcase, makeBag, makeGlow, roundedRectShape, COLORS, std, shadowed } from './props.js';
import { LaneSet } from './conveyor.js';
import * as TX from './textures.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

// ------------------------------- параметры сцен C и D (въезд) -------------------------------
export const SCAN = {
  beltY: 0.8,
  ctX: 4.0, ctLen: 2.4, boreR: 0.72, boreY: 1.2,   // томограф: передний торец, длина, радиус и высота центра тоннеля
  fovC: 34, fovD: 42,
  heroX: { start: -3.0, scanIn: -0.72, ok: 0.5, ct: 1.9, inside: 4.9 },   // где чемодан в ключевые моменты
  digits: [4, 0, 7, 2, 9, 1, 5, 3, 8, 6],           // десятизначный номер бирки на табло
  resolution: [1920, 1080],                         // выставляется из scene.js (нужно толстым линиям лазеров)
};

// =====================================================================================
//  РАМКА-СКАНЕР. Локально: +X — по ходу ленты, начало — центр полотна под рамкой.
// =====================================================================================
export function makeScannerPortal({ withDisplay = true } = {}) {
  const { mat } = shared();
  const group = new THREE.Group();
  const frameMat = std(0x3a4554, 0.45, 0.6), accent = std(0xe8912a, 0.5);
  const H = 1.12, ZP = 0.78, XA = 0.38;
  const box = (w, h, d, m, x, y, z) => { const b = shadowed(new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 2, Math.min(w, h, d) * 0.2), m)); b.position.set(x, y, z); group.add(b); return b; };
  for (const x of [-XA, XA]) {
    for (const z of [-ZP, ZP]) { box(0.09, H + 1.0, 0.09, frameMat, x, (H - 1.0) / 2 + 0.02, z); box(0.13, 0.1, 0.13, accent, x, H + 0.02, z); }
    box(0.09, 0.09, 2 * ZP, frameMat, x, H, 0);
  }
  for (const z of [-ZP, ZP]) box(2 * XA, 0.07, 0.07, frameMat, 0, H, z);
  // головки сканеров: сверху и с боков
  const heads = [[-XA, H - 0.1, -0.3], [XA, H - 0.1, 0.3], [-XA, H - 0.1, 0.3], [XA, H - 0.1, -0.3], [-XA, 0.5, -ZP + 0.08], [XA, 0.52, ZP - 0.08], [XA, 0.5, -ZP + 0.08], [-XA, 0.52, ZP - 0.08]];
  const lensMat = new THREE.MeshBasicMaterial({ color: 0xff3a22, toneMapped: false });
  const glows = [];
  for (const [x, y, z] of heads) {
    box(0.17, 0.13, 0.2, mat.charcoal, x, y, z);
    const lens = new THREE.Mesh(new THREE.SphereGeometry(0.028, 12, 8), lensMat); lens.position.set(x * 0.72, y - 0.05, z * 0.9); group.add(lens);
    const gl = makeGlow(0xff3a22, 0.3, 0.8); gl.position.copy(lens.position); group.add(gl); glows.push(gl);
  }
  // лазерные линии (толстые, аддитивные) + полупрозрачные «веера»
  const res = new THREE.Vector2(...SCAN.resolution), px = SCAN.resolution[1] / 1080;
  const coreMat = new LineMaterial({ color: 0xff3020, linewidth: 3.2 * px, transparent: true, opacity: 1, blending: THREE.AdditiveBlending, depthWrite: false, resolution: res, toneMapped: false });
  const haloMat = new LineMaterial({ color: 0xff2010, linewidth: 11 * px, transparent: true, opacity: 0.22, blending: THREE.AdditiveBlending, depthWrite: false, resolution: res, toneMapped: false });
  const fanMat = new THREE.MeshBasicMaterial({ color: 0xff2a1a, transparent: true, opacity: 0.05, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide, toneMapped: false });
  const lasers = heads.map(([x, y, z], i) => {
    const geo = new LineGeometry(); geo.setPositions([0, 0, 0, 0, 0, 0.001]);
    const core = new Line2(geo, coreMat), halo = new Line2(geo, haloMat);
    core.frustumCulled = false; halo.frustumCulled = false;
    const fanGeo = new THREE.BufferGeometry(); fanGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(9), 3));
    const fan = new THREE.Mesh(fanGeo, fanMat); fan.frustumCulled = false;
    group.add(halo, core, fan);
    return { geo, core, halo, fan, fanGeo, head: V(x * 0.72, y - 0.05, z * 0.9), w: 1.7 + hash(i * 7 + 1) * 1.9, w2: 1.1 + hash(i * 7 + 2) * 1.6, ph: hash(i * 7 + 3) * TAU, ph2: hash(i * 7 + 4) * TAU };
  });
  // табло (только цифры и галочка)
  let display = null;
  if (withDisplay) {
    display = TX.makeDisplay(10);
    box(0.8, 0.27, 0.07, mat.charcoal, 0, 0.9, ZP + 0.01);
    const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.73, 0.2), new THREE.MeshBasicMaterial({ map: display.texture, toneMapped: false }));
    scr.position.set(0, 0.9, ZP + 0.05); group.add(scr);
    for (const x of [-0.3, 0.3]) box(0.03, 0.14, 0.03, frameMat, x, 1.06, ZP);
  }

  /**
   * hero: { x, halfL, halfW, top, tagX, tagZ } в координатах рамки (или null — на ленте пусто).
   * lock 0..1 — линии сходятся на бирке; ok 0..1 — зелёная вспышка и гашение; active — общая яркость.
   */
  function update(t, { active = 1, lock = 0, ok = 0, hero = null } = {}) {
    const col = new THREE.Color(0xff3020).lerp(new THREE.Color(0x35ff7a), smooth(0, 0.25, ok));
    const fadeOut = 1 - smooth(0.45, 1, ok), flick = 0.86 + 0.14 * Math.sin(t * 47);
    coreMat.color.copy(col); haloMat.color.copy(col); fanMat.color.copy(col);
    coreMat.opacity = active * fadeOut * flick; haloMat.opacity = 0.24 * active * fadeOut; fanMat.opacity = 0.055 * active * fadeOut;
    lensMat.color.copy(col);
    for (const g of glows) { g.material.color.copy(col); g.material.opacity = 0.75 * active * (0.5 + 0.5 * fadeOut) * flick; }
    const near = hero ? 1 - smooth(0.9, 1.5, Math.abs(hero.x)) : 0;
    lasers.forEach((L, i) => {
      // прямая на плоскости ленты: x(z) = xc + k·(z − zc)
      const k0 = i - (lasers.length - 1) / 2;
      const cx = lerp(0, hero ? hero.x : 0, near);
      const sx = cx + (hero ? 0.44 : 0.5) * Math.sin(t * L.w * 1.6 + L.ph), sk = 0.55 * Math.sin(t * L.w2 + L.ph2);
      const lx = hero ? hero.tagX + k0 * 0.012 + 0.012 * Math.sin(t * 19 + i) : 0, lk = k0 * 0.16;
      const xc = lerp(sx, lx, lock), k = lerp(sk, lk, lock), zc = lerp(0, hero ? hero.tagZ : 0, lock);
      const pts = [], N = 44;
      let prevH = null;
      for (let j = 0; j <= N; j++) {
        const z = -0.5 + j / N, x = xc + k * (z - zc);
        const inside = hero && Math.abs(x - hero.x) < hero.halfL && Math.abs(z) < hero.halfW;
        const h = (inside ? hero.top : 0) + 0.004;
        if (prevH !== null && h !== prevH) pts.push(x, prevH, z);     // вертикальная ступенька по борту чемодана
        pts.push(x, h, z); prevH = h;
      }
      L.geo.setPositions(pts);
      const p = L.fanGeo.attributes.position, zA = clamp(-0.5, -0.5, 0.5), zB = 0.5;
      p.setXYZ(0, L.head.x, L.head.y, L.head.z); p.setXYZ(1, xc + k * (zA - zc), 0.004, zA); p.setXYZ(2, xc + k * (zB - zc), 0.004, zB);
      p.needsUpdate = true;
    });
  }
  update(0);
  return { group, update, display, height: H };
}

// =====================================================================================
//  ТОМОГРАФ — округлая машина со сквозным тоннелем. Локально: +X — по ходу ленты, передний торец в x = 0.
// =====================================================================================
export function makeCT({ len = 2.4, boreR = 0.72, boreY = 1.2 } = {}) {
  const group = new THREE.Group();
  const bodyMat = std(0xe8eef6, 0.28, 0.05), bev = 0.09;
  const shape = roundedRectShape(2.25, 2.3, 0.42);
  const hole = new THREE.Path(); hole.absarc(0, boreY - 1.27, boreR, 0, TAU, true); shape.holes.push(hole);
  const geo = new THREE.ExtrudeGeometry(shape, { depth: len - 2 * bev, bevelEnabled: true, bevelThickness: bev, bevelSize: bev, bevelSegments: 5, curveSegments: 40 });
  geo.rotateY(Math.PI / 2);
  const body = shadowed(new THREE.Mesh(geo, bodyMat)); body.position.set(bev, 1.27, 0); group.add(body);
  const band = new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth: 0.2, bevelEnabled: false, curveSegments: 40 }).rotateY(Math.PI / 2), std(0x19a7c4, 0.35));
  band.scale.set(1, 1.012, 1.012); band.position.set(len * 0.36, 1.27, 0); group.add(band);
  const base = shadowed(new THREE.Mesh(new RoundedBoxGeometry(len - 0.3, 0.14, 1.9, 2, 0.04), std(0x2c3442, 0.6))); base.position.set(len / 2, 0.07, 0); group.add(base);
  // тёмная внутренность тоннеля и светящиеся кольца
  const inner = new THREE.Mesh(new THREE.CylinderGeometry(boreR - 0.012, boreR - 0.012, len - 0.1, 48, 1, true).rotateZ(Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x0b1828, roughness: 0.35, metalness: 0.3, side: THREE.BackSide }));
  inner.position.set(len / 2, boreY, 0); group.add(inner);
  const ringMat = new THREE.MeshBasicMaterial({ color: 0x5fe3ff, toneMapped: false });
  const rings = [];
  for (const x of [0.16, len * 0.5, len - 0.16]) { const r = new THREE.Mesh(new THREE.TorusGeometry(boreR - 0.03, 0.016, 8, 64).rotateY(Math.PI / 2), ringMat); r.position.set(x, boreY, 0); group.add(r); rings.push(r); }
  const bezel = new THREE.Mesh(new THREE.TorusGeometry(boreR + 0.075, 0.045, 12, 64).rotateY(Math.PI / 2), std(0x19a7c4, 0.3, 0.2, { emissive: 0x0b7c96, emissiveIntensity: 0.6 })); bezel.position.set(-0.005, boreY, 0); group.add(bezel);
  // вращающаяся «гентри» — сегменты света внутри
  const gantry = new THREE.Group(); gantry.position.set(0.5, boreY, 0);
  const segMat = new THREE.MeshBasicMaterial({ color: 0xbff4ff, toneMapped: false });
  for (let i = 0; i < 6; i++) { const a = (i / 6) * TAU, s = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.03, 0.24), segMat); s.position.set(0, Math.cos(a) * (boreR - 0.05), Math.sin(a) * (boreR - 0.05)); s.rotation.x = a; gantry.add(s); }
  group.add(gantry);
  // панель с огоньками на торце
  const leds = [];
  for (let i = 0; i < 3; i++) { const l = new THREE.Mesh(new THREE.SphereGeometry(0.03, 10, 8), new THREE.MeshBasicMaterial({ color: [0x4dff88, 0xffc857, 0x5fe3ff][i], toneMapped: false })); l.position.set(-0.01, 2.22, 0.55 + i * 0.13); group.add(l); leds.push(l); }
  const glow = makeGlow(0x5fe3ff, 2.4, 0.5); glow.position.set(0.05, boreY, 0); group.add(glow);
  const light = new THREE.PointLight(0x5fe3ff, 2, 5, 1.8); light.position.set(0.25, boreY, 0); group.add(light);
  const update = (t, power = 0.4) => {
    gantry.rotation.x = t * (2 + 7 * power);
    glow.material.opacity = 0.25 + 0.5 * power + 0.05 * Math.sin(t * 9);
    light.intensity = 2 + 9 * power;
    ringMat.color.setHex(0x5fe3ff).multiplyScalar(0.6 + 0.4 * power + 0.1 * Math.sin(t * 13));
    leds.forEach((l, i) => { l.visible = Math.sin(t * (3 + i * 1.7) + i) > -0.3; });
  };
  return { group, update, boreCenter: V(0, boreY, 0) };
}

// =====================================================================================
//  Мир досмотровой линии
// =====================================================================================
export function buildWorldScan({ TL, env, aspect }) {
  const { mat } = shared();
  const P = SCAN, rng = mulberry32(33);
  const scene = new THREE.Scene();
  scene.environment = env; scene.environmentIntensity = 0.4;
  scene.background = new THREE.Color(0x0d1828);
  scene.fog = new THREE.Fog(0x0d1828, 5, 24);
  const camera = new THREE.PerspectiveCamera(P.fovC, aspect, 0.05, 120);

  const hemi = new THREE.HemisphereLight(0x8fb0ea, 0x1c1c2a, 1.0);
  const key = new THREE.DirectionalLight(0xffdfb4, 1.9);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0004; key.shadow.normalBias = 0.02;
  Object.assign(key.shadow.camera, { left: -7, right: 7, top: 7, bottom: -7, near: 0.5, far: 30 });
  const rim = new THREE.DirectionalLight(0x6fa8ff, 0.9); rim.position.set(2, 3, -6);
  const scanLight = new THREE.PointLight(0xff3a22, 0, 4, 1.6); scanLight.position.set(0, P.beltY + 0.9, 0.3);
  scene.add(hemi, key, key.target, rim, scanLight);

  // лента, пол, фон
  const lanes = new LaneSet();
  lanes.add(straightFrames(V(-16, P.beltY, 0), V(18, P.beltY, 0)), { width: 1.0, guard: 0.1, legs: { floorY: 0, every: 2.4, start: 0.9 }, hazard: [[15.1, 15.55], [16.45, 16.9]] });
  const back = [
    { a: V(20, 0.8, -4.6), b: V(-20, 0.8, -4.6), speed: 1.3, n: 7 },
    { a: V(-20, 2.6, -6.6), b: V(20, 2.6, -6.6), speed: 1.7, n: 6 },
  ];
  for (const e of back) lanes.add(straightFrames(e.a, e.b), { width: 0.95, guard: 0.12, legs: { floorY: 0, every: 3.4 } });
  scene.add(lanes.build());
  const ftex = TX.hallFloorTexture(); ftex.repeat.set(6, 3);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(72, 36), new THREE.MeshStandardMaterial({ map: ftex, roughness: 0.5, metalness: 0.1, dithering: true }));
  floor.rotation.x = -Math.PI / 2; floor.position.set(0, 0, -6); floor.receiveShadow = true; scene.add(floor);
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(80, 9), std(0x1b2a44, 0.8, 0, { dithering: true })); wall.position.set(0, 4.5, -8.2); wall.receiveShadow = true; scene.add(wall);
  // трубы и короба по стене, колонны, лампы
  const pipeMats = [std(0x8c3b32, 0.5, 0.2), std(0x4d6a8c, 0.5, 0.5), std(0x8a93a0, 0.35, 0.8)];
  [[3.9, 0.09, 0], [4.2, 0.06, 1], [2.45, 0.12, 2], [5.3, 0.16, 2]].forEach(([y, r, m]) => { const p = new THREE.Mesh(new THREE.CylinderGeometry(r, r, 80, 12).rotateZ(Math.PI / 2), pipeMats[m]); p.position.set(0, y, -8.0 + r); scene.add(p); });
  for (let x = -18; x <= 18; x += 6) { const c = shadowed(new THREE.Mesh(new THREE.BoxGeometry(0.45, 9, 0.45), std(0x33415a, 0.7))); c.position.set(x + 1.5, 4.5, -7.3); scene.add(c); }
  const lampPts = [];
  for (let x = -14; x <= 18; x += 4) {
    const tube = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.06, 0.14), new THREE.MeshBasicMaterial({ color: 0xfff0cc, toneMapped: false })); tube.position.set(x, 3.55, -1.4); scene.add(tube);
    lampPts.push(tube.position.clone());
  }
  scene.add(new THREE.Points(new THREE.BufferGeometry().setFromPoints(lampPts), new THREE.PointsMaterial({ map: shared().tex.glow, color: 0xffd9a0, size: 2.6, sizeAttenuation: true, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false })));
  // огоньки-индикаторы на стене
  const ledPts = [], ledCol = [];
  for (let i = 0; i < 40; i++) { ledPts.push(V(rng.range(-18, 18), rng.range(0.6, 3.2), -8.1)); const c = new THREE.Color([0x4dff88, 0xffc857, 0x5fe3ff, 0xff5a4a][i % 4]); ledCol.push(c.r, c.g, c.b); }
  const ledGeo = new THREE.BufferGeometry().setFromPoints(ledPts); ledGeo.setAttribute('color', new THREE.Float32BufferAttribute(ledCol, 3));
  scene.add(new THREE.Points(ledGeo, new THREE.PointsMaterial({ map: shared().tex.glow, size: 0.35, vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false })));

  // сумки на дальних линиях
  const kinds = ['suitcase', 'duffel', 'backpack', 'box', 'suitcase'], movers = [];
  back.forEach((e, ei) => {
    const len = e.a.distanceTo(e.b), dir = e.b.clone().sub(e.a).normalize();
    for (let k = 0; k < e.n; k++) {
      const b = makeBag(kinds[(ei * 2 + k) % 5], { color: COLORS.bags[(ei * 4 + k * 3) % COLORS.bags.length], scale: rng.range(0.9, 1.1) });
      b.rotation.y = Math.atan2(-dir.z, dir.x) + rng.range(-0.2, 0.2); scene.add(b);
      movers.push({ b, e, len, dir, s0: ((k + rng.range(0.2, 0.8)) / e.n) * len });
    }
  });
  // попутчики на нашей ленте (далеко впереди и позади)
  const mates = [[-5.2, 'duffel', 2], [6.3, 'suitcase', 5], [-9.8, 'box', 6]].map(([dx, kind, c]) => { const b = makeBag(kind, { color: COLORS.bags[c] }); scene.add(b); return { b, dx }; });

  const portal = makeScannerPortal();
  portal.group.position.set(0, P.beltY, 0);
  scene.add(portal.group);
  const ct = makeCT({ len: P.ctLen, boreR: P.boreR, boreY: P.boreY });
  ct.group.position.set(P.ctX, 0, 0);
  scene.add(ct.group);

  const hero = makeSuitcase({ hero: true });
  scene.add(hero);
  const D = hero.userData.dims;

  // ---------- тайминг ----------
  const dFrom = TL.digits_from ?? lerp(TL.portal, TL.ct, 0.6), dTo = TL.digits_to ?? lerp(TL.portal, TL.ct, 0.85), tOk = TL.ok ?? lerp(TL.portal, TL.ct, 0.88);
  const tScanIn = Math.max(TL.portal + 0.5, dFrom - 1.3), tLock = dFrom - 0.35;
  const tRing0 = lerp(TL.ct, TL.duck, 0.3);
  const X = P.heroX;
  const heroX = monotone([TL.portal, tScanIn, tOk, TL.ct, tRing0], [X.start, X.scanIn, X.ok, X.ct, X.inside], { extrapolate: true });
  // камера C: едет сбоку вместе с чемоданом, притормаживает у рамки, потом открывает томограф
  const tHoldOk = Math.min(tOk + 0.3, TL.ct - 0.2);
  const camX = monotone([TL.portal, tScanIn, tOk, tHoldOk, TL.ct], [X.start + 0.9, -0.05, 0.28, 0.42, 1.75]);
  const camZ = monotone([TL.portal, tScanIn, tOk, tHoldOk, TL.ct], [3.75, 3.15, 2.95, 3.05, 4.9]);
  const look = V(0, 0, 0);

  function update(t) {
    const x = heroX(t), inD = t >= TL.ct;
    hero.position.set(x, P.beltY, 0);
    hero.rotation.set(0, 0.03 * wobble(t * 2.3, 4), 0.006 * wobble(t * 9, 5));
    hero.userData.tag.userData.pose({ alpha: 4.62, curl: 0.12, flutter: 0.03, phase: t * 7, minY: hero.userData.tagFloor });
    lanes.scroll(x - X.start);
    for (const m of movers) { const s = (m.s0 + m.e.speed * t) % m.len; m.b.position.copy(m.e.a).addScaledVector(m.dir, s); }
    for (const m of mates) { m.b.position.set(x + m.dx, P.beltY, 0); m.b.visible = m.b.position.x < P.ctX - 0.2 || m.b.position.x > P.ctX + P.ctLen + 0.2; }

    // сканер: поиск → захват бирки → цифры → зелёный
    const lock = smooth(tLock - 0.25, tLock + 0.25, t), okK = ramp(tOk, tOk + 0.7, t);
    portal.update(t, { active: inD ? 0 : 1, lock, ok: okK, hero: { x, halfL: D.L / 2, halfW: D.W / 2, top: D.T + 0.008, tagX: x + D.L / 2 - 0.02, tagZ: 0.055 } });
    const shown = clamp(Math.floor(((t - dFrom) / (dTo - dFrom)) * 10 + 1e-6) + (t >= dFrom ? 1 : 0), 0, 10);
    const digits = P.digits.map((d, i) => (i < shown ? d : (t > tLock && i === shown ? Math.floor(hash(Math.floor(t * 30) + i) * 10) : null)));   // следующая цифра «перебирается»
    const isOk = t >= tOk;
    portal.display.draw(isOk ? P.digits : digits, isOk ? 'ok' : 'scan', isOk ? Math.exp(-(t - tOk) * 5) : 0);
    scanLight.color.setHex(isOk ? 0x35ff7a : 0xff3a22);
    scanLight.intensity = inD ? 0 : (isOk ? 8 * Math.exp(-(t - tOk) * 2.5) : 2.2 + 0.8 * Math.sin(t * 31)) * (1 - smooth(0.9, 1.6, Math.abs(x)) * 0.6);
    // бирка подсвечивается, когда её нашли
    hero.userData.tag.userData.paper.emissiveIntensity = 0.12 + 0.5 * lock * (isOk ? Math.exp(-(t - tOk) * 3) : 1);

    const power = inD ? smooth(TL.ct, tRing0, t) : 0.25;
    ct.update(t, power);

    if (!inD) {
      camera.fov = P.fovC;
      camera.position.set(camX(t) - 0.35, 2.0 + 0.03 * wobble(t * 1.3, 8), camZ(t));
      look.set(camX(t), P.beltY + 0.42, 0);
      key.position.set(x - 3.5, 7.5, 5.5); key.target.position.set(x, P.beltY, 0);
    } else {
      // D1: по оси ленты следом за чемоданом — наезд на тоннель томографа
      const k = ease.inOut2(ramp(TL.ct, tRing0 + 0.4, t));
      camera.fov = P.fovD;
      camera.position.set(lerp(0.75, 2.25, k), lerp(1.72, 1.5, k), 0.12 + 0.02 * wobble(t * 1.7, 9));
      look.set(P.ctX + 0.4, P.boreY - 0.04, 0);
      key.position.set(0, 7.5, 4.5); key.target.position.set(3, P.beltY, 0);
    }
    camera.up.set(0, 1, 0); camera.lookAt(look); camera.updateProjectionMatrix();

    const flashIn = 1 - smooth(TL.portal, TL.portal + 0.32, t);       // досвечивает вспышку сканера после склейки
    return { vignette: 0.5, flash: flashIn * 0.95, flashColor: 0xff4a3a };
  }

  /** Центр тоннеля томографа в долях кадра — отсюда раскрывается кольцевой переход. */
  function boreUV() {
    const p = V(P.ctX + 0.3, P.boreY, 0).project(camera);
    return [p.x * 0.5 + 0.5, p.y * 0.5 + 0.5];
  }
  return { scene, camera, update, boreUV, tRing0 };
}
