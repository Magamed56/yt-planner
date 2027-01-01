// Мир «а» и «в»: рамка-сканер не может прочесть мятую бирку → стрелка отводит чемодан на боковую ленту к светлому посту.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { makeFrames, frameAt, frameMatrix, straightFrames, spaced, sweep } from 'kit/sweep.js';
import { clamp, lerp, smooth, ramp, monotone, wobble, dampedCos, mulberry32, ease } from 'kit/util.js';
import { bakedMesh, weld } from 'kit/bake.js';
import { shared, makeSuitcase, makeBag, makeGlow, COLORS, std, shadowed } from '/shared/props.js';
import { LaneSet, buildHall } from '/shared/conveyor.js';
import { makeScannerPortal } from '/shared/world_scan.js';
import { crumple } from './tag.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

// ------------------------------- параметры сцен «а» и «в» -------------------------------
export const GATE = {
  Y: 0.85,                                      // высота ленты над полом
  sw: 7.5,                                      // где на ленте стоит стрелка (рамка — x = 0)
  heroX: { enter: -2.75, scan: -0.72, fail1: 0.0, back: -0.52, fail2: 0.06 },
  speed: 1.7, sideSpeed: 1.95,                  // м/с: главная лента, боковая лента
  arm: { from: [-0.12, 0.6], to: [1.62, -0.62], len: 2.0 },   // стрелка: ось и положение кончика относительно sw
  traffic: [[3.5, 'suitcase', 2], [5.4, 'box', 6], [7.4, 'duffel', 0], [-3.5, 'suitcase', 7], [-5.2, 'backpack', 4], [-7.0, 'suitcase', 3], [-8.9, 'duffel', 1]],
  red: 0xff2a1c, idle: 0x8fc4ff,
};

/** Медленная «авария»: count плавных вспышек подряд начиная с t0 (без резкого мигания). */
const pulses = (t, t0, count, period = 0.42) => { const k = (t - t0) / period; return k < 0 || k > count ? 0 : Math.pow(Math.sin(Math.PI * (k % 1)), 0.7); };

