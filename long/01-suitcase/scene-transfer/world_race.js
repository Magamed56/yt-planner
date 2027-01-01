// Куски «б» и «в»: вечерний перрон, подъёмная лента к люку. Наш чемодан впереди, второй пришёл позже; люк медленно закрывается.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { makeFrames, frameAt, frameMatrix, spaced, sweep } from 'kit/sweep.js';
import { clamp, lerp, smooth, monotone, wobble, dampedCos, solve } from 'kit/util.js';
import { bakedMesh, weld } from 'kit/bake.js';
import { floorsLast } from 'kit/stage.js';
import { shared, makeSuitcase, makeGlow, std, shadowed } from '/shared/props.js';
import { LaneSet } from '/shared/conveyor.js';
import { buildField, duskLights, DUSK } from './dusk.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
export const RACE = {
  Y: 1.2,                                   // высота ровной ленты
  top: [3.02, 2.79], foot: 9.6,             // верх подъёма (z, y) и его начало (z)
  rival: 0xd02f55,                          // цвет второго чемодана
  heroZ: { race: 39, final: 15.2, end: 4.86 },       // где наш чемодан в ключевые моменты (z); в end он в полуметре от кромки двери
  rivalStop: 10.45,                         // где останавливается второй
  gapRace: 3.4, gapFinal: 2.3,              // отставание второго: при вливании и в конце «б» (нагоняет), м
  door: { race: 1, final: 0.88, end: 0.6 }, // раскрытие двери: 1 — настежь; при 0,6 кромка в полуметре над лентой (ниже 0,55 — заденет ленту)
  joinZ: 35.3,                                // где вливается боковая лента второго
};

