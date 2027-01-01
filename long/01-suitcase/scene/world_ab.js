// Мир A+B: стойка регистрации → шторки → (монтажный стык) → поездка «глазами чемодана» по техэтажу.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { makeFrames, frameAt, frameMatrix, spaced, sweep, straightFrames } from 'kit/sweep.js';
import { clamp, lerp, smooth, ramp, monotone, solve, wobble, dampedCos, mulberry32, ease } from 'kit/util.js';
import { shared, makeSuitcase, makeBag, makeFlaps, simulateFlaps, flapContact, makeGlow, COLORS, std, shadowed } from './props.js';
import { LaneSet, buildHall } from './conveyor.js';
import { makeScannerPortal } from './world_scan.js';
import * as TX from './textures.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

// ------------------------------- параметры сцен A и B -------------------------------
export const AB = {
  beltY: 0.5,               // высота ленты у стойки
  hallFloor: -6.5,          // пол техэтажа (зал ниже терминала)
  startX: -2.15,            // где лежит чемодан в первом кадре (стена — x = 0)
  hold: 0.3,                // сек до того, как лента тронется
  openW: 1.14, openH: 0.8,  // проём в стене
  moduleStep: 3.3,          // шаг стоек регистрации вдоль стены
  fovA: 40, fovPov: 70,
  pov: { back: 0.38, up: 0.31, pitch: 0.2, lookAhead: 4.5 },   // камера «глазами чемодана»
  bankGain: 1.35, bankMax: 0.3,
  gantryStep: 3.2,          // шаг рамок с лампами над лентой
  // путь чемодана: стойка → стена (x=0) → тоннель → спуск → вираж вправо → прямая со слиянием → рамка сканера
  path: [[-4, 0.5, 0], [-2, 0.5, 0], [0, 0.5, 0], [2, 0.5, 0], [3.4, 0.46, 0], [4.8, 0.15, 0], [7.5, -0.75, 0], [10.2, -1.62, 0], [11.8, -1.95, 0.05],
    [13.4, -2.0, 0.5], [15.4, -2.0, 1.9], [16.8, -2.0, 3.9], [17.5, -2.0, 6.4], [18.0, -2.0, 9], [18.0, -2.0, 12], [18.0, -2.0, 16], [18.0, -2.0, 22], [18.0, -2.0, 28], [18.0, -2.0, 36]],
  feeder: [[27, -2, -8], [24, -2, 0], [21.4, -2, 6.5], [19.7, -2, 10.8], [18.65, -2, 13.6], [18.0, -2, 15.6], [18.0, -2, 17]],
  portalZ: 27.5,            // где на финальной прямой стоит рамка сканера
  // камера сцены A: [x, высота над лентой, z] для восьми ключей (см. tA); в монтаж идёт отрезок flaps − 0,28 … flaps + 1,72
  camA: [[-1.0, 0.36, 1.58], [-1.4, 0.56, 1.5], [-1.72, 0.72, 1.0], [-1.62, 0.63, 0.86], [-1.34, 0.52, 0.7], [-1.12, 0.46, 0.56], [-1.0, 0.43, 0.46], [-0.28, 0.36, 0.03]],
};

