// Кадры (б)–(д): лифт вдоль стеллажа, кран, ячейка, стеллаж целиком, побудка.
import * as THREE from 'three';
import { makeSuitcase, makeGlow, shared } from 'shared/props.js';
import { LaneSet } from 'shared/conveyor.js';
import { gradientTexture } from 'shared/textures.js';
import { straightFrames } from 'kit/sweep.js';
import { clamp, lerp, smooth, ramp, ease, dampedCos, wobble, mulberry32, bell } from 'kit/util.js';
import { RACK, cellX, cellY, cellZ, LENGTH, TOP, makeCellLight, withCells, makeGlossFloor } from './cells.js';
import { buildRack, buildLift, fillCells } from './rack.js';
import { makeCrane, STROKE } from './crane.js';
import { BagSwarm } from './bags.js';
import { makeRobots, arrive, ROBOTS } from './robots.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
/** Ход машины: разгон, ровная скорость, торможение (доли k 0..1), без рывков на стыках. */
const drive = (k, a = 0.3) => { const v = 1 / (1 - a); return k < a ? v * k * k / (2 * a) : k > 1 - a ? 1 - v * (1 - k) * (1 - k) / (2 * a) : v * (k - a / 2); };

// ------------------------------- параметры кадров -------------------------------
export const ROOM = {
  liftLevel: 14,                      // на каком ярусе лифт отдаёт чемодан крану
  hero: { c: 7, l: 15 },             // ячейка героя
  warm: [1.0, 0.55, 0.2], warmI: 0.95, // ночник
  day: [1.0, 0.9, 0.74], dayI: 1.45,   // свет «вас обслуживают»
  near: 6.5,                          // до этого расстояния сумки рисуются подробно
  fov: { lift: 54, crane: 46, cell: 40, wide: 44, wake: 30 },
  wide: { pos: [47, 2.8, 41.5], look: [30.5, 9.9, 0], pos2: [35, 5.6, 37.5], look2: [28, 9.6, 0] },          // общий план: стеллаж целиком, сверху место под число
  big: { pos: [50, 3.2, 30], look: [35.0, 8.15, 0], pos2: [45, 3.5, 29.3], look2: [33.0, 8.15, 0], fov: 50, run: 1.6 },      // то же крупнее — под бегущее число (когда есть якорь robots); run — сколько бежит счёт, с
};