export function buildWorldRace({ TL, renderer, aspect }) {
  const P = RACE, scene = new THREE.Scene(), field = buildField({ renderer }), { jet } = field; scene.add(field.group);
  scene.environment = field.env; scene.environmentIntensity = DUSK.env; scene.fog = new THREE.Fog(DUSK.fog, DUSK.near, DUSK.far);
  const camera = new THREE.PerspectiveCamera(40, aspect, 0.08, 600), lights = duskLights(scene, 13);

  // ---------- ленты ----------
  const W = 0.5, LIP = 0.05, GH = 0.1, flat = new LaneSet(), slope = new LaneSet(), side = new LaneSet();
  const guard = (set, frames, s) => { if (frames.length > 1) set.parts.steel.push(sweep(frames, s < 0 ? [[-W - LIP, -0.01], [-W - LIP, GH], [-W, GH], [-W, 0]] : [[W, 0], [W, GH], [W + LIP, GH], [W + LIP, -0.01]])); };
  const pathPts = [V(0, P.Y, 70), V(0, P.Y, P.foot + 0.9), V(0, P.Y, P.foot + 0.3), V(0, P.Y + 0.05, P.foot - 0.45), V(0, P.top[1], P.top[0]), V(0, P.top[1] + 0.02, 1)];
  const path = makeFrames(pathPts.flatMap((p, i) => (i ? Array.from({ length: 24 }, (_, k) => pathPts[i - 1].clone().lerp(p, (k + 1) / 24)) : [p])));
  const zOf = (z0, z1) => path.filter((f) => f.p.z <= z0 && f.p.z >= z1), sAtZ = (z) => { const i = path.findIndex((f) => f.p.z <= z); const a = path[i - 1], b = path[i]; return lerp(a.s, b.s, (a.p.z - z) / (a.p.z - b.p.z)); };
  // боковая лента второго чемодана: дуга слева
  const J = P.joinZ, sp = [V(-16, P.Y, J + 17), V(-9.5, P.Y, J + 12), V(-4.6, P.Y, J + 7.4), V(-1.9, P.Y, J + 4.2), V(-0.5, P.Y, J + 1.9), V(0, P.Y, J), V(0, P.Y, J - 1)];
  const sideF = makeFrames(spaced(new THREE.CatmullRomCurve3(sp, false, 'centripetal'), 0.12)), edge = (f, s) => f.p.clone().addScaledVector(f.r, s * (W + LIP));
  const sideVis = sideF.map((f) => ({ ...f, p: f.p.clone().setY(P.Y - 0.008) })), L1 = sideVis.findIndex((f) => edge(f, 1).x > -0.56), L2 = sideVis.findIndex((f) => edge(f, -1).x > -0.56 || f.p.x > -0.1);
  // проём в левом (−X) борту главной ленты: при ходе в −Z правый борт — со стороны +X, левый — со стороны −X
  const zA = edge(sideVis[L2 > 0 ? L2 : sideVis.length - 1], -1).z, zB = edge(sideVis[L1], 1).z, zTop = Math.max(zA, zB), zBot = Math.min(zA, zB);
  const main = zOf(70, P.foot + 0.25);
  flat.add(main, { left: false, right: false, legs: { floorY: 0, every: 2.6, start: 0.8 } }); guard(flat, main, 1);
  const flatCut = (z0, z1) => makeFrames([V(0, P.Y, z0), V(0, P.Y, z1)]); guard(flat, flatCut(70, zTop), -1); guard(flat, flatCut(zBot, P.foot + 0.25), -1);
  side.add(sideVis.slice(0, L2 > 0 ? L2 : undefined), { left: false, right: false }); guard(side, sideVis.slice(0, L1), 1); guard(side, sideVis.slice(0, L2 > 0 ? L2 : undefined), -1);
  side.add(sideVis.slice(0, Math.max(2, L1 - 8)), { left: false, right: false, legs: { floorY: 0, every: 2.6, start: 1 } });
  slope.add(zOf(P.foot + 0.16, P.top[0] - 0.02), { guard: GH, hazard: [[0, 99]] });
  for (const l of [flat, slope, side]) { l.mats.belt.color.setRGB(2.1, 2.1, 2.2); l.mats.steel.metalness = 0.35; }      // на улице отражать нечего — полотно и борта светлее
  scene.add(flat.build(), slope.build(), side.build());

  // ---------- самоходный погрузчик под подъёмом ----------
  const rig = new THREE.Group(); scene.add(rig);
  {
    const body = std(0xe4e8ee, 0.4, 0.1), teal = std(0x1c8fa8, 0.42), dark = std(0x232a36, 0.6, 0.3), steel = std(0xaab4c0, 0.35, 0.7), rb = (w, h, d, m, x, y, z, rx = 0) => { const o = shadowed(new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 3, Math.min(0.06, Math.min(w, h, d) * 0.4)), m)); o.position.set(x, y, z); o.rotation.x = rx; rig.add(o); return o; };
    rb(1.5, 0.5, 5.2, body, 0, 0.62, 7.4); rb(1.54, 0.13, 5.24, teal, 0, 0.5, 7.4);
    for (const x of [-0.72, 0.72]) for (const z of [5.6, 9.1]) { const w = shadowed(new THREE.Mesh(new THREE.CylinderGeometry(0.38, 0.38, 0.28, 28).rotateZ(Math.PI / 2), shared().mat.rubber)); w.position.set(x, 0.38, z); const h = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.17, 0.3, 20).rotateZ(Math.PI / 2), steel); h.position.copy(w.position); rig.add(w, h); }
    for (const x of [-0.5, 0.5]) { const a = V(x, 0.86, 7.2), b = V(x, 2.05, 5.6), m = shadowed(new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, a.distanceTo(b), 14), steel)); m.position.copy(a).lerp(b, 0.5); m.quaternion.setFromUnitVectors(V(0, 1, 0), b.clone().sub(a).normalize()); rig.add(m); }
    rb(0.34, 0.8, 0.3, teal, -0.95, 1.15, 8.9); rb(0.36, 0.06, 0.4, dark, -0.95, 1.58, 8.9, 0.3);
  }
  // сигнал у стыка лент: зелёный — ход, красный — лента второго встала
  const lampM = new THREE.MeshBasicMaterial({ color: 0x45ff8a, toneMapped: false }), lampG = makeGlow(0x45ff8a, 0.9, 0.7), lp = V(0.78, P.Y + 0.42, P.foot + 0.05);
  { const c = shadowed(new THREE.Mesh(new RoundedBoxGeometry(0.07, 0.6, 0.07, 2, 0.02), std(0x2b3444, 0.5, 0.4))); c.position.set(0.68, P.Y + 0.1, lp.z); const s = new THREE.Mesh(new THREE.SphereGeometry(0.055, 16, 12), lampM); lp.x = 0.68; s.position.copy(lp); lampG.position.copy(lp); scene.add(c, s, lampG); }

  // ---------- чемоданы ----------
  const hero = weld(makeSuitcase({ hero: true })), rival = bakedMesh(makeSuitcase({ color: P.rival, scale: 1.0 })); hero.matrixAutoUpdate = rival.matrixAutoUpdate = false; scene.add(hero, rival);
  const S = { race: sAtZ(P.heroZ.race), final: sAtZ(P.heroZ.final), end: sAtZ(P.heroZ.end), stop: sAtZ(P.rivalStop), join: sAtZ(P.joinZ) };
  const tMerge = clamp(TL.merge, TL.race + 0.2, TL.final - 0.4), vR = (S.final - S.race) / (TL.final - TL.race);
  const heroS = monotone([TL.race - 0.5, TL.race, tMerge, TL.final, TL.end], [S.race - vR * 0.5, S.race, S.join + P.gapRace, S.final, S.end], { m1: ((S.end - S.final) / (TL.end - TL.final)) * 0.8 });
  // второй: вливается в TL.merge, нагоняет, а в «в» его лента тормозит и встаёт в TL.stop
  const tStop = Math.min(Math.max(TL.stop, solve(heroS, S.stop + 1.3, TL.final, TL.end)), TL.end - 0.35), gap = monotone([TL.race, tMerge, TL.final], [P.gapRace + 1.3, P.gapRace, P.gapFinal]);
  const brake = monotone([TL.final, tStop, TL.end + 1], [S.final - P.gapFinal, S.stop, S.stop + 1e-4], { m0: vR * 0.8, m1: 0 });
  const softMin = (a, b, k = 0.45) => { const h = Math.max(k - Math.abs(a - b), 0) / k; return Math.min(a, b) - (h * h * k) / 4; };      // второй никогда не въезжает в нашего
  const rivalS = (t) => (t < TL.final ? heroS(t) - gap(t) : softMin(brake(t), heroS(t) - 1.02)), vel = (f, t) => (f(t + 0.02) - f(t - 0.02)) / 0.04;
  const joinLen = sideF[sideF.length - 1].s - 1, F = {}, m4 = new THREE.Matrix4(), e = new THREE.Euler();
  const placeRival = (s) => (s < S.join ? frameAt(sideF, joinLen + (s - S.join), F) : frameAt(path, s, F));
  // попутчики-пустышки на боковой и главной ленте не нужны: пустая лента за вторым — часть истории

  const doorK = monotone([TL.race, TL.final, TL.end], [P.door.race, P.door.final, P.door.end], { m0: -0.05 });
  const look = V(0, 0, 0), q = V(0, 0, 0);
  // камеры: «б» — сверху, затем сбоку и вниз; «в» — низко за вторым
  const camKeys = (K) => { const ch = (i, j) => monotone(K.map((k) => k[0]), K.map((k) => (j === null ? k[i] : k[i][j]))); return { p: [0, 1, 2].map((j) => ch(1, j)), l: [0, 1, 2].map((j) => ch(2, j)), f: ch(3, null) }; };
  const u = (k) => lerp(TL.race, TL.final, k), w = (k) => lerp(TL.final, TL.end, k);
  const zH = (t) => frameAt(path, heroS(t), F).p.z, zb = [0, 0.3, 0.62, 1].map((k) => zH(u(k)));
  const B = camKeys([
    [u(0), [-2.6, 7.2, zb[0] + 2.6], [-0.9, 1.2, zb[0] + 0.4], 46],
    [u(0.3), [-4.6, 6.2, zb[1] + 4.2], [0.0, 0.9, zb[1] + 0.2], 46],
    [u(0.62), [-6.6, 4.6, zb[2] + 6.6], [1.2, 1.0, zb[2] - 6.0], 40],
    [u(1), [-6.9, 3.5, zb[3] + 8.2], [2.0, 1.75, zb[3] - 7.1], 34],
  ]);
  const C = camKeys([[w(0), [-1.75, 2.35, 18.2], [0.0, 1.65, 7.0], 38], [w(0.5), [-1.5, 2.2, 16.3], [0.05, 1.65, 6.0], 34], [w(1), [-0.75, 2.3, 15.1], [0.05, 1.78, 5.0], 31]]);

  function update(t) {
    const inC = t >= TL.final, sH = heroS(t), sR = rivalS(t), vRv = vel(rivalS, t), k = doorK(t);
    jet.door(k); field.spill.material.opacity = 0.2 + 0.35 * k; field.spill.scale.set(6.5, 2.2 + 2.4 * k, 1); field.spill.position.y = lerp(3.0, 3.55, k);
    frameMatrix(frameAt(path, sH, F), hero.matrix); const pos = F.p.clone(); hero.matrix.multiply(m4.makeRotationFromEuler(e.set(0.012 * wobble(t * 9, 1), 0.035 * wobble(t * 3, 2), 0.01 * wobble(t * 11, 3)))); hero.matrixWorldNeedsUpdate = true;
    const stop = dampedCos(t - tStop, 2.6, 4) * (t > tStop ? 1 : 0);
    frameMatrix(placeRival(sR), rival.matrix); rival.matrix.multiply(m4.makeRotationFromEuler(e.set(0, 0.05 * wobble(t * 2.7, 5) * clamp(vRv) + 0.03, -0.035 * stop))); rival.matrixWorldNeedsUpdate = true;
    const tag = hero.userData.tag; tag.userData.pose({ alpha: 4.35 + 0.08 * wobble(t * 5, 7), curl: 0.32, flutter: 0.3, phase: t * 22, twist: 0.12 * wobble(t * 4, 8), minY: hero.userData.tagFloor });
    for (const wh of hero.userData.wheels) wh.rotation.z = -sH * 0.3;
    const feed = inC ? sR : sH; flat.scroll(feed); slope.scroll(sH); side.scroll(sR);
    const red = smooth(tStop - 0.12, tStop + 0.02, t); lampM.color.setHex(0x45ff8a).lerp(new THREE.Color(0xff3322), red); lampG.material.color.copy(lampM.color); lampG.material.opacity = 0.55 + 0.35 * Math.abs(Math.sin(t * 5)) * red;

    const K = inC ? C : B, sh = inC ? 0.006 : 0.012;
    camera.position.set(K.p[0](t) + sh * wobble(t * 7, 1), K.p[1](t) + sh * wobble(t * 8, 2), K.p[2](t)); look.set(K.l[0](t), K.l[1](t), K.l[2](t)); camera.fov = K.f(t); camera.up.set(0, 1, 0); camera.lookAt(look); camera.updateProjectionMatrix();
    field.sky.position.copy(camera.position); lights.aim(q.set(0, 1, inC ? 8 : lerp(pos.z, 9, smooth(u(0.3), u(1), t))));
    return { vignette: 0.34, vignetteColor: 0x0a0a22 };
  }
  floorsLast(scene, 4);
  return { scene, camera, update, debug: { heroS, rivalS, sAtZ, jet, zTop, zBot } };
}