export function buildWorldAB({ TL, env, aspect }) {
  const { mat } = shared();
  const P = AB, rng = mulberry32(21);
  const scene = new THREE.Scene();
  scene.environment = env;
  const camera = new THREE.PerspectiveCamera(P.fovA, aspect, 0.05, 260);

  // ---------- путь и его кадры (с креном в виражах) ----------
  const curve = new THREE.CatmullRomCurve3(P.path.map((p) => V(...p)), false, 'centripetal');
  const pts = spaced(curve, 0.2);
  let frames = makeFrames(pts);
  {
    const n = frames.length, yaw = frames.map((f) => Math.atan2(f.t.z, f.t.x));
    const kap = frames.map((f, i) => { const a = Math.max(0, i - 5), b = Math.min(n - 1, i + 5); return (yaw[b] - yaw[a]) / (frames[b].s - frames[a].s); });
    const sm = kap.map((_, i) => { let s = 0, c = 0; for (let j = Math.max(0, i - 10); j <= Math.min(n - 1, i + 10); j++) { s += kap[j]; c++; } return s / c; });
    let i = 0;
    frames = makeFrames(pts, { bank: () => clamp(sm[i++] * P.bankGain, -P.bankMax, P.bankMax) });
  }
  const sAtX = (x) => { const i = frames.findIndex((f) => f.p.x >= x); return frames[i].s - (frames[i].p.x - x); };
  const sAtZ = (z) => { const i = frames.findIndex((f) => f.p.z >= z); return frames[i].s - (frames[i].p.z - z); };
  const sWall = sAtX(0), sCurtain = sWall + 0.06, sTunnelEnd = sAtX(2.4), sPortalGate = sAtZ(P.portalZ);
  const hero = makeSuitcase({ hero: true });
  hero.matrixAutoUpdate = false;
  scene.add(hero);
  const D = hero.userData.dims;

  // ---------- кинематика чемодана ----------
  const hold = Math.min(P.hold, TL.flaps * 0.2);
  const sStart = sAtX(P.startX);
  // A: трогается → носом в шторки ровно в TL.flaps → уезжает в тёмный тоннель
  const sHit = sCurtain - D.nose, F = TL.flaps;
  const sA = monotone([0, hold, F - Math.min(1, F * 0.4), F, F + 0.35, F + 0.8, F + 1.3, F + 2.2], [sStart, sStart, lerp(sStart, sHit, 0.26), sHit, sHit + 0.6, sHit + 1.5, sWall + 1.7, sWall + 1.85], { m0: 0 });
  // B: выезд из тоннеля в TL.pov → к рамке сканера в TL.portal
  const sB = monotone([TL.pov - 0.6, TL.pov, TL.portal], [sWall + 0.55, sWall + 1.5, sPortalGate - 1.4], { extrapolate: true });
  const heroS = (t) => (t < TL.pov ? sA(t) : sB(t));
  const heroV = (t) => (t < TL.pov ? sA.d(t) : sB.d(t));

  // ---------- свет ----------
  const hemi = new THREE.HemisphereLight(0xffffff, 0x777777, 1);
  const key = new THREE.DirectionalLight(0xffffff, 2);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0004; key.shadow.normalBias = 0.02;
  const lamp = new THREE.PointLight(0xffd9a0, 0, 7, 1.6);          // «проносящиеся» лампы над лентой
  scene.add(hemi, key, key.target, lamp);
  scene.fog = new THREE.Fog(0xe9dfd0, 14, 60);
  scene.background = new THREE.Color(0xe9dfd0);
  const LOOK = {
    terminal: { fog: new THREE.Color(0xe3e6ea), near: 16, far: 70, hemiSky: new THREE.Color(0xffffff), hemiGround: new THREE.Color(0x8f9299), hemiI: 1.1, key: new THREE.Color(0xffedd6), keyI: 2.6, off: V(-3.2, 6.5, 4.2), env: 0.75, shadow: 5 },
    hall: { fog: new THREE.Color(0x0c1626), near: 7, far: 78, hemiSky: new THREE.Color(0x7d9fe0), hemiGround: new THREE.Color(0x1a1a28), hemiI: 0.85, key: new THREE.Color(0xffdcae), keyI: 1.55, off: V(-5, 11, -4), env: 0.32, shadow: 16 },
  };

  // =================================== ТЕРМИНАЛ ===================================
  const terminal = new THREE.Group();
  scene.add(terminal);
  const lanesT = new LaneSet();
  {
    const wallMat = std(0xd6d9de, 0.8), trim = std(0x8e959f, 0.5), wood = std(0xc08a55, 0.55), deskMat = std(0xb4bac3, 0.5);
    const openTop = P.beltY + P.openH, zs = [-1, 0, 1, 2, 3, 4, 5].map((k) => k * P.moduleStep), wallH = 4.6, z0 = -7, z1 = 24;
    const box = (w, h, d, m, x, y, z, cast = true) => { const b = shadowed(new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m), cast); b.position.set(x, y, z); terminal.add(b); return b; };
    // стена с проёмами
    box(0.3, wallH - openTop - 0.05, z1 - z0, wallMat, 0.15, (wallH + openTop + 0.05) / 2, (z0 + z1) / 2, false);
    const hw = P.openW / 2 + 0.05;                                        // край выреза спрятан за рамкой
    let prev = z0;
    for (const z of [...zs, null]) {
      const a = prev, b = z === null ? z1 : z - hw;
      box(0.3, openTop + 0.05, b - a, wallMat, 0.15, (openTop + 0.05) / 2, (a + b) / 2, false);
      if (z !== null) { box(0.3, P.beltY - 0.2, P.openW, wallMat, 0.15, (P.beltY - 0.2) / 2, z, false); prev = z + hw; }
    }
    box(0.02, 0.025, z1 - z0, std(0xb3b8c0, 0.7), -0.005, 2.3, (z0 + z1) / 2, false);                              // шов панелей
    box(0.06, 0.12, z1 - z0, std(0xbfc4cb, 0.7), -0.03, 0.06, (z0 + z1) / 2, false);
    // пол и потолок
    const tile = TX.tileTexture(); tile.repeat.set(35, 25);
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(70, 50), new THREE.MeshStandardMaterial({ map: tile, roughness: 0.28, metalness: 0.0 }));
    floor.rotation.x = -Math.PI / 2; floor.position.set(-35, 0, 8); floor.receiveShadow = true; terminal.add(floor);
    const ceil = new THREE.Mesh(new THREE.PlaneGeometry(70, 50), std(0xd9dbde, 0.9)); ceil.rotation.x = Math.PI / 2; ceil.position.set(-35, wallH + 1.2, 8); terminal.add(ceil);
    const panels = new THREE.InstancedMesh(new THREE.BoxGeometry(2.2, 0.05, 0.5), new THREE.MeshBasicMaterial({ color: 0xfffbf0, toneMapped: false }), 40);
    const m4 = new THREE.Matrix4(); let pi = 0;
    for (let i = 0; i < 5; i++) for (let j = 0; j < 8; j++) panels.setMatrixAt(pi++, m4.makeTranslation(-3 - i * 5, wallH + 1.15, -4 + j * 3.6));
    terminal.add(panels);
    // дальние окна
    const win = TX.windowTexture(); win.repeat.set(5, 1);
    const glass = new THREE.Mesh(new THREE.PlaneGeometry(50, wallH + 1.2), new THREE.MeshBasicMaterial({ map: win, toneMapped: false, fog: true }));
    glass.position.set(-25, (wallH + 1.2) / 2, z1 + 0.5); glass.rotation.y = Math.PI; terminal.add(glass);
    const win2 = TX.windowTexture(); win2.repeat.set(5, 1);
    const glass2 = new THREE.Mesh(new THREE.PlaneGeometry(50, wallH + 1.2), new THREE.MeshBasicMaterial({ map: win2, toneMapped: false }));
    glass2.position.set(-34, (wallH + 1.2) / 2, 8); glass2.rotation.y = Math.PI / 2; terminal.add(glass2);

    // модули регистрации: лента + рамка проёма + шторки + стойка
    const brushV = TX.brushedTexture('v'), brushU = TX.brushedTexture('u');
    const steelV = new THREE.MeshStandardMaterial({ color: 0xcfd1d6, map: brushV, roughness: 0.42, metalness: 0.35 }), steelU = steelV.clone(), steelBeam = steelV.clone(); steelU.map = brushU;
    steelBeam.map = brushU.clone(); steelBeam.map.repeat.set(0.8, 5);      // у балки развёртка в метрах
    const darkIn = new THREE.MeshBasicMaterial({ color: 0x0a0a0c, fog: false });
    for (let k = -1; k <= 5; k++) box(0.012, wallH, 0.014, std(0xa9a6aa, 0.8), -0.003, wallH / 2, (k + 0.5) * P.moduleStep, false);     // вертикальные швы панелей
    const signs = [TX.signTexture('bag'), TX.signTexture('arrow')];
    zs.forEach((z, k) => {
      if (z !== 0) lanesT.add(straightFrames(V(-4, P.beltY, z), V(0.3, P.beltY, z)), { width: 1.0, guard: 0.07, skirt: 0.12 });
      box(4.0, P.beltY - 0.12, 1.16, steelU, -2.0, (P.beltY - 0.12) / 2, z);                     // тумба под лентой — сталь
      box(0.05, 0.1, 1.16, std(0x16171a, 0.6), -3.98, P.beltY - 0.05, z);
      // рамка проёма: матовая сталь, скруглённый профиль (две стойки + перекладина)
      const FT = 0.1, FD = 0.2, FX = -0.035;
      const bar = (w, h, d, x, y, zz, m) => { const b = shadowed(new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 3, 0.007), m)); b.position.set(x, y, zz); terminal.add(b); };
      for (const sgn of [-1, 1]) bar(FD, openTop, FT, FX, openTop / 2, z + sgn * (P.openW / 2 + FT / 2), steelV);   // стойки до пола
      const bw = P.openW / 2 + FT - 0.006, bh = FT - 0.006, br = 0.062, bs = new THREE.Shape();                   // балка со скруглёнными верхними углами
      bs.moveTo(-bw, 0.006); bs.lineTo(bw, 0.006); bs.lineTo(bw, bh - br); bs.absarc(bw - br, bh - br, br, 0, Math.PI / 2, false); bs.lineTo(-bw + br, bh); bs.absarc(-bw + br, bh - br, br, Math.PI / 2, Math.PI, false); bs.lineTo(-bw, 0.006);
      const beam = shadowed(new THREE.Mesh(new THREE.ExtrudeGeometry(bs, { depth: FD - 0.012, bevelEnabled: true, bevelThickness: 0.006, bevelSize: 0.006, bevelSegments: 3, curveSegments: 10 }).rotateY(-Math.PI / 2), steelBeam));
      beam.position.set(FX + FD / 2 - 0.006, openTop, z); terminal.add(beam);
      // тёмные откосы за шторками: когда полосы разлетаются, за ними чернота, а не светлый торец стены
      for (const sgn of [-1, 1]) { const q = new THREE.Mesh(new THREE.PlaneGeometry(0.27, P.openH + 0.1), darkIn); q.position.set(0.175, P.beltY + P.openH / 2, z + sgn * (P.openW / 2 + 0.002)); q.rotation.y = sgn > 0 ? Math.PI : 0; terminal.add(q); }
      const lid = new THREE.Mesh(new THREE.PlaneGeometry(0.27, P.openW + 0.02), darkIn); lid.rotation.x = Math.PI / 2; lid.position.set(0.175, openTop + 0.002, z); terminal.add(lid);
      const sign = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.45), new THREE.MeshBasicMaterial({ map: signs[k % 2], toneMapped: false }));
      sign.position.set(-0.02, 2.75, z); sign.rotation.y = -Math.PI / 2; terminal.add(sign);
      if (z !== 0) { const fl = makeFlaps({ width: P.openW, height: P.openH, count: 9, seed: 40 + k }); fl.position.set(0.06, openTop, z); terminal.add(fl); }
      // стойка — по дальнюю от камеры сторону ленты; ближнюю к нашей ленте пропускаем: там ходит камера
      if (z === P.moduleStep) return;
      const dz = z - P.moduleStep / 2;
      const desk = shadowed(new THREE.Mesh(new RoundedBoxGeometry(1.9, 1.02, 1.5, 4, 0.08), deskMat)); desk.position.set(-2.55, 0.51, dz); terminal.add(desk);
      const top = shadowed(new THREE.Mesh(new RoundedBoxGeometry(2.0, 0.07, 1.62, 3, 0.03), wood)); top.position.set(-2.55, 1.05, dz); terminal.add(top);
      box(1.92, 0.16, 1.52, trim, -2.55, 0.72, dz, false);
      const mon = shadowed(new THREE.Mesh(new RoundedBoxGeometry(0.06, 0.34, 0.5, 2, 0.02), mat.charcoal)); mon.position.set(-2.2, 1.36, dz + 0.1); mon.rotation.y = 0.25; terminal.add(mon);
      box(0.05, 0.14, 0.05, mat.charcoal, -2.2, 1.14, dz + 0.1);
      const printer = shadowed(new THREE.Mesh(new RoundedBoxGeometry(0.3, 0.18, 0.26, 2, 0.03), std(0x4b5261, 0.5))); printer.position.set(-2.9, 1.18, dz - 0.45); terminal.add(printer);
    });
    lanesT.mats.steel.color.setHex(0xa8abb1);
    terminal.add(lanesT.build());
    // табло весов у нашей ленты (только цифры)
    const scale = TX.makeScaleDisplay();
    const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.36, 0.16), new THREE.MeshBasicMaterial({ map: scale.texture, toneMapped: false }));
    const house = shadowed(new THREE.Mesh(new RoundedBoxGeometry(0.42, 0.22, 0.07, 2, 0.02), mat.charcoal));
    house.position.set(-2.1, 1.22, -(P.moduleStep / 2 - 0.78)); scr.position.set(-2.1, 1.22, -(P.moduleStep / 2 - 0.82));
    terminal.add(house, scr);
    terminal.userData.scale = scale;
    // чужой чемодан на соседней ленте — для жизни в глубине кадра
    const other = makeBag('suitcase', { color: COLORS.bags[0], scale: 1.05 }); terminal.add(other); terminal.userData.other = other;
    // столбики ограждения очереди
    const postGeo = new THREE.CylinderGeometry(0.03, 0.03, 0.95, 10), baseGeo = new THREE.CylinderGeometry(0.16, 0.18, 0.04, 16), postMat = std(0xc9ced6, 0.25, 0.9);
    for (let k = 0; k < 6; k++) {
      const x = -5.2, z = -2 + k * 2.2;
      const p = shadowed(new THREE.Mesh(postGeo, postMat)); p.position.set(x, 0.5, z); terminal.add(p);
      const b = shadowed(new THREE.Mesh(baseGeo, postMat)); b.position.set(x, 0.02, z); terminal.add(b);
      if (k < 5) box(0.03, 0.06, 2.2, std(0x1f3a5f, 0.7), x, 0.9, z + 1.1, false);
    }
  }
  // наши шторки
  const flaps = makeFlaps({ width: P.openW, height: P.openH, count: 9, seed: 3 });
  flaps.position.set(0.06, P.beltY + P.openH, 0);
  scene.add(flaps);
  const flapLen = P.openH * 0.975, flapInfo = flapContact(0, 0, D.T + 0.01, P.openH, flapLen);
  const tRelease = solve((t) => sA(t) - D.L / 2 - 0.05 - sCurtain, flapInfo.reach, TL.flaps, TL.flaps + 4);
  const swingAt = simulateFlaps(flaps.userData.strips, (st, t) => {
    const az = Math.abs(st.z);
    if (az > D.W / 2 + 0.03) return -Infinity;                       // крайние полосы чемодан не задевает — их тянут соседи
    const c = flapContact(sA(t) + (az < 0.135 ? D.nose : D.L / 2 + 0.01) - sCurtain, sA(t) - D.L / 2 - 0.05 - sCurtain, D.T + 0.01, P.openH, st.len);
    return c.contact ? c.theta : -Infinity;
  }, { t0: TL.flaps - 0.2, t1: TL.pov, freq: 1.4, damp: 1.5, couple: 9, kick: 2.4 });

  // тёмный короб-тоннель за стеной (неосвещаемый — внутри всегда темно)
  const tunnelMat = new THREE.MeshBasicMaterial({ color: 0x05070b, side: THREE.BackSide, fog: false }), noFace = new THREE.MeshBasicMaterial({ visible: false });
  const tunnel = new THREE.Mesh(new THREE.BoxGeometry(2.1, 1.1, 1.36), [noFace, noFace, tunnelMat, tunnelMat, tunnelMat, tunnelMat]);   // торцы открыты
  tunnel.position.set(0.3 + 1.05, P.beltY + 0.43, 0);
  const tunnelShell = shadowed(new THREE.Mesh(new THREE.BoxGeometry(2.12, 1.14, 1.42), std(0x2b3444, 0.6, 0.4)));
  tunnelShell.position.copy(tunnel.position);
  const tunnelCap = new THREE.Mesh(new THREE.PlaneGeometry(1.36, 1.1), new THREE.MeshBasicMaterial({ color: 0x05070b, fog: false }));   // задняя стенка: пока смотрим из терминала, за шторками чернота
  tunnelCap.position.set(2.39, P.beltY + 0.43, 0); tunnelCap.rotation.y = -Math.PI / 2;
  scene.add(tunnel, tunnelCap);
  for (let k = 0; k < 7; k++) {                                      // «глубина»: полупрозрачная чернота — чемодан тает в темноте тоннеля
    const veil = new THREE.Mesh(new THREE.PlaneGeometry(1.3, 1.06), new THREE.MeshBasicMaterial({ color: 0x050608, transparent: true, opacity: 0.43, depthWrite: false, fog: false }));
    veil.position.set(0.5 + k * 0.2, P.beltY + 0.53, 0); veil.rotation.y = -Math.PI / 2; veil.renderOrder = 10 - k; terminal.add(veil);
  }

  // =================================== ТЕХЭТАЖ ===================================
  const hallG = new THREE.Group();
  scene.add(hallG);
  hallG.add(tunnelShell);
  const lanesH = new LaneSet();
  const sJoinA = sAtZ(11.4), sJoinB = sAtZ(16.2);
  const sub = (a, b) => frames.filter((f) => f.s >= a - 0.01 && f.s <= b + 0.01);
  const heroLaneOpts = { width: 1.0, guard: 0.14, legs: { floorY: P.hallFloor, every: 3.2 } };
  // лента у стойки — тот же путь, низкие борта
  const laneHeroT = new LaneSet();
  laneHeroT.add(sub(0, sWall + 2.2), { width: 1.0, guard: 0.07, skirt: 0.12 });
  laneHeroT.mats.steel.color.setHex(0xa8abb1);
  terminal.add(laneHeroT.build());
  lanesH.add(sub(sWall + 0.3, sJoinA), { ...heroLaneOpts, hazard: [[sAtX(3.0), sAtX(5.4)], [sAtX(12.2), sAtZ(7.5)]] });
  lanesH.add(sub(sJoinA, sJoinB), { ...heroLaneOpts, left: false });
  lanesH.add(sub(sJoinB, frames[frames.length - 1].s), heroLaneOpts);
  // питающая линия слева, вливается в нашу
  const feederPts = spaced(new THREE.CatmullRomCurve3(P.feeder.map((p) => V(...p)), false, 'centripetal'), 0.25);
  const feeder = makeFrames(feederPts), feederLen = feeder[feeder.length - 1].s;
  lanesH.add(feeder.filter((f) => f.p.x > 19.12), { width: 1.0, guard: 0.14, legs: { floorY: P.hallFloor, every: 3.2 } });
  const plate = shadowed(new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.05, 4.4), mat.steelDark)); plate.position.set(18.95, -2.035, 13.4); hallG.add(plate);
  // соседние линии на нашем уровне и над головой
  const extra = [
    { a: V(16.5, -1.2, 40), b: V(16.5, -1.2, 9.5), speed: 2.2, n: 6 },       // справа, навстречу
    { a: V(14.8, -2.6, 9), b: V(14.8, -2.6, 40), speed: 2.6, n: 5 },         // справа ниже, попутно, медленнее нас
    { a: V(20.4, -3.8, 8.5), b: V(20.4, -2.0, 15.5), speed: 2.4, n: 1 },     // подъём слева
    { a: V(20.4, -2.0, 15.5), b: V(20.4, -2.0, 40), speed: 2.4, n: 4 },
    { a: V(8.6, 2.5, -16), b: V(8.6, 2.5, 16), speed: 2.0, n: 6 },           // мост над спуском
    { a: V(4, 0.95, 17.6), b: V(32, 0.95, 17.6), speed: 2.0, n: 5 },         // мост над финальной прямой
    { a: V(12.5, -0.4, -5.5), b: V(-2, -0.4, -5.5), speed: 1.8, n: 3 },      // слева от спуска
    { a: V(2, -1.5, 5.2), b: V(13, -1.5, 5.2), speed: 1.8, n: 3 },           // справа от спуска
  ];
  for (const e of extra) lanesH.add(straightFrames(e.a, e.b), { width: 1.0, guard: 0.14, legs: { floorY: P.hallFloor, every: 3.6 } });
  hallG.add(lanesH.build());

  // рамки с лампами, кабельные лотки и трубы над нашей лентой
  const gantries = [], boxesI = [];
  {
    const f = {}, s0 = sAtX(5.5), sEnd = frames[frames.length - 1].s - 1;
    for (let s = s0; s < sEnd; s += P.gantryStep) {
      frameAt(frames, s, f);
      if (Math.abs(f.p.z - 17.6) < 1.2 || (f.p.z > 11 && f.p.z < 16.5)) { gantries.push({ s, skip: true }); continue; }
      const side = V(f.r.x, 0, f.r.z).normalize(), yaw = Math.atan2(-f.t.z, f.t.x), top = f.p.y + 2.2;
      for (const k of [-1, 1]) boxesI.push({ p: V(f.p.x, f.p.y + 1.0, f.p.z).addScaledVector(side, k * 0.82), s: V(0.07, 2.5, 0.07), yaw });
      boxesI.push({ p: V(f.p.x, top, f.p.z), s: V(0.09, 0.09, 1.78), yaw });
      gantries.push({ s, p: V(f.p.x, top - 0.13, f.p.z), yaw });
    }
    const im = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), std(0x3d4a5e, 0.5, 0.6), boxesI.length);
    const q = new THREE.Quaternion(), m4 = new THREE.Matrix4(), Y = V(0, 1, 0);
    boxesI.forEach((b, i) => { q.setFromAxisAngle(Y, b.yaw); im.setMatrixAt(i, m4.compose(b.p, q, b.s)); });
    im.castShadow = true; hallG.add(im);
    const real = gantries.filter((g) => !g.skip);
    const tubes = new THREE.InstancedMesh(new THREE.BoxGeometry(0.1, 0.06, 1.1), new THREE.MeshBasicMaterial({ color: 0xfff0cc, toneMapped: false }), real.length);
    real.forEach((g, i) => { q.setFromAxisAngle(Y, g.yaw); tubes.setMatrixAt(i, m4.compose(g.p, q, V(1, 1, 1))); });
    hallG.add(tubes);
    hallG.add(new THREE.Points(new THREE.BufferGeometry().setFromPoints(real.map((g) => g.p)), new THREE.PointsMaterial({ map: shared().tex.glow, color: 0xffd9a0, size: 2.4, sizeAttenuation: true, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false })));
    const trayFrames = sub(sAtX(2.6), sEnd);
    const tray = new THREE.Mesh(sweep(trayFrames, [[-0.7, 2.5], [-0.7, 2.38], [-0.32, 2.38], [-0.32, 2.5]]), std(0x2d3848, 0.6, 0.5, { side: THREE.DoubleSide }));
    const pipe = new THREE.Mesh(sweep(trayFrames, [[0.3, 2.42], [0.42, 2.42], [0.42, 2.36], [0.3, 2.36], [0.3, 2.42]]), std(0x8c3b32, 0.5, 0.2, { side: THREE.DoubleSide }));
    const pipe2 = new THREE.Mesh(sweep(trayFrames, [[0.52, 2.44], [0.62, 2.44], [0.62, 2.36], [0.52, 2.36], [0.52, 2.44]]), std(0x54708f, 0.5, 0.4, { side: THREE.DoubleSide }));
    hallG.add(tray, pipe, pipe2);
  }
  // зал вокруг: нижние уровни, колонны, лампы, сотни сумок
  const keep = [];
  for (let s = sWall; s < frames[frames.length - 1].s; s += 1.5) { const f = frameAt(frames, s); keep.push(new THREE.Box3(V(f.p.x - 0.9, f.p.y - 0.8, f.p.z - 0.9), V(f.p.x + 0.9, f.p.y + 2.8, f.p.z + 0.9))); }
  for (const e of extra) for (let k = 0; k <= 10; k++) { const p = e.a.clone().lerp(e.b, k / 10); keep.push(new THREE.Box3(V(p.x - 0.7, p.y - 0.4, p.z - 0.7), V(p.x + 0.7, p.y + 0.6, p.z + 0.7))); }
  for (const p of feederPts) keep.push(new THREE.Box3(V(p.x - 0.8, p.y - 0.5, p.z - 0.8), V(p.x + 0.8, p.y + 1, p.z + 0.8)));
  keep.push(new THREE.Box3(V(-8, -8, -10), V(0.5, 6, 26)));       // под терминалом линий нет
  const hall = buildHall({
    seed: 7, floorY: P.hallFloor, cx: 20, cz: 14, sizeX: 132, sizeZ: 132, keepOut: keep, lampY: 9.6, columnH: 13, speed: 1.8, ramps: 18,
    levels: [{ y: 0.9, axis: 'x', spacing: 5.2, width: 1.0 }, { y: 2.7, axis: 'z', spacing: 6.3, width: 1.0 }],
  });
  hallG.add(hall.group);

  // детальные чужие сумки рядом с камерой
  const near = [];
  const addNear = (kind, color, scale, pos) => { const b = makeBag(kind, { color, scale }); b.matrixAutoUpdate = false; hallG.add(b); near.push({ b, pos }); return b; };
  const onHero = (ds) => (t, out) => frameMatrix(frameAt(frames, sB(t) + ds), out);
  addNear('suitcase', COLORS.bags[1], 1.0, onHero(5.6));
  addNear('duffel', COLORS.bags[2], 1.05, onHero(11.2));
  addNear('backpack', COLORS.bags[4], 1.0, onHero(16.5));
  const tJoin = solve(sB, sJoinB + 0.8, TL.pov, TL.portal), vJoin = sB.d(tJoin), sFeedEnd = sAtZ(17);
  const onFeeder = (gap) => (t, out) => {
    const d = feederLen + (t - tJoin) * vJoin + gap;
    return frameMatrix(d <= feederLen ? frameAt(feeder, d) : frameAt(frames, sFeedEnd + (d - feederLen)), out);
  };
  addNear('suitcase', COLORS.bags[3], 0.95, onFeeder(2.9));
  addNear('box', COLORS.bags[6], 1.0, onFeeder(8.4));
  addNear('suitcase', COLORS.bags[5], 1.1, onFeeder(-7.5));
  const kinds = ['suitcase', 'duffel', 'backpack', 'box', 'suitcase'];
  extra.forEach((e, ei) => {
    const fr = straightFrames(e.a, e.b), len = fr[1].s;
    for (let k = 0; k < e.n; k++) {
      const s0 = ((k + rng.range(0.2, 0.8)) / e.n) * len;
      addNear(kinds[(ei + k) % 5], COLORS.bags[(ei * 3 + k) % COLORS.bags.length], rng.range(0.9, 1.1), (t, out) => frameMatrix(frameAt(fr, (s0 + e.speed * t) % len), out));
    }
  });

  // рамка сканера в конце прямой — в неё влетаем под вспышку
  const gate = makeScannerPortal();
  { const f = frameAt(frames, sPortalGate); gate.group.position.copy(f.p); gate.group.rotation.y = Math.atan2(-f.t.z, f.t.x); }
  hallG.add(gate.group);

  // ---------- камера сцены A: ключи положения ----------
  // Камера стоит со стороны пассажира (+Z): чемодан уходит слева направо, как на иллюстрациях-соседях по монтажу.
  // Ключи: старт → перед шторками (догоняем чемодан) → чемодан наполовину внутри → полосы «хлопают» перед объективом → уход в темноту.
  const gapA = TL.pov - TL.flaps;
  const tA = [0, TL.flaps * 0.55, TL.flaps - Math.min(0.28, TL.flaps * 0.2), TL.flaps + 0.02, TL.flaps + Math.min(0.45, gapA * 0.15), TL.flaps + Math.min(0.9, gapA * 0.3), Math.max(TL.flaps + gapA * 0.5, TL.pov - 0.5), TL.pov];
  const camK = {
    x: monotone(tA, AB.camA.map((k) => k[0])),
    y: monotone(tA, AB.camA.map((k) => k[1] + P.beltY)),
    z: monotone(tA, AB.camA.map((k) => k[2])),
  };
  const m4 = new THREE.Matrix4(), tmpF = {}, look = V(0, 0, 0), upV = V(0, 1, 0), col = new THREE.Color();

  // =================================== обновление кадра ===================================
  function update(t) {
    const inPov = t >= TL.pov;
    const s = heroS(t), v = heroV(t), f = frameAt(frames, s, tmpF);
    const L = inPov ? LOOK.hall : LOOK.terminal;
    terminal.visible = !inPov; hallG.visible = inPov; tunnel.visible = true; tunnelCap.visible = !inPov; flaps.visible = true;

    // чемодан: положение на пути + живые покачивания
    frameMatrix(f, hero.matrix);
    const jerk = dampedCos(t - hold, 2.4, 3.2) * (t > hold ? 1 : 0);            // лента дёрнулась — чемодан качнулся
    const vn = clamp(v / 6);
    const rot = new THREE.Euler(wobble(t * 9, 1) * 0.012 * vn, wobble(t * 3.1, 2) * 0.05 * vn + (inPov ? 0 : -0.04), -jerk * 0.05 + wobble(t * 11, 3) * 0.008 * vn + (inPov ? 0 : 0.035 * Math.sin(22 * Math.max(0, t - TL.flaps)) * Math.exp(-5 * Math.max(0, t - TL.flaps))));
    hero.matrix.multiply(m4.makeRotationFromEuler(rot));
    hero.matrixWorldNeedsUpdate = true;
    for (const w of hero.userData.wheels) w.rotation.z = -dampedCos(t - hold, 0.0, 0.5) * 6 - v * 0.3;
    // бирка: висит → полосы шторок перекидывают её на крышку → трепещет на скорости
    const flip = ease.inOut2(ramp(TL.flaps + 0.02, TL.flaps + 0.42, t));
    const swing = t > hold ? -0.5 * Math.exp(-1.5 * (t - hold)) * Math.sin(7.5 * (t - hold)) : 0;
    hero.userData.tag.userData.pose(inPov
      ? { alpha: 4.5 - 0.18 * vn + 0.06 * wobble(t * 5, 7), curl: 0.32, flutter: 0.1 + 0.3 * vn, phase: t * 27, minY: hero.userData.tagFloor }
      : { alpha: lerp(swing, 4.62, flip), curl: lerp(0.1, 0.12, flip), flutter: 0.03, phase: t * 6, minY: flip > 0.6 ? hero.userData.tagFloor : null });

    // шторки: толкает чемодан, потом затухающие качания; в конце A — расступаются перед камерой
    const pushCam = ease.in2(ramp(TL.pov - 0.42, TL.pov, t));
    flaps.userData.setAngles((st) => {
      if (inPov) return 0.05 * Math.sin(t * 2 + st.phase);
      const sw = swingAt(st.k, t);
      return {
        th: sw.th + 0.012 * Math.sin(t * 1.9 + st.phase) + pushCam * 1.05 * Math.exp(-(st.z * st.z) / 0.09),
        whip: clamp(-0.05 * sw.om, -0.6, 0.6),                       // кончик отстаёт — резина хлещет
        twist: 0.14 * sw.th + st.side * clamp(0.35 * sw.th + 0.05 * sw.om, -0.75, 0.75),
        fan: st.side * 0.16 * clamp(Math.abs(sw.th) * 1.1, 0, 1.2) * (0.35 + 1.5 * Math.abs(st.z)),
      };
    });

    // чужие сумки и ленты
    if (inPov) { for (const n of near) { n.pos(t, n.b.matrix); n.b.matrixWorldNeedsUpdate = true; } hall.update(t); lanesH.scroll(s); gate.update(t, { active: true, heroX: null }); }
    else {
      laneHeroT.scroll(s - sStart); lanesT.scroll(clamp(t - hold, 0, 99) * 0.8);
      const o = terminal.userData.other; o.position.set(-3.6 + ((t * 0.8) % 3.2), P.beltY, -P.moduleStep); o.visible = o.position.x < -0.7;
      terminal.userData.scale.draw(18.4 * (1 - smooth(hold + 0.25, hold + 0.8, t)));
    }

    // камера
    if (!inPov) {
      const hit = dampedCos(t - TL.flaps, 6, 7), slap = dampedCos(t - tRelease - 0.17, 7, 8);                  // удар о полосы и «хлоп» смыкания
      camera.fov = P.fovA + 5 * smooth(TL.flaps - 0.7, TL.flaps - 0.1, t) * (1 - ease.out3(ramp(TL.flaps, TL.flaps + 0.4, t)));   // «прыжок» к шторкам в момент удара
      camera.up.set(0.014 * hit, 1, 0.01 * slap).normalize();
      const kick = 0.018 * hit + 0.01 * slap;
      camera.position.set(camK.x(t), camK.y(t) + kick, camK.z(t));
      const hx = f.p.x, followed = Math.min(hx + 0.15, 0.02);
      look.set(followed, P.beltY + lerp(0.22, 0.38, smooth(TL.flaps - 0.3, TL.flaps + 1.0, t)), 0);
      camera.lookAt(look);
    } else {
      const ent = smooth(TL.pov, TL.pov + 0.9, t);                               // первые мгновения: выезд из тоннеля
      camera.fov = lerp(58, P.fovPov, ent);
      const shake = 0.004 + 0.007 * vn;
      camera.position.copy(f.p).addScaledVector(f.t, -P.pov.back).addScaledVector(f.u, D.T + P.pov.up + wobble(t * 23, 11) * shake).addScaledVector(f.r, wobble(t * 17, 12) * shake);
      const ahead = frameAt(frames, s + P.pov.lookAhead);
      look.copy(f.p).addScaledVector(f.t, P.pov.lookAhead).lerp(ahead.p, 0.55).addScaledVector(f.u, D.T + P.pov.up - P.pov.lookAhead * P.pov.pitch);
      upV.set(0, 1, 0).lerp(f.u, 0.85).normalize(); camera.up.copy(upV);
      camera.lookAt(look);
    }
    camera.updateProjectionMatrix();

    // свет, туман
    scene.fog.color.copy(L.fog); scene.fog.near = L.near; scene.fog.far = L.far; scene.background.copy(L.fog);
    hemi.color.copy(L.hemiSky); hemi.groundColor.copy(L.hemiGround); hemi.intensity = L.hemiI;
    key.color.copy(L.key); key.intensity = L.keyI;
    key.target.position.copy(f.p); key.position.copy(f.p).add(L.off);
    const sc = key.shadow.camera; sc.left = -L.shadow; sc.right = L.shadow; sc.top = L.shadow; sc.bottom = -L.shadow; sc.near = 0.5; sc.far = 40; sc.updateProjectionMatrix();
    scene.environmentIntensity = L.env;
    if (inPov) {
      let pulse = 0;
      for (const g of gantries) if (!g.skip) pulse = Math.max(pulse, Math.exp(-Math.pow((g.s - s - 0.3) / 0.9, 2)));
      lamp.intensity = 1.2 + 6 * pulse; lamp.position.copy(f.p).addScaledVector(f.u, 1.7).addScaledVector(f.t, 0.4);
    } else lamp.intensity = 0;
    void col;

    // наложения: в конце A — наезд в темноту шторок; в начале B — выезд из тоннеля; в конце B — вспышка сканера
    const fadeA = inPov ? 0 : smooth(TL.pov - 0.2, TL.pov - 0.02, t);
    const fadeB = inPov ? 1 - smooth(TL.pov, TL.pov + 0.35, t) : 0;
    const flash = smooth(TL.portal - 0.3, TL.portal - 0.02, t);
    return { vignette: inPov ? 0.5 : 0.28, fade: Math.max(fadeA, fadeB * 0.9), flash: flash * 0.95, flashColor: 0xff4a3a };
  }
  return { scene, camera, update, info: { sWall, total: frames[frames.length - 1].s, sPortalGate, lanes: hall.counts } };
}
