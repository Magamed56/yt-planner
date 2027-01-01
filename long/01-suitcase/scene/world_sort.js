// Мир E: развилка сортировки (толкатели) и подъём камеры над огромным многоуровневым залом.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { makeFrames, frameAt, straightFrames, spaced } from 'kit/sweep.js';
import { clamp, lerp, smooth, ramp, wobble, dampedCos, mulberry32, ease } from 'kit/util.js';
import { shared, makeSuitcase, makeBag, COLORS, std, shadowed } from './props.js';
import { LaneSet, buildHall } from './conveyor.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

// ------------------------------- параметры сцены E -------------------------------
export const SORT = {
  y: 6.2,                    // высота развилки над полом зала
  speed: 1.5,                // м/с — скорость лент на развилке
  // ветки: x — где отходит, side: +1 — вправо по ходу (+Z), −1 — влево
  branches: [{ x: 0.2, side: -1 }, { x: 4.0, side: 1 }, { x: 8.2, side: 1 }],
  heroBranch: 1,
  stroke: 1.02,              // ход лопатки толкателя
  // остальные сумки на главной ленте: смещение относительно нашего чемодана (м) и ветка (null — едет прямо)
  traffic: [[1.6, 0, 'suitcase', 0], [3.4, null, 'duffel', 3], [5.6, 2, 'box', 6], [-1.9, 0, 'backpack', 4], [-3.8, null, 'suitcase', 2], [-5.6, 0, 'duffel', 8], [-7.4, 2, 'suitcase', 5], [-9.2, null, 'box', 1], [-11, 0, 'suitcase', 7], [7.6, null, 'suitcase', 9], [9.8, 2, 'backpack', 0], [12.2, null, 'duffel', 6]],
  fov: [44, 56],
  cam: {                      // камера: едет над чемоданом (смещения от него), у толкателя замирает, затем подъём краном
    follow: { pos: [-2.7, 2.7, -1.25], look: [1.25, 0.1, 0.3] },
    push: { pos: [1.2, 3.0, -1.6], look: [4.5, 0, 1.0] },
    end: { pos: [-14, 15, -13.5], look: [12, -6.5, 13] },
  },
  fog: { close: [5, 40], wide: [30, 150] },
};