export function buildWorldGate({ TL, env, aspect }) {
  const { mat } = shared(), P = GATE, Y = P.Y, SW = P.sw, rng = mulberry32(44);
  const scene = new THREE.Scene();
  scene.environment = env; scene.environmentIntensity = 0.4;
  scene.background = new THREE.Color(0x0c1626);
  scene.fog = new THREE.Fog(0x0c1626, 7, 46);
  const camera = new THREE.PerspectiveCamera(34, aspect, 0.05, 160);

  const hemi = new THREE.HemisphereLight(0x8fb0ea, 0x1c1c2a, 1.0);
  const key = new THREE.DirectionalLight(0xffdfb4, 1.9);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0004; key.shadow.normalBias = 0.02;
  Object.assign(key.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8, near: 0.5, far: 34 });
  const rim = new THREE.DirectionalLight(0x6fa8ff, 0.9); rim.position.set(2, 3, -6);
  const alarm = new THREE.PointLight(P.red, 0, 6, 1.5);
  scene.add(hemi, key, key.target, rim, alarm);

  // ---------- ленты: главная и боковая ----------
  const lanes = new LaneSet(), W = 0.5, LIP = 0.05, GH = 0.12;
  const sidePts = [[-24, 0], [SW - 1.6, 0], [SW - 0.5, 0], [SW + 0.5, -0.2], [SW + 1.5, -0.98], [SW + 2.6, -2.1], [SW + 4.9, -4.7], [SW + 6.9, -7.6], [SW + 7.9, -10.6], [SW + 8.2, -14], [SW + 8.2, -15.1]];
  const path = makeFrames(spaced(new THREE.CatmullRomCurve3(sidePts.map(([x, z]) => V(x, Y, z)), false, 'centripetal'), 0.1));
  const sAtX = (x) => { const i = path.findIndex((f) => f.p.x >= x); return path[i].s - (path[i].p.x - x); };
  const main = straightFrames(V(-24, Y, 0), V(26, Y, 0));
  const guard = (frames, side) => { if (frames.length > 1) lanes.parts.steel.push(sweep(frames, side < 0 ? [[-W - LIP, -0.01], [-W - LIP, GH], [-W, GH], [-W, 0]] : [[W, 0], [W, GH], [W + LIP, GH], [W + LIP, -0.01]])); };
  lanes.add(main, { left: false, right: false, legs: { floorY: 0, every: 2.4, start: 0.9 } });
  guard(main, 1);
  const edge = (f, side) => f.p.clone().addScaledVector(f.r, side * (W + LIP));
  const branch = path.filter((f) => f.p.x > SW - 0.3).map((f) => ({ ...f, p: f.p.clone().setY(Y - 0.008) }));
  const L0 = branch.find((f) => edge(f, -1).z < -0.56), R0 = branch.find((f) => edge(f, 1).z < -0.56);
  const xL = edge(L0, -1).x, xR = edge(R0, 1).x;
  guard(straightFrames(V(-24, Y, 0), V(xL, Y, 0)), -1);
  guard(straightFrames(V(xR, Y, 0), V(26, Y, 0)), -1);
  lanes.add(branch.filter((f) => f.p.z < -0.12), { left: false, right: false });
  guard(branch.filter((f) => f.s >= L0.s), -1); guard(branch.filter((f) => f.s >= R0.s), 1);
  lanes.add(branch.filter((f) => f.p.z < -1.6), { left: false, right: false, legs: { floorY: 0, every: 2.6, start: 0.4 }, hazard: null });
  for (const [side, f0] of [[-1, L0], [1, R0]]) {                    // жёлто-чёрная разметка на входе в боковую ленту
    const fr = branch.filter((f) => f.s >= f0.s && f.s <= f0.s + 1.3), a = side * W, b = side * (W + LIP);
    lanes.parts.hazard.push(sweep(fr, side < 0 ? [[a + 0.003, GH - 0.01], [a + 0.003, 0.012]] : [[a - 0.003, 0.012], [a - 0.003, GH - 0.01]], { uScale: 0.4 }), sweep(fr, side < 0 ? [[b - 0.003, 0.012], [b - 0.003, GH - 0.01]] : [[b + 0.003, GH - 0.01], [b + 0.003, 0.012]], { uScale: 0.4 }));
  }
  scene.add(lanes.build());
  { const r = shadowed(new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.075, 1.06, 20).rotateZ(Math.PI / 2), mat.steelDark)); r.position.set(SW + 8.2, Y - 0.07, -15.1); scene.add(r); }   // концевой вал боковой ленты

  // ---------- рамка-сканер, световые полосы «авария», маяк ----------
  const portal = makeScannerPortal(); portal.group.position.set(0, Y, 0); scene.add(portal.group);
  const ledMat = new THREE.MeshBasicMaterial({ color: P.idle, toneMapped: false });
  const strip = (w, h, d, x, y, z) => { const m = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 2, Math.min(w, h, d) * 0.4), ledMat); m.position.set(x, y, z); portal.group.add(m); };
  for (const x of [-0.38, 0.38]) for (const z of [-0.78, 0.78]) { strip(0.03, 0.92, 0.014, x, 0.5, z + Math.sign(z) * 0.05); strip(0.014, 0.92, 0.03, x + Math.sign(x) * 0.05, 0.5, z); }
  for (const x of [-0.43, 0.43]) strip(0.014, 0.03, 1.36, x, portal.height, 0);
  const bBase = shadowed(new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.07, 0.05, 20), mat.charcoal)); bBase.position.set(0, portal.height + 0.07, 0.78); portal.group.add(bBase);
  const beaconMat = new THREE.MeshStandardMaterial({ color: 0x8c1a12, roughness: 0.25, emissive: P.red, emissiveIntensity: 0.1 });
  const beacon = new THREE.Mesh(new THREE.CapsuleGeometry(0.048, 0.05, 6, 18), beaconMat); beacon.position.set(0, portal.height + 0.14, 0.78); portal.group.add(beacon);
  const bGlow = makeGlow(P.red, 1.5, 0), fGlow = makeGlow(P.red, 3.4, 0); bGlow.position.copy(beacon.position); fGlow.position.set(0, 0.62, 0); bGlow.material.depthTest = fGlow.material.depthTest = false; portal.group.add(bGlow, fGlow);
  // табло: пусто → бегут прочерки → «отказ» (все прочерки горят красным)
  const scrG = portal.display.texture.image.getContext('2d'), blank = new Array(10).fill(null);
  function drawDashes(t, fail, run) {
    portal.display.draw(blank, 'scan');
    const g = scrG, dw = 60;
    if (fail > 0) { g.fillStyle = `rgba(190,16,8,${0.85 * fail})`; g.fillRect(0, 0, 640, 176); }
    for (let i = 0; i < 10; i++) {
      const d = ((run * 13 - i) % 13 + 13) % 13, lit = Math.max(fail > 0 ? 0.35 + 0.65 * fail : 0, run > 0 && d < 4 ? 1 - d * 0.24 : 0);
      if (lit <= 0) continue;
      g.fillStyle = fail > 0 ? `rgba(255,${190 + 50 * fail},${170 + 60 * fail},${lit})` : `rgba(255,100,64,${lit})`;
      g.beginPath(); g.roundRect(20 + i * dw + 15, 80, 30, 15, 5); g.fill();
    }
    portal.display.texture.needsUpdate = true;
  }

  // ---------- стрелка: поворотная перекладина с бегущим ремнём ----------
  const A = P.arm, arm = new THREE.Group(); arm.position.set(SW + A.from[0], Y, A.from[1]); scene.add(arm);
  const angOn = Math.atan2(-(A.to[1] - A.from[1]), A.to[0] - A.from[0]);
  {
    const bar = shadowed(new THREE.Mesh(new RoundedBoxGeometry(A.len, 0.2, 0.09, 3, 0.03), std(0xdfe6ee, 0.35, 0.3))); bar.position.set(A.len / 2, 0.15, 0.03); arm.add(bar);
    const htex = shared().tex.hazard.clone(); htex.repeat.set(5, 0.5);
    for (const s of [-1, 1]) { const pl = new THREE.Mesh(new THREE.PlaneGeometry(A.len - 0.1, 0.11), new THREE.MeshStandardMaterial({ map: htex, roughness: 0.5 })); pl.position.set(A.len / 2, 0.15, 0.03 + s * 0.0465); pl.rotation.y = s < 0 ? Math.PI : 0; arm.add(pl); }
    const hub = shadowed(new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.13, 0.34, 24), std(0x1c8fa8, 0.45))); hub.position.y = 0.13; arm.add(hub);
    const nose = shadowed(new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.21, 16), mat.charcoal)); nose.position.set(A.len, 0.15, 0.03); arm.add(nose);
    const mot = shadowed(new THREE.Mesh(new RoundedBoxGeometry(0.42, 0.5, 0.36, 3, 0.05), std(0x3f4c60, 0.45, 0.5))); mot.position.set(SW + A.from[0], Y - 0.2, A.from[1] + 0.2); scene.add(mot);
  }
  const armLed = new THREE.Mesh(new THREE.SphereGeometry(0.035, 12, 8), new THREE.MeshBasicMaterial({ color: 0xffb640, toneMapped: false })); armLed.position.set(0, 0.33, 0); arm.add(armLed);
  const armGlow = makeGlow(0xffb640, 0.7, 0.6); armGlow.position.copy(armLed.position); arm.add(armGlow);

  // ---------- светлый пост в глубине ----------
  const post = new THREE.Group(), PX = SW + 9.9, PZ = -13.2; post.position.set(PX, 0, PZ); scene.add(post);
  const warm = new THREE.PointLight(0xffc07a, 30, 17, 1.5); warm.position.set(-0.6, 2.45, 0.5); post.add(warm);
  {
    const box = (w, h, d, m, x, y, z, r = 0.02) => { const b = shadowed(new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 2, Math.min(r, Math.min(w, h, d) * 0.45)), m)); b.position.set(x, y, z); post.add(b); return b; };
    const pan = std(0xc9b596, 0.85), slat = std(0xb39c7a, 0.8), wood = std(0xb47a45, 0.55), dark = mat.charcoal;
    box(5.6, 2.9, 0.12, pan, 0.2, 1.45, -2.3); box(0.12, 2.9, 3.4, pan, 2.9, 1.45, -0.6);       // стенки поста
    for (let i = 0; i < 12; i++) box(0.05, 2.8, 0.04, slat, -2.35 + i * 0.46, 1.45, -2.22);      // рейки на стене
    box(5.9, 0.14, 3.9, std(0x56606e, 0.5, 0.4), 0.15, 3.05, -0.55, 0.05);                       // навес
    for (const x of [-1.5, 0.1, 1.7]) { const l = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.05, 0.5), new THREE.MeshBasicMaterial({ color: 0xfff0d2, toneMapped: false })); l.position.set(x, 2.95, -0.3); post.add(l); }
    box(0.1, 3.0, 0.1, mat.steelDark, -2.7, 1.5, 1.25);
    box(1.9, 0.07, 0.95, wood, 0.55, 0.92, -0.3); box(0.08, 0.9, 0.8, dark, -0.32, 0.45, -0.3); box(0.5, 0.86, 0.8, std(0x7f8b9c, 0.5), 1.2, 0.45, -0.3);
    box(0.66, 0.44, 0.05, dark, 0.62, 1.34, -0.1, 0.02).rotation.y = Math.PI + 0.35; box(0.08, 0.2, 0.06, dark, 0.62, 1.04, -0.12);      // монитор повёрнут от нас
    const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.58, 0.36), new THREE.MeshBasicMaterial({ color: 0xbfeaff, toneMapped: false })); scr.position.set(0.63, 1.34, -0.132); scr.rotation.y = Math.PI + 0.35; post.add(scr);
    for (const [x, c] of [[-1.9, 0x4dff88], [-1.35, 0xffc857]]) { box(0.42, 0.7, 0.1, std(0x3f4c60, 0.5, 0.4), x, 1.5, -2.12); const l = new THREE.Mesh(new THREE.SphereGeometry(0.035, 10, 8), new THREE.MeshBasicMaterial({ color: c, toneMapped: false })); l.position.set(x, 1.72, -2.05); post.add(l); }   // щитки с огоньками
    const cone = shadowed(new THREE.Mesh(new THREE.ConeGeometry(0.3, 0.26, 28, 1, true), std(0xd9503f, 0.4, 0, { side: THREE.DoubleSide }))); cone.position.set(0.3, 2.05, -0.35); post.add(cone);          // лампа над столом
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.085, 14, 10), new THREE.MeshBasicMaterial({ color: 0xfff1cf, toneMapped: false })); bulb.position.set(0.3, 1.97, -0.35); post.add(bulb);
    box(0.02, 0.9, 0.02, dark, 0.3, 2.55, -0.35);
    box(0.5, 0.025, 0.18, std(0x2b2e36, 0.5), 0.35, 0.97, -0.5); box(0.09, 0.11, 0.09, std(0xd9503f, 0.5), -0.15, 1.0, -0.15);        // клавиатура, кружка
    box(0.5, 0.08, 0.5, std(0x2f5f9a, 0.7), 0.45, 0.52, -1.15, 0.03); box(0.48, 0.6, 0.08, std(0x2f5f9a, 0.7), 0.45, 0.9, -1.42, 0.03); box(0.07, 0.45, 0.07, dark, 0.45, 0.25, -1.15);   // стул
    for (const [y, c] of [[1.75, 0], [2.2, 3]]) { box(1.5, 0.04, 0.3, wood, 1.9, y, -2.08); for (let i = 0; i < 3; i++) box(0.3, 0.26, 0.2, std(COLORS.bags[(c + i * 2) % 10], 0.7), 1.45 + i * 0.42, y + 0.15, -2.08, 0.03); }   // полка с мелочами
  }
  const pGlow = makeGlow(0xffc98a, 11, 0.3); pGlow.position.set(-0.2, 2.1, 0.4); post.add(pGlow);

  // ---------- зал вокруг ----------
  const keep = [new THREE.Box3(V(-26, 0, -1.5), V(28, 3.6, 7)), new THREE.Box3(V(PX - 6.5, 0, PZ - 4.5), V(PX + 5, 6.4, PZ + 8))];
  for (let s = sAtX(SW); s < path[path.length - 1].s; s += 1.2) { const f = frameAt(path, s); keep.push(new THREE.Box3(V(f.p.x - 2.4, 0, f.p.z - 1.9), V(f.p.x + 2.4, 6.4, f.p.z + 1.9))); }
  const hall = buildHall({
    seed: 19, floorY: 0, cx: 6, cz: -18, sizeX: 84, sizeZ: 60, keepOut: keep, lampY: 7.6, columnH: 11, speed: 1.5, ramps: 8, bagEvery: 5, legEvery: 4,
    levels: [{ y: 0.9, axis: 'x', spacing: 7, width: 1.0 }, { y: 2.9, axis: 'z', spacing: 9, width: 1.0, offset: 2 }, { y: 4.9, axis: 'x', spacing: 9.5, width: 1.0, offset: 3 }],
  });
  hall.group.traverse((o) => { o.castShadow = false; });             // дальний план теней не отбрасывает — экономия кадра
  scene.add(hall.group);

  // ---------- чемодан и попутчики ----------
  const hero = weld(makeSuitcase({ hero: true })); hero.matrixAutoUpdate = false; scene.add(hero);
  const tag = crumple(hero), D = hero.userData.dims;
  const mates = P.traffic.map(([off, kind, c]) => { const m = bakedMesh(makeBag(kind, { color: COLORS.bags[c], scale: rng.range(0.92, 1.06) })); m.rotation.y = rng.range(-0.18, 0.18); scene.add(m); return { m, off }; });

  const X = P.heroX, tBack = Math.max(TL.fail1 + 0.15, TL.retry - 0.05);
  const xA = monotone([TL.enter, TL.scan, TL.fail1, lerp(TL.fail1, tBack, 0.25), tBack, TL.fail2, TL.crowd + 0.01], [X.enter, X.scan, X.fail1, X.fail1 + 0.002, X.back, X.fail2, X.fail2 + 0.004]);
  const sSw = sAtX(SW - 0.35), v1 = P.speed, v2 = P.sideSpeed * clamp(3 / (TL.end - TL.switch), 0.65, 1.8);      // путь до поста один и тот же при любой длине плана
  const sC = (t) => { const u = t - TL.switch; return sSw + (u < 0 ? v1 * u : v2 * u + (v1 - v2) * 0.5 * (1 - Math.exp(-u / 0.5))); };

  // ---------- камера ----------
  const cp = V(0, 0, 0), cl = V(0, 0, 0), a = V(0, 0, 0), b = V(0, 0, 0), m4 = new THREE.Matrix4(), f = {}, hp = V(0, 0, 0);
  const tW = [TL.scan, TL.fail1, TL.retry, TL.fail2, TL.crowd];
  const wide = { x: monotone(tW, [1.72, 1.66, 1.5, 0.98, 0.72]), y: monotone(tW, [0.86, 0.94, 0.9, 0.74, 0.7]), z: monotone(tW, [2.3, 2.46, 2.45, 2.3, 2.5]), ly: monotone(tW, [0.52, 0.56, 0.56, 0.58, 0.6]), lx: monotone(tW, [-0.02, 0.06, 0.05, 0.1, 0.08]) };
  // начало: макро на бирку, затем камера первой проскакивает под рамкой и оборачивается (не задевая стоек)
  const tM = [0, 0.34, 0.56, 0.78, 1].map((k) => lerp(TL.enter, TL.scan, k));
  const mac = { x: monotone(tM, [-1.8, -0.95, 0.15, 1.28, 1.72], { m1: 0 }), y: monotone(tM, [0.42, 0.47, 0.5, 0.64, 0.86], { m1: 0 }), z: monotone(tM, [0.52, 0.44, 0.34, 0.66, 2.3], { m1: 0 }) };
  const kC = [[TL.divert - 0.01, [SW - 3.3, 1.75, 2.6], [SW - 1.1, 0.02, -0.25]], [TL.switch - 0.1, [SW - 2.1, 1.95, 2.3], [SW + 0.55, 0.0, -0.45]], [lerp(TL.switch, TL.end, 0.42), [SW - 0.6, 1.65, 1.35], [SW + 3.4, 0.0, -3.6]], [TL.end, [SW + 1.5, 1.5, -0.75], [SW + 6.3, 0.02, -7.6]]];
  const chan = (i, j) => monotone(kC.map((k) => k[0]), kC.map((k) => k[i][j]), { m0: 0 });
  const camC = [1, 2].map((i) => [0, 1, 2].map((j) => chan(i, j)));

  function update(t) {
    const inA = t < TL.crowd;
    hall.update(t);
    for (const o of mates) o.m.visible = !inA;
    let fail = 0;
    if (inA) {
      const x = xA(t), vx = xA.d(t);
      const jolt = dampedCos(t - TL.fail1, 5, 9) + dampedCos(t - TL.fail2, 5, 9) + 0.7 * dampedCos(t - tBack, 5, 9);          // лента дёрнулась
      hero.matrix.makeTranslation(x, Y, 0).multiply(m4.makeRotationFromEuler(new THREE.Euler(0, 0.03 + 0.02 * wobble(t * 2, 4), 0.02 * jolt + 0.004 * wobble(t * 11, 5) * clamp(Math.abs(vx)))));
      hero.matrixWorldNeedsUpdate = true;
      tag.userData.pose({ alpha: 3.62 - 0.05 * clamp(vx, -1.5, 1.5), flutter: 0.05 + 0.1 * Math.abs(jolt), phase: t * 13 });
      lanes.scroll(x + 30);
      // лазеры: ищут → сходятся на бирке → гаснут при отказе; вторая попытка — нервнее
      const on1 = t < TL.fail1, try2 = t >= tBack - 0.1 && t < TL.fail2;
      const active = on1 ? 1 : try2 ? smooth(tBack - 0.1, tBack + 0.1, t) : Math.max(0, 1 - (t - (t < TL.fail2 ? TL.fail1 : TL.fail2)) / 0.12);
      const lock = on1 ? smooth(lerp(TL.scan, TL.fail1, 0.3), lerp(TL.scan, TL.fail1, 0.62), t) : smooth(tBack, lerp(tBack, TL.fail2, 0.35), t) * (0.82 + 0.18 * Math.sin(t * 17));
      portal.update(t, { active, lock, ok: 0, hero: { x, halfL: D.L / 2, halfW: D.W / 2, top: D.T + 0.008, tagX: x + D.L / 2 - 0.02 + (try2 ? 0.09 * Math.sin(t * 9) : 0.05 * Math.sin(t * 6)), tagZ: 0.03 } });
      fail = Math.max(pulses(t, TL.fail1, 1, Math.min(0.55, tBack - TL.fail1 + 0.1)), pulses(t, TL.fail2, 6, 0.46));
      const held = Math.max(fail, 0.28 * smooth(TL.fail2, TL.fail2 + 0.15, t));
      ledMat.color.setHex(P.idle).multiplyScalar(0.55 + 0.25 * active).lerp(new THREE.Color(P.red), smooth(0, 0.35, held));
      beaconMat.emissiveIntensity = 0.1 + 3.2 * held; bGlow.material.opacity = 0.95 * held; fGlow.material.opacity = 0.2 * held;
      alarm.position.set(0.3, Y + 1.0, 0.95); alarm.color.setHex(active > 0.5 ? 0xff3a22 : P.red);
      alarm.intensity = 2.1 * active * (1 - smooth(0.9, 1.8, Math.abs(x)) * 0.5) + 9 * held;
      drawDashes(t, t >= TL.fail1 && t < tBack || t >= TL.fail2 ? Math.max(0.3, fail) : 0, active > 0.5 && t > TL.scan - 0.4 ? t * 1.15 : 0);
      tag.userData.paper.emissiveIntensity = 0.1 + 0.16 * lock * active;

      // камера: макро на бирку → отходит, открывая рамку → вторая попытка: снова ближе
      hp.set(x + D.L / 2 + 0.06, Y + D.T + 0.03, 0.03);
      const e = ramp(TL.enter, TL.scan, t), k = smooth(0.4, 1, e), W1 = t < TL.scan ? mac : wide;
      cp.set(W1.x(t), Y + W1.y(t), W1.z(t));
      a.copy(hp).add(V(-0.05, -0.02, 0)); b.set(wide.lx(t), Y + wide.ly(t), 0); cl.copy(a).lerp(b, k);
      camera.fov = lerp(33, 36, k);
      const kick = 0.02 * (dampedCos(t - TL.fail1, 7, 8) + dampedCos(t - TL.fail2, 7, 8));
      cp.y += kick + 0.008 * wobble(t * 1.5, 8);
      key.position.set(cl.x - 2.2, 7.5, 5.0); key.target.position.set(cl.x, Y, 0);
    } else {
      portal.update(t, { active: 0.6, hero: null }); drawDashes(t, 0, 0);
      ledMat.color.setHex(P.idle).multiplyScalar(0.5); beaconMat.emissiveIntensity = 0.1; bGlow.material.opacity = fGlow.material.opacity = 0;
      const s = sC(t), u = t - TL.switch, fr = frameAt(path, s, f);
      frameMatrix(fr, hero.matrix);
      const bump = u > 0 ? dampedCos(u, 2.1, 4.5) : 0;
      hero.matrix.multiply(m4.makeRotationFromEuler(new THREE.Euler(0.03 * bump, 0.04 * wobble(t * 1.8, 4) - 0.06 * bump * (u > 0 ? 1 : 0), 0.004 * wobble(t * 10, 5)))); hero.matrixWorldNeedsUpdate = true;
      tag.userData.pose({ alpha: 3.62, flutter: 0.06 + 0.1 * Math.abs(bump), phase: t * 11 });
      tag.userData.paper.emissiveIntensity = 0.12;
      lanes.scroll(s);
      for (const o of mates) { const x = SW - 0.35 + v1 * u + o.off; o.m.position.set(x, Y, 0); o.m.visible = x > -23 && x < 25; }
      hp.setFromMatrixPosition(hero.matrix);
      // красная метка «без имени» гаснет, дальше чемодан едет в тёплый свет
      const red = 1 - smooth(TL.switch + 0.2, lerp(TL.switch, TL.end, 0.55), t);
      alarm.color.setHex(P.red); alarm.position.set(hp.x, hp.y + 0.95, hp.z + 0.25); alarm.intensity = 5.5 * red * (0.72 + 0.28 * Math.sin(t * 7));
      camera.fov = lerp(40, 38, smooth(TL.divert, TL.end, t));
      cp.set(camC[0][0](t), Y + camC[0][1](t), camC[0][2](t)); cl.set(camC[1][0](t), Y + camC[1][1](t), camC[1][2](t));
      cp.y += 0.012 * wobble(t * 1.1, 8);
      key.position.set(hp.x - 3.5, 8, hp.z + 5); key.target.position.set(hp.x + 1, Y, hp.z);
    }
    // стрелка
    const on = ease.inOut2(ramp(TL.switch - 0.78, TL.switch - 0.3, t)) * (1 - ease.inOut2(ramp(TL.switch + 1.0, TL.switch + 1.5, t))), hit = dampedCos(t - TL.switch + 0.3, 6, 9);
    arm.rotation.y = angOn * on + 0.02 * hit;
    armLed.material.color.setHex(on > 0.02 && on < 0.98 ? 0xffe08a : 0xffb640); armGlow.material.opacity = 0.35 + 0.4 * on;
    warm.intensity = 30 + 1.2 * wobble(t * 0.9, 21);
    camera.position.copy(cp); camera.up.set(0, 1, 0); camera.lookAt(cl); camera.updateProjectionMatrix();
    return { vignette: 0.48, flash: inA ? 0.05 * fail : 0, flashColor: P.red };
  }
  return { scene, camera, update, info: hall.counts };
}