export function buildRackWorld({ TL, env, aspect }) {
  if (TL.robots !== undefined) TL = { ...TL, wide: Math.min(TL.wide, TL.robots) };      // отъезд обязан закончиться к плану с роботами, даже если robots раньше wide
  const P = ROOM, scene = new THREE.Scene(); scene.environment = env; scene.environmentIntensity = 0.3;
  const FOG = new THREE.Color(0x0a1424); scene.background = gradientTexture([[0, '#050a15'], [0.3, '#0a1426'], [0.62, '#13223c'], [0.8, '#0c1729'], [1, '#0a1424']]); scene.fog = new THREE.Fog(FOG, 6, 60);
  const camera = new THREE.PerspectiveCamera(50, aspect, 0.06, 260);
  const light = makeCellLight(), U = light.uniforms, boost = U.uBoost;
  const hemi = new THREE.HemisphereLight(0x8fb0f0, 0x20263a, 1.0);
  const key = new THREE.SpotLight(0xffe6bf, 0, 9, 0.95, 0.6, 1.4); key.castShadow = true; key.shadow.mapSize.set(1024, 1024); key.shadow.bias = -0.0008; key.shadow.normalBias = 0.02; key.shadow.camera.near = 0.15; key.shadow.camera.far = 9;
  scene.add(hemi, key, key.target);

  // ---------- стеллаж, лифт, пол, ленты внизу ----------
  const rack = buildRack(U), lift = buildLift(U); scene.add(rack.group, lift.group);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(264, 264), makeGlossFloor(U)); floor.rotation.x = -Math.PI / 2; floor.position.set(24, 0, 9); floor.renderOrder = 5; scene.add(floor);
  const lanes = new LaneSet({ shadows: false });
  const LX = RACK.lift.x, LZ = cellZ(0), LY0 = cellY(0);
  lanes.add(straightFrames(V(-34, LY0, LZ), V(LX - 0.64, LY0, LZ)), { width: 0.98, guard: 0.1, lip: 0.045, legs: { floorY: 0, every: 2.6 } });
  for (const z of [-4.2, -6.4, -8.6]) lanes.add(straightFrames(V(-34, LY0, z), V(-3, LY0, z)), { width: 0.98, guard: 0.1, legs: { floorY: 0, every: 2.6 } });
  scene.add(lanes.build());
  // лампы над проходом
  const lp = []; for (let x = -6; x <= LENGTH + 4; x += 5.3) lp.push(V(x, TOP + 1.15, 0));
  const m4 = new THREE.Matrix4(), lamps = new THREE.InstancedMesh(new THREE.BoxGeometry(0.16, 0.05, 1.5), new THREE.MeshBasicMaterial({ color: 0xdfe9ff, toneMapped: false }), lp.length); lp.forEach((p, i) => lamps.setMatrixAt(i, m4.makeTranslation(p.x, p.y, p.z))); scene.add(lamps);

  // огни большого зала за лифтом — видны, когда смотрим вдоль прохода назад
  const hl = []; for (let x = -9; x > -66; x -= 6) for (let z = -33; z <= 33; z += 6) hl.push(V(x, 13.2, z));
  const hall = new THREE.Group(), bars = new THREE.InstancedMesh(new THREE.BoxGeometry(0.16, 0.07, 1.8), new THREE.MeshBasicMaterial({ color: 0xfff1d0, toneMapped: false }), hl.length); hl.forEach((p, i) => bars.setMatrixAt(i, m4.makeTranslation(p.x, p.y, p.z)));
  hall.add(bars, new THREE.Points(new THREE.BufferGeometry().setFromPoints(hl), new THREE.PointsMaterial({ map: shared().tex.glow, color: 0xffd9a0, size: 3.0, sizeAttenuation: true, transparent: true, opacity: 0.4, blending: THREE.AdditiveBlending, depthWrite: false }))); scene.add(hall);

  // ---------- сумки в ячейках, краны ----------
  const HC = P.hero, heroCell = V(cellX(HC.c), cellY(HC.l), cellZ(0));
  const cells = fillCells({ seed: 77, empty: [[0, HC.c, HC.l], ...(TL.robots === undefined ? [] : ROBOTS.cells.map((q) => [0, q.c, q.l]))] });
  const at = (c, l) => cells[0][l * RACK.cols + c];
  const crane = makeCrane(U), workers = [makeCrane(U, { shadows: false }), makeCrane(U, { shadows: false })];
  scene.add(crane.group, ...workers.map((w) => w.group));
  const swarm = new BagSwarm(withCells(new THREE.MeshStandardMaterial({ color: 0xffffff, vertexColors: true, roughness: 0.5 }), U), { maxHi: 420, maxLo: 1500 }); scene.add(swarm.group);

  const RB = TL.robots === undefined ? null : makeRobots({ TL, cells, STROKE }); if (RB) scene.add(RB.group);

  // расписание «чужих» кранов: взял в ячейке A → поставил в ячейку B (детерминированно, на всю сцену с запасом)
  const jobs = workers.map((_, wi) => {
    const rng = mulberry32(900 + wi * 7), range = wi ? [37, 47] : [19, 31], list = [];
    let t = -3 - wi * 1.7, x = cellX(range[0] + 3), y = cellY(8 + wi * 5);
    while (t < 90) {
      const pickCell = (full) => { for (let i = 0; i < 400; i++) { const c = rng.int(...range), l = rng.int(3, RACK.levels - 2), u = at(c, l); if (full ? (u && !u.job) : (!u && !list.some((j) => j.to.c === c && j.to.l === l))) return { c, l }; } return null; };
      const from = pickCell(true), to = pickCell(false);
      if (!from || !to) break;
      const unit = at(from.c, from.l), leg = (x0, y0, c) => 0.7 + Math.max(Math.abs(cellX(c.c) - x0) / 5.5, Math.abs(cellY(c.l) - y0) / 3.2);
      const d1 = leg(x, y, from), d2 = leg(cellX(from.c), cellY(from.l), to);
      const j = { from, to, unit, x0: x, y0: y, t0: t, tA: t + d1, tA2: t + d1 + 1.3, tB: t + d1 + 1.3 + d2, tB2: t + d1 + 1.3 + d2 + 1.3 };
      unit.job = { w: wi, ...j }; list.push(j); t = j.tB2; x = cellX(to.c); y = cellY(to.l);
    }
    return list;
  });
  /** Вилы за одну операцию (доля u 0..1): выдвинуть → поднять или опустить → вернуть. */
  const fork = (u, lifting) => { const e = smooth(0, 0.42, u) * (1 - smooth(0.58, 1, u)), k = smooth(0.43, 0.57, u); return { e: -e, h: lifting ? lerp(-0.015, 0.035, k) : lerp(0.035, -0.015, k) }; };
  function workerState(wi, t) {
    const list = jobs[wi]; let j = list[0]; for (const q of list) if (t >= q.t0) j = q;
    const A = { x: cellX(j.from.c), y: cellY(j.from.l) }, B = { x: cellX(j.to.c), y: cellY(j.to.l) };
    if (t < j.tA) { const k = drive(ramp(j.t0, j.tA, t)); return { x: lerp(j.x0, A.x, k), y: lerp(j.y0, A.y, k), e: 0, h: -0.015, j, hold: false }; }
    if (t < j.tA2) { const f = fork(ramp(j.tA, j.tA2, t), true); return { ...A, ...f, j, hold: f.h > 0 }; }
    if (t < j.tB) { const k = drive(ramp(j.tA2, j.tB, t)); return { x: lerp(A.x, B.x, k), y: lerp(A.y, B.y, k), e: 0, h: 0.035, j, hold: true }; }
    const f = fork(ramp(j.tB, j.tB2, t), false); return { ...B, ...f, j, hold: f.h > 0 };
  }

  // ---------- герой ----------
  const hero = makeSuitcase({ hero: true }); scene.add(hero); hero.traverse((o) => { o.renderOrder = -6; });
  { const seen = new Map(); hero.traverse((o) => { if (!o.isMesh) return; if (!seen.has(o.material)) { const m = o.material.clone(); m.onBeforeCompile = o.material.onBeforeCompile; if (Object.prototype.hasOwnProperty.call(o.material, 'customProgramCacheKey')) m.customProgramCacheKey = o.material.customProgramCacheKey; seen.set(o.material, withCells(m, U)); } o.material = seen.get(o.material); }); }
  let shellMat = null; hero.traverse((o) => { if (o.isMesh && !shellMat && o.material.emissiveIntensity > 0.15 && o.material.emissive.r > 0.5) shellMat = o.material; });      // корпус (уже клонированный)
  const heroGlow = makeGlow(0xffb35a, 1.5, 0); scene.add(heroGlow);

  // ---------- этапы (всё — в долях отрезков между якорями, поэтому якоря можно двигать) ----------
  const seg = (a, b, k) => lerp(TL[a], TL[b], k);
  const S = {
    onLift: seg('lift', 'crane', 0.2), rise0: seg('lift', 'crane', 0.17), rise1: seg('lift', 'crane', 1.02),
    pick0: seg('crane', 'slot', 0.01), pick1: seg('crane', 'slot', 0.3), go1: seg('crane', 'slot', 0.76),
    back: TL.slot + Math.min(0.75, (TL.dark - TL.slot) * 0.62),
    take1: TL.take + Math.min(0.8, (TL.end - TL.take) * 0.3), arrive: seg('wake', 'take', 0.5),
  };
  // мало времени (голос быстрее): план начинается уже на ходу, рядом с ячейкой, — кран тормозит плавно, а не летит от лифта
  const tight = TL.slot - TL.crane < 3.4;
  if (tight) Object.assign(S, { pick0: TL.crane - 0.5, pick1: TL.crane - 0.001, go1: seg('crane', 'slot', 0.6), back: TL.slot + Math.min(0.65, (TL.reveal - TL.slot) * 0.5) });
  const near0 = tight ? Math.min(3.4, 2.0 * (S.go1 - TL.crane)) : 0;
  S.away0 = S.back + 0.05; S.awayDur = 2.6;
  const liftY = (t) => lerp(LY0, cellY(P.liftLevel), ease.inOut2(ramp(S.rise0, S.rise1, t)));
  const liftPos = V(LX, cellY(P.liftLevel), LZ);

  /** Наш кран и чемодан: { crane:{x,y,e,h}, hero: Vector3, held } */
  const hp = V(0, 0, 0);
  function heroState(t) {
    const C = { x: LX, y: liftPos.y, e: 0, h: -0.015 };
    if (t < TL.crane) {                                   // кадр (б): по ленте на платформу, платформа вверх; кран спешит к лифту
      const k = ease.out2(ramp(TL.lift - 0.5, S.onLift, t)); hp.set(lerp(LX - 1.75, LX, k), liftY(t), LZ);
      const q = ramp(TL.lift, TL.crane + (TL.crane - TL.lift) * 0.2, t); C.x = lerp(15, 2.5, ease.inOut2(q)); C.y = lerp(cellY(19), liftPos.y, ease.inOut2(q));
    } else if (t < S.pick1) { Object.assign(C, fork(ramp(S.pick0, S.pick1, t), true)); hp.set(LX, liftPos.y + Math.max(0, C.h), C.h > 0 ? C.e * STROKE : LZ); }
    else if (tight && t < S.go1) { const u = ramp(TL.crane, S.go1, t); C.x = heroCell.x - near0 * (1 - arrive(u, 0.3)); C.y = heroCell.y - 0.3 * (1 - ease.inOutSine(u)); C.h = 0.035; hp.set(C.x, C.y + C.h, 0); }
    else if (t < S.go1) { const k = drive(ramp(S.pick1, S.go1, t)); C.x = lerp(LX, heroCell.x, k); C.y = lerp(liftPos.y, heroCell.y, ease.inOut2(clamp(k * 1.25))); C.h = 0.035; hp.set(C.x, C.y + C.h, 0); }
    else if (t < S.back) {
      const out = smooth(S.go1, lerp(S.go1, TL.slot, 0.84), t), down = smooth(lerp(S.go1, TL.slot, 0.84), TL.slot, t), back = smooth(TL.slot + 0.04, S.back, t);
      C.x = heroCell.x; C.y = heroCell.y; C.e = -out * (1 - back); C.h = lerp(0.035, -0.015, down); hp.set(C.x, C.y + Math.max(0, C.h), C.h > 0 ? C.e * STROKE : heroCell.z);
    } else if (t < TL.wake) {
      const k = ease.inOut2(ramp(S.away0, S.away0 + S.awayDur, t)); C.x = lerp(heroCell.x, 1.2, k); C.y = lerp(heroCell.y, cellY(7), k); hp.copy(heroCell);
      const k2 = ease.inOut2(ramp(S.away0 + S.awayDur + 0.3, S.away0 + S.awayDur + 2.9, t)); C.x = lerp(C.x, 7.4, k2); C.y = lerp(C.y, cellY(20), k2);
    } else {                                              // побудка
      const a = ease.out2(ramp(TL.wake - 0.1, S.arrive, t)); C.x = lerp(heroCell.x - 3.0, heroCell.x, a); C.y = lerp(heroCell.y - 1.0, heroCell.y, a);      // подъезжает слева-снизу: мачта не проходит перед камерой
      const out = smooth(S.arrive, lerp(S.arrive, TL.take, 0.9), t), up = smooth(lerp(S.arrive, TL.take, 0.88), TL.take + 0.08, t), back = smooth(TL.take + 0.1, S.take1, t);
      C.e = -out * (1 - back); C.h = lerp(-0.015, 0.035, up);
      const g = ease.in2(clamp((t - S.take1) / 2.6)) ; C.x -= 8.4 * g; C.y -= 3.2 * g;
      hp.set(C.x, C.y + Math.max(0, C.h), C.h > 0 ? C.e * STROKE : heroCell.z); if (C.h <= 0) hp.x = heroCell.x, hp.y = heroCell.y;
    }
    return C;
  }

  // ---------- камера ----------
  const pos = V(0, 0, 0), look = V(0, 0, 0), a = V(0, 0, 0), b = V(0, 0, 0), la = V(0, 0, 0), lb = V(0, 0, 0);
  const wideP = V(...P.wide.pos), wideL = V(...P.wide.look), wideP2 = V(...P.wide.pos2), wideL2 = V(...P.wide.look2);
  const cellCam = V(heroCell.x + 0.52, heroCell.y + 0.5, 0.72), cellLook = V(heroCell.x + 0.03, heroCell.y + 0.16, heroCell.z + 0.1);
  function placeCamera(t, C0) {
    let fov = P.fov.cell, near = true;
    if (t < TL.crane) {                                   // (б) лифт: сзади-сверху от чемодана, впереди — каньон стеллажей
      const k = ramp(TL.lift, TL.crane, t), r = ease.inOut2(ramp(S.rise0, S.rise1, t)), y = liftY(t - 0.1); near = false;
      pos.set(LX + lerp(-1.25, 0.35, r), y + lerp(0.5, 2.2, smooth(0.1, 1, r)), lerp(1.55, 4.4, smooth(0.05, 1, k)));
      look.set(LX + lerp(1.35, 3.1, r), y + lerp(0.8, -0.7, smooth(0.0, 1, r)), -1.2); fov = lerp(P.fov.lift - 6, P.fov.lift, r);
    } else if (t < TL.reveal) {
      const C = t < S.back ? C0 : { x: heroCell.x, y: heroCell.y };   // (в) кран: едем перед ним, потом смотрим, как он задвигает чемодан
      const k = ease.inOut2(ramp(lerp(TL.crane, S.pick1, 0.55), S.go1 + (TL.slot - S.go1) * 0.35, t));
      a.set(C.x + lerp(2.15, 2.5, ramp(TL.crane, S.pick1, t)), C.y + 0.78, 0.5); la.set(C.x - 0.35, C.y + 0.16, lerp(-0.62, -0.35, ramp(S.pick0, S.pick1, t)));
      const swing = smooth(S.pick1, S.go1, t); void k;
      b.copy(cellCam); b.x += 1.0 * (1 - smooth(lerp(S.go1, TL.slot, 0.3), TL.slot + 0.3, t)); b.x += C.x - heroCell.x; b.y += C.y - heroCell.y;
      lb.copy(cellLook); lb.x += C.x - heroCell.x; lb.y += C.y - heroCell.y; lb.z = lerp(-0.2, lb.z, smooth(S.go1 - 0.3, TL.slot, t));
      pos.lerpVectors(a, b, swing); look.lerpVectors(la, lb, swing); fov = lerp(P.fov.crane, P.fov.cell + 4, swing);
      const d = smooth(TL.slot, TL.reveal, t); pos.x -= 0.3 * d; pos.z -= 0.1 * d;
    } else if (RB && RB.active(t)) {                       // два крана навстречу
      fov = RB.camera(t, pos, look); near = false;
    } else if (RB && t >= RB.T1 && t < TL.wake) {          // общий план крупнее, под число: камера всё время плывёт вдоль стеллажа
      const q = P.big, k = (t - RB.T1) / (TL.wake - RB.T1), s = 1 - (1 - k) * (1 - k); near = false; fov = q.fov;
      pos.set(...q.pos).lerp(b.set(...q.pos2), s); look.set(...q.look).lerp(lb.set(...q.look2), s);
    } else if (t < TL.wake) {                             // (в→г) отъезд от ночника до стеллажа целиком и медленный пролёт
      a.copy(cellCam); a.x -= 0.3; a.z -= 0.1; near = false;
      const k = ease.inOutSine(ramp(TL.reveal, RB ? RB.T0 + 0.3 : TL.wide + 0.15, t)), d0 = 2.3, d1 = wideP.distanceTo(wideL), zoom = (Math.pow(d1 / d0, k) - 1) / (d1 / d0 - 1);   // равномерное «отдаление» на глаз
      const drift = (t - TL.wide) / Math.max(1, TL.wake - TL.wide);
      const dr = clamp(smooth(-0.35, 1.25, drift)); b.lerpVectors(wideP, wideP2, dr); lb.lerpVectors(wideL, wideL2, dr);      // пролёт начинается ещё на отъезде и не останавливается
      pos.lerpVectors(a, b, zoom); look.lerpVectors(cellLook, lb, Math.pow(zoom, 0.92)); fov = lerp(P.fov.cell + 4, P.fov.wide, smooth(0.2, 1, k));
    } else {                                              // (д) побудка: крупно на спящего → кран → вслед уезжающему
      const k = smooth(TL.take, S.take1 + 0.5, t), d = ramp(TL.wake, TL.take, t);
      pos.set(heroCell.x + lerp(0.22, 0.6, d), heroCell.y + lerp(0.4, 0.52, d), lerp(0.3, 0.74, d));
      look.set(heroCell.x + 0.02, heroCell.y + 0.15, lerp(heroCell.z + 0.05, heroCell.z + 0.35, d)); fov = lerp(P.fov.wake + 4, P.fov.cell + 4, smooth(0, 1, d));
      const C = C0; la.set(C.x - 0.2, C.y + 0.12, -0.25); look.lerp(la, k); pos.x = lerp(pos.x, heroCell.x + 1.75, k) - 0.55 * (t > S.take1 ? Math.max(0, heroCell.x - C.x) : 0); pos.y += 0.22 * k; pos.z = lerp(pos.z, 0.5, k);
    }
    rack.sides[1].visible = near; lamps.visible = hall.visible = near;
    camera.position.copy(pos); camera.position.y += 0.01 * wobble(t * 1.1, 8); camera.up.set(0, 1, 0); camera.fov = fov; camera.lookAt(look); camera.updateProjectionMatrix(); camera.updateMatrixWorld();
    return near;
  }

  const countP = (t) => ease.inOutSine(ramp(TL.count, TL.count + P.big.run, t));

  // ---------- свет ячеек ----------
  const base = cells.map((_, side) => { const r = mulberry32(40 + side); return cells[side].map((u) => ({ i: P.warmI * r.range(0.55, 1.15) * (u ? 1 : 0.35), t: r.range(-0.06, 0.06) })); });
  const cc = new THREE.Color();
  function lights(t, W) {
    const rob = RB && RB.active(t), tj = rob ? RB.T0 : t, big = RB && t >= RB.T1 && t < TL.wake;      // пока идёт план с роботами, остальной склад замер
    boost.value = rob ? 1.9 : 1 + 2.2 * (t < TL.wake ? smooth(TL.reveal, TL.wide, t) : 0);
    for (let side = 0; side < 2; side++) for (let i = 0; i < base[side].length; i++) {
      const bs = base[side][i]; let occ = cells[side][i] ? 1 : 0, r = P.warm[0] * bs.i, g = (P.warm[1] + bs.t) * bs.i, bl = (P.warm[2] + bs.t) * bs.i;
      light.set(side, i % RACK.cols, Math.floor(i / RACK.cols), r, g, bl, occ);
    }
    const put = (c, l, day, warm, occ) => { light.set(0, c, l, P.day[0] * P.dayI * day + P.warm[0] * warm, P.day[1] * P.dayI * day + P.warm[1] * warm, P.day[2] * P.dayI * day + P.warm[2] * warm, occ); };
    for (const w of W) {
      const j = w.j; if (!w.custom) for (const [cell, t0, t1, fill] of [[j.from, j.tA - 0.5, j.tA2, false], [j.to, j.tB - 0.5, j.tB2, true]]) {
        const on = bell(t0, t1 + 0.5, 0.45, t); put(cell.c, cell.l, on * 0.8, (1 - on) * P.warmI * (fill ? (t > j.tB ? 0.9 : 0.3) : (t < j.tA2 ? 0.9 : 0.3)), fill ? +(t > j.tB) : +(t < j.tA2));
      }
      for (const q of jobs[w.wi]) { if (q.tB2 < tj) { if (q !== j) put(q.to.c, q.to.l, 0, P.warmI * 0.9, 1); } if (q.tA2 < tj && q !== j) put(q.from.c, q.from.l, 0, P.warmI * 0.3, 0); }
    }
    if (RB) RB.cells.forEach((q, i) => {                   // ячейки красного и синего: свет, пока ставят, вспышка «запомнил», ночник
      const on = rob ? smooth(-0.1, ROBOTS.put[i][0], (t - RB.T0) / (RB.T1 - RB.T0)) : 0, f = rob ? RB.flash(i, t) : 0, full = RB.placed(i, t), day = full ? clamp((f - 0.3) / 0.7) : on;
      put(q.c, q.l, day * 0.6, full ? 0.95 * (1 - 0.5 * day) : 0.3 * (1 - on), +full);
      const d = light.data, n = (q.l * RACK.cols + q.c) * 4; for (let c = 0; c < 3; c++) d[n + c] += ROBOTS.mint[c] * 0.5 * clamp((f - 0.3) / 0.7);
    });
    if (big) {                                            // волна под бегущее число: до неё стеллаж притушен, за ней горит ярко
      const p = countP(t), head = lerp(-4, RACK.cols + (RACK.levels - 1) * 0.35 + 5, p), lead = smooth(TL.count - 0.05, TL.count + 0.1, t);
      for (let i = 0; i < base[0].length; i++) { const u = head - (i % RACK.cols) - Math.floor(i / RACK.cols) * 0.35, k = lerp(1.0, 1.85, smooth(-1.2, 1.2, u)) + lead * (u < 0 ? 2.2 * Math.exp(-u * u * 0.35) : 2.2 * Math.exp(-u * 0.3)); for (let q = 0; q < 3; q++) light.data[i * 4 + q] *= k; }
    } else
    // волна света слева направо — «пересчитали все места» (под число в кадре)
    if (t > TL.count - 0.3 && t < TL.wake) for (let i = 0; i < base[0].length; i++) {
      const c = (i % RACK.cols) + Math.floor(i / RACK.cols) * 0.35, head = lerp(-6, RACK.cols + 20, ramp(0, Math.min(2.2, (TL.wake - TL.count) * 0.75), t - TL.count)), u = head - c;
      const g = u < 0 ? Math.exp(-u * u * 0.25) : 0.28 + 0.72 * Math.exp(-u * 0.22), k = 1 + 1.5 * g; for (let q = 0; q < 3; q++) light.data[i * 4 + q] *= k;
    }
    // ячейка героя: служебный свет, пока ставят; гаснет; остаётся ночник; на побудку — снова свет
    const wakeOn = smooth(TL.wake, TL.wake + 0.35, t), off = smooth(TL.dark, TL.dark + 0.45, t), night = smooth(TL.dark + 0.25, TL.dark + 0.95, t);
    const day = (t < TL.wake ? smooth(S.pick1, S.go1, t) * (1 - off) : wakeOn), warm = t < TL.wake ? night * 1.15 : 1.15 * (1 - wakeOn);
    const inCell = t > TL.slot && t < TL.take;
    put(HC.c, HC.l, day * 0.85, warm * (1 + 0.4 * smooth(TL.reveal, TL.wide, t) * (t < TL.wake ? 1 : 0)), +inCell);
    for (let side = 0; side < 2; side++) for (let i = 0; i < base[side].length; i++) { const k = (i + side * base[0].length) * 4, d = light.data, s = 1.25; cc.setRGB(Math.min(1.6, d[k] * s), Math.min(1.6, d[k + 1] * s), Math.min(1.6, d[k + 2] * s)); rack.lampMeshes[side].setColorAt(i, cc); }
    rack.lampMeshes[0].instanceColor.needsUpdate = true; rack.lampMeshes[1].instanceColor.needsUpdate = true;
    { const col = rack.halo.geometry.attributes.color, d = light.data; for (let i = 0; i < col.count; i++) col.setXYZ(i, d[i * 4], d[i * 4 + 1], d[i * 4 + 2]); col.needsUpdate = true; rack.halo.material.opacity = 0.12 + 0.13 * (boost.value - 1); }
    light.commit();
    return { day, warm };
  }

  // ---------- сумки на лентах внизу и на кранах ----------
  const mintC = new THREE.Color(...ROBOTS.mint), rngB = mulberry32(5), laneBags = []; const q0 = new THREE.Quaternion(), s1 = V(1, 1, 1), Yv = V(0, 1, 0);
  { const { bagLook } = fillCells; void bagLook; for (const z of [LZ, -4.2, -6.4, -8.6]) for (let k = 0; k < 16; k++) { const u = cells[1][(k * 7 + Math.round(-z * 10)) % cells[1].length] ?? cells[1].find(Boolean); laneBags.push({ z, k, look: u.look, yaw: rngB.range(-0.1, 0.1) + (rngB() < 0.5 ? Math.PI : 0) }); } }

  const fr = new THREE.Frustum(), pv = new THREE.Matrix4(), sph = new THREE.Sphere(V(0, 0, 0), 0.6), p = V(0, 0, 0);
  function update(t) {
    // общий план: светлее окружение, туман дальше, отсвет на полу
    const rob = !!RB && RB.active(t), w = rob ? 0.3 : t < TL.wake ? smooth(TL.reveal, TL.wide, t) : 0; RB?.update(t);
    scene.fog.near = lerp(5, 52, w); scene.fog.far = lerp(44, 120, w);
    const C = heroState(t); crane.pose({ ...C, light: 1 });
    hero.position.copy(hp); hero.position.y += 0.012;      // рёбра на нижней крышке чуть выступают — приподнимаем, чтобы не врезались в рейки

    { const nt = t < TL.wake ? smooth(TL.dark, TL.dark + 0.6, t) : 1 - smooth(TL.wake, TL.wake + 0.35, t), wd = t < TL.wake ? smooth(TL.reveal, TL.wide, t) : 0; shellMat.emissiveIntensity = 0.16 * (1 - 0.9 * nt) + 0.3 * wd; }
    const settle = t > TL.slot ? dampedCos(t - TL.slot, 3, 6) : 0, hopW = t >= TL.wake ? bell(TL.wake + 0.12, TL.wake + 0.75, 0.2, t) * Math.sin((t - TL.wake - 0.12) * 21) : 0;
    hero.rotation.set(0, 0, -0.012 * settle); hero.position.y += 0.0; hero.rotation.y = 0.018 * hopW;               // «проснулся»: лёгкая дрожь
    hero.userData.tag.rotation.y = 0.55;                 // бирка висит вполоборота — видна и сбоку
    const moving = t > S.pick1 && t < S.go1 ? 1 : 0;
    hero.userData.tag.userData.pose({ alpha: 0.1 * wobble(t * 1.7, 3) + 0.35 * settle + 0.5 * hopW - moving * 0.35 * Math.sin(Math.PI * ramp(S.pick1, S.go1, t)), curl: 0.1, flutter: 0.03 + 0.1 * moving, phase: t * 9 });
    lift.platform.position.y = t < TL.crane ? liftY(t) : t < TL.wide ? liftPos.y : lerp(liftPos.y, LY0, 0.5 - 0.5 * Math.cos((t - TL.wide) * 0.9));
    for (const r of lift.rollers) r.rotation.z = -hp.x / 0.026 * (t < TL.crane ? 1 : 0);

    const near = placeCamera(t, C);
    const W = workers.map((w, wi) => { const s = rob ? RB.craneState(wi, t) : workerState(wi, t); if (RB) w.led.material.color.setHex(0x6fe3ff).lerp(mintC, rob ? clamp(RB.flash(wi, t) * 1.5) : 0); w.pose({ ...s, light: 1 }); return { ...s, wi, w }; });
    const Lt = lights(t, W);

    // фары кранов
    crane.lightPos(p); const close = t < TL.reveal || t >= TL.wake || rob;
    U.uCrane.value[0].set(p.x, p.y, p.z, close ? 0.32 : 1.6); W.forEach((w, i) => { w.w.lightPos(p); U.uCrane.value[i + 1].set(p.x, p.y, p.z, close ? 0.8 : 1.9); });
    U.uCrane.value[3].set(LX + 0.1, hp.y + 1.5, -0.2, t < TL.crane ? 0.9 : t < S.pick1 ? 0.5 : 0);
    // ключевой свет с тенью: от фары крана на чемодан
    key.visible = close;
    if (t < TL.crane) { key.position.set(hp.x - 0.6, hp.y + 2.6, hp.z + 1.5); key.target.position.set(hp.x + 0.1, hp.y, hp.z); key.intensity = 16; }
    else if (rob) { RB.focus(t, key.target.position); key.position.set(key.target.position.x + 0.9, key.target.position.y + 1.5, 0.95); key.target.position.y += 0.1; key.intensity = 5; }
    else { const kk = t < TL.wake ? smooth(S.go1, TL.slot, t) : 1 - smooth(TL.take, S.take1, t); key.position.set(hp.x + 0.5, hp.y + 1.35, lerp(0.75, 0.1, kk)); key.target.position.set(hp.x, hp.y + 0.1, hp.z); const dk = t < TL.wake ? smooth(TL.dark, TL.dark + 0.5, t) : 1 - smooth(TL.wake, S.arrive, t); key.intensity = 3.6 * (1 - 0.92 * dk); }

    // сумки: подробные рядом, простые вдали, невидимые не рисуем
    fr.setFromProjectionMatrix(pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    swarm.begin();
    const far = scene.fog.far + 4;
    const put = (m, lk) => { sph.center.setFromMatrixPosition(m); if (!fr.intersectsSphere(sph)) return; const d = sph.center.distanceTo(camera.position); if (d < far) swarm.add(m, lk, d < P.near); };
    for (let side = 0; side < (near ? 2 : 1); side++) for (const u of cells[side]) {
      if (!u) continue;
      if (u.job && (rob ? RB.T0 : t) >= u.job.tA) {
        const j = u.job, s = !rob && t < j.tB2 ? W[j.w] : null;
        if (s && s.hold) p.set(s.x, s.y + s.h, s.e * STROKE); else if ((rob ? RB.T0 : t) < j.tB) p.set(cellX(j.from.c), cellY(j.from.l), cellZ(0)); else p.set(cellX(j.to.c), cellY(j.to.l), cellZ(0));
        put(m4.compose(p, q0.setFromAxisAngle(Yv, u.look.yaw), s1.setScalar(u.look.scale)), u.look);
      } else put(u.matrix, u.look);
    }
    if (RB) for (let i = 0; i < 2; i++) { if (t < RB.T0) break; const s = rob ? W[i] : null, q = RB.at[i], lk = RB.looks[i]; if (s?.hold) p.set(s.x, s.y + s.h, s.e * STROKE); else p.copy(q); put(m4.compose(p, q0.setFromAxisAngle(Yv, lk.yaw), s1.setScalar(lk.scale)), lk); }
    for (const g of laneBags) { const s = (g.k * 2.05 + 0.9 * t) % 32.8, x = -34 + s; if (x > (g.z === LZ ? LX - 3.0 : -3.6)) continue; put(m4.compose(p.set(x, LY0, g.z), q0.setFromAxisAngle(Yv, g.yaw), s1.setScalar(1)), g.look); }
    swarm.end(); lanes.scroll(0.9 * t);

    hemi.intensity = lerp(0.85, 1.0, w); scene.environmentIntensity = lerp(0.3, 0.4, w); floor.material.uniforms.uGloss.value = lerp(0.35, 0.8, w); floor.material.uniforms.uCam.value.copy(camera.position);
    heroGlow.position.set(heroCell.x, heroCell.y + 0.3, -RACK.face + 0.25); heroGlow.material.opacity = rob ? 0 : 0.55 * w; heroGlow.scale.setScalar(2.2);
    void Lt;
    return { vignette: lerp(0.5, 0.42, w), count: RB && t >= RB.T1 && t < TL.wake ? { p: countP(t), tau: t - TL.count, done: t - TL.count - P.big.run } : null };
  }
  return { scene, camera, update, swarm, debug: { hero, crane, workers, workerState, heroState, S, heroCell, STROKE, lift, RB, tight, cells }, info: { jobs: jobs.map((j) => j.length) } };
}