export function buildWorldSort({ TL, env, aspect }) {
  const { mat } = shared();
  const P = SORT, rng = mulberry32(55), Y = P.y;
  const scene = new THREE.Scene();
  scene.environment = env; scene.environmentIntensity = 0.38;
  scene.background = new THREE.Color(0x0c1626);
  scene.fog = new THREE.Fog(0x0c1626, 16, 120);
  const camera = new THREE.PerspectiveCamera(P.fov[0], aspect, 0.1, 400);

  const hemi = new THREE.HemisphereLight(0x86a6e6, 0x1a1a28, 0.95);
  const key = new THREE.DirectionalLight(0xffdfb4, 2.0);
  key.castShadow = true; key.shadow.mapSize.set(4096, 4096); key.shadow.bias = -0.0005; key.shadow.normalBias = 0.03;
  const spot = new THREE.SpotLight(0xfff0cf, 0, 40, 0.22, 0.7, 1.2);      // мягкий «луч внимания» на нашем чемодане
  scene.add(hemi, key, key.target, spot, spot.target);

  // ---------- развилка: главная лента с разрывами бортов и три ветки ----------
  const lanes = new LaneSet();
  const cuts = [-18, ...P.branches.flatMap((b) => [b.x - 0.56, b.x + 0.56]), 24];
  for (let i = 0; i < cuts.length - 1; i++) {
    const open = i % 2 === 1;      // участок напротив ветки: без бортов (с одной стороны ветка, с другой — толкатель)
    lanes.add(straightFrames(V(cuts[i], Y, 0), V(cuts[i + 1], Y, 0)), { width: 1.0, guard: 0.14, left: !open, right: !open, legs: open ? null : { floorY: 0, every: 3.1 } });
  }
  const branchFrames = P.branches.map((b) => {
    const s = b.side, pts = [[b.x, Y, 0], [b.x, Y, s * 2], [b.x, Y, s * 4.2], [b.x, Y - 0.25, s * 6], [b.x, Y - 1.0, s * 8.6], [b.x, Y - 1.2, s * 10.5], [b.x, Y - 1.2, s * 14], [b.x, Y - 1.2, s * 30]];
    const fr = makeFrames(spaced(new THREE.CatmullRomCurve3(pts.map((p) => V(...p)), false, 'centripetal'), 0.25));
    lanes.add(fr.filter((f) => Math.abs(f.p.z) >= 0.54), { width: 1.0, guard: 0.14, legs: { floorY: 0, every: 3.1 }, hazard: [[0.5, 1.5]] });
    return fr;
  });
  scene.add(lanes.build());

  // толкатели: корпус с приводом за лентой и лопатка на двух штоках
  const pushers = P.branches.map((b) => {
    const g = new THREE.Group(); g.position.set(b.x, Y, -b.side * 0.58); g.rotation.y = b.side > 0 ? 0 : Math.PI;   // локальная +Z — направление толчка
    const house = shadowed(new THREE.Mesh(new RoundedBoxGeometry(0.9, 0.36, 0.5, 3, 0.06), std(0x3f4c60, 0.45, 0.5))); house.position.set(0, 0.17, -0.36); g.add(house);
    const cap = shadowed(new THREE.Mesh(new RoundedBoxGeometry(0.92, 0.05, 0.14, 2, 0.02), std(0x1c8fa8, 0.45))); cap.position.set(0, 0.36, -0.2); g.add(cap);
    const led = new THREE.Mesh(new THREE.SphereGeometry(0.04, 10, 8), new THREE.MeshBasicMaterial({ color: 0x4dff88, toneMapped: false })); led.position.set(0.32, 0.38, -0.42); g.add(led);
    const arm = new THREE.Group(); g.add(arm);
    const plate = shadowed(new THREE.Mesh(new RoundedBoxGeometry(0.98, 0.3, 0.06, 3, 0.025), std(0xdfe6ee, 0.35, 0.3))); plate.position.set(0, 0.19, 0); arm.add(plate);
    const pad = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.2, 0.02), mat.rubber); pad.position.set(0, 0.19, 0.036); arm.add(pad);
    const rods = [];
    for (const x of [-0.3, 0.3]) { const r = shadowed(new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 1, 10).rotateX(Math.PI / 2), mat.chrome)); r.position.set(x, 0.19, -0.5); arm.add(r); rods.push(r); }
    scene.add(g);
    return { g, arm, rods, led, times: [] };
  });

  // ---------- движение сумок ----------
  const hero = makeSuitcase({ hero: true });
  hero.matrixAutoUpdate = false; scene.add(hero);
  const hb = P.branches[P.heroBranch];
  const bags = [{ obj: hero, off: 0, branch: P.heroBranch, L: hero.userData.dims.L, hero: true }];
  for (const [off, branch, kind, c] of P.traffic) { const o = makeBag(kind, { color: COLORS.bags[c], scale: rng.range(0.9, 1.08) }); o.matrixAutoUpdate = false; scene.add(o); bags.push({ obj: o, off, branch, yaw0: rng.range(-0.25, 0.25) }); }
  for (const b of bags) {
    b.yaw0 = b.hero ? 0.04 : b.yaw0;
    if (b.branch !== null) { const br = P.branches[b.branch]; b.tPush = TL.push - (hb.x - br.x + b.off) / P.speed; pushers[b.branch].times.push(b.tPush); }
  }
  const mBasis = new THREE.Matrix4(), mRot = new THREE.Matrix4(), f = {}, X = V(1, 0, 0), Yv = V(0, 1, 0), Z = V(0, 0, 1);
  function placeBag(b, t) {
    const xMain = hb.x - P.speed * (TL.push - t) + b.off;
    if (b.branch === null || t < b.tPush) {
      mBasis.makeBasis(X, Yv, Z).setPosition(xMain, Y, 0);
      b.obj.matrix.copy(mBasis).multiply(mRot.makeRotationY(b.yaw0 + 0.01 * wobble(t * 8 + b.off, 3)));
      b.obj.visible = xMain > -19 && xMain < 24;
    } else {
      // толчок: резкий сдвиг вбок на ветку, дальше — по ветке; сумка сохраняет ориентацию и чуть вертится
      const br = P.branches[b.branch], tau = t - b.tPush, fr = branchFrames[b.branch];
      const d = 1.12 * ease.out3(clamp(tau / 0.32)) + P.speed * Math.max(0, tau - 0.12);
      frameAt(fr, d, f);
      const drift = 0.22 * (1 - Math.exp(-tau / 0.18));
      const fwd = br.side > 0 ? f.r.clone().negate() : f.r.clone(), right = br.side > 0 ? f.t.clone() : f.t.clone().negate();
      mBasis.makeBasis(fwd, f.u, right).setPosition(f.p.x + drift, f.p.y, f.p.z);
      const spin = br.side * (0.5 * (1 - Math.exp(-tau / 0.25)) + 0.16 * dampedCos(tau, 1.6, 2.2) - 0.16);
      b.obj.matrix.copy(mBasis).multiply(mRot.makeRotationY(b.yaw0 - spin)).multiply(mRot.makeRotationX(br.side * 0.1 * dampedCos(tau, 2.2, 5) * (tau < 1 ? 1 : 0)));
      b.obj.visible = true;
    }
    b.obj.matrixWorldNeedsUpdate = true;
  }

  // ---------- зал вокруг ----------
  const keep = [new THREE.Box3(V(-19, Y - 0.9, -1.1), V(25, Y + 1.5, 1.1))];
  for (const fr of branchFrames) for (let s = 0; s < fr[fr.length - 1].s; s += 1.5) { const q = frameAt(fr, s); keep.push(new THREE.Box3(V(q.p.x - 0.8, q.p.y - 0.9, q.p.z - 0.8), V(q.p.x + 0.8, q.p.y + 1.2, q.p.z + 0.8))); }
  const hall = buildHall({
    seed: 12, floorY: 0, cx: 20, cz: 18, sizeX: 216, sizeZ: 216, keepOut: keep, columns: false, lamps: false, legEvery: 6.4, speed: 1.7, ramps: 30, bagEvery: 4.2,
    levels: [{ y: 0.9, axis: 'x', spacing: 7.4, width: 1.0 }, { y: 2.7, axis: 'z', spacing: 8.6, width: 1.0 }, { y: 4.5, axis: 'x', spacing: 11, width: 1.0, skip: 0.15, offset: 3.1 }],
  });
  scene.add(hall.group);

  const C = P.cam, vv = (a) => V(a[0], a[1] + Y, a[2]);
  const pos = V(0, 0, 0), look = V(0, 0, 0), hp = V(0, 0, 0);
  const tCrane0 = TL.push + 0.35;

  function update(t) {
    for (const b of bags) placeBag(b, t);
    lanes.scroll(P.speed * t);
    hall.update(t);
    // толкатели
    for (const p of pushers) {
      let e = 0, busy = 0;
      for (const tp of p.times) { const tau = t - tp; e = Math.max(e, ease.out3(ramp(-0.07, 0.15, tau)) * (1 - smooth(0.38, 1.05, tau))); busy = Math.max(busy, tau > -0.5 && tau < 1.0 ? 1 : 0); }
      p.arm.position.z = e * P.stroke;
      for (const r of p.rods) { r.scale.z = 0.12 + e * P.stroke; r.position.z = -(0.12 + e * P.stroke) / 2; }
      p.led.material.color.setHex(busy ? 0xffc857 : 0x4dff88);
    }

    // камера: сверху под углом; после толчка — подъём краном, открывающий зал
    const k1 = smooth(TL.push - 1.1, TL.push + 0.1, t), k2 = ease.inOut3(ramp(tCrane0, TL.end + 0.3, t));
    const hx = hb.x - P.speed * (TL.push - Math.min(t, TL.push));          // где чемодан на главной ленте
    pos.set(hx + C.follow.pos[0], Y + C.follow.pos[1], C.follow.pos[2]).lerp(vv(C.push.pos), k1).lerp(vv(C.end.pos), k2);
    look.set(hx + C.follow.look[0], Y + C.follow.look[1], C.follow.look[2]).lerp(vv(C.push.look), k1).lerp(vv(C.end.look), k2);
    hp.setFromMatrixPosition(hero.matrix);
    look.lerp(hp, 0.3 * k1 * (1 - k2));
    camera.position.copy(pos); camera.position.y += 0.05 * wobble(t * 0.8, 31);
    camera.fov = lerp(P.fov[0], P.fov[1], k2);
    camera.up.set(0, 1, 0); camera.lookAt(look); camera.updateProjectionMatrix();

    // свет: тени сначала только вокруг развилки (чёткие), при подъёме — на весь зал
    const ext = lerp(11, 75, k2);
    const c = key.shadow.camera; c.left = -ext; c.right = ext; c.top = ext; c.bottom = -ext; c.near = 1; c.far = 160; c.updateProjectionMatrix();
    const focus = V(lerp(hp.x, 14, k2), 0, lerp(hp.z, 12, k2));
    key.target.position.copy(focus); key.position.copy(focus).add(V(-28, 62, -22));
    spot.position.set(hp.x - 2, hp.y + 9, hp.z - 3); spot.target.position.copy(hp); spot.intensity = 40 + 380 * k2;
    scene.fog.near = lerp(P.fog.close[0], P.fog.wide[0], k2); scene.fog.far = lerp(P.fog.close[1], P.fog.wide[1], k2);
    return { vignette: 0.45 };
  }
  /** Положение нашего чемодана в долях кадра — к нему «схлопывается» рентгеновский круг. */
  function heroUV() { const p = hp.clone(); p.y += 0.15; p.project(camera); return [p.x * 0.5 + 0.5, p.y * 0.5 + 0.5]; }
  return { scene, camera, update, heroUV, info: hall.counts };
}
