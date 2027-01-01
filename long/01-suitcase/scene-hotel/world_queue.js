// Кадр (а): зал накопления — ряды лент, забитых сумками. Лента встаёт, сумки упираются друг в друга, камера взлетает
// и показывает, что свободного места нет нигде.
import * as THREE from 'three';
import { makeSuitcase, COLORS, std, makeGlow } from 'shared/props.js';
import { LaneSet } from 'shared/conveyor.js';
import { hallFloorTexture } from 'shared/textures.js';
import { straightFrames } from 'kit/sweep.js';
import { clamp, lerp, smooth, ramp, ease, dampedCos, wobble, mulberry32, monotone } from 'kit/util.js';
import { BagSwarm, bagLook } from './bags.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

export const QUEUE = {
  speed: 1.15, y: 0.85, half: 46, pitch: 1.0, slack: 0.1,
  // z лент: тройками, между ними проходы; наша — z = 0
  lanes: [-28.4, -27.0, -25.6, -22.4, -21.0, -19.6, -16.4, -15.0, -13.6, -10.4, -9.0, -7.6, -4.4, -3.0, -1.4, 0, 1.4, 4.6, 6.0, 7.4, 10.6, 12.0, 13.4],
  heroJ: 3,                 // сколько сумок перед нами в очереди уже упёрлись
};

export function buildQueue({ TL, env, aspect }) {
  const P = QUEUE, rng = mulberry32(31);
  const scene = new THREE.Scene(); scene.environment = env; scene.environmentIntensity = 0.42;
  const FOG = new THREE.Color(0x0c1626); scene.background = FOG; scene.fog = new THREE.Fog(FOG, 9, 52);
  const camera = new THREE.PerspectiveCamera(42, aspect, 0.08, 200);
  const hemi = new THREE.HemisphereLight(0x8fb0f0, 0x1d1f30, 1.15);
  const key = new THREE.DirectionalLight(0xffdfb4, 2.3); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0004; key.shadow.normalBias = 0.03;
  const spot = new THREE.SpotLight(0xfff0cf, 60, 30, 0.24, 0.75, 1.3);
  scene.add(hemi, key, key.target, spot, spot.target);

  // пол
  const ft = hallFloorTexture(); ft.repeat.set(14, 14);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(168, 168), new THREE.MeshStandardMaterial({ map: ft, roughness: 0.5, metalness: 0.1 })); floor.rotation.x = -Math.PI / 2; floor.position.set(0, 0, 2.4); floor.receiveShadow = true; floor.renderOrder = 5; scene.add(floor);

  // ленты
  const heroLane = new LaneSet(), others = new LaneSet(), up = new LaneSet();
  for (const z of P.lanes) (z === 0 ? heroLane : others).add(straightFrames(V(-P.half, P.y, z), V(P.half, P.y, z)), { width: 0.98, guard: 0.1, lip: 0.045, legs: { floorY: 0, every: 2.8 } });
  // верхние мосты поперёк: там тоже очередь, но она ещё ползёт — жизнь в глубине кадра
  const bridges = [{ x: -13, y: 4.3, v: 0.8 }, { x: -26, y: 5.4, v: -0.9 }, { x: 15, y: 4.6, v: -0.7 }];
  for (const b of bridges) up.add(straightFrames(V(b.x, b.y, b.v > 0 ? -44 : 30), V(b.x, b.y, b.v > 0 ? 30 : -44)), { width: 0.98, guard: 0.12, legs: null });
  for (const l of [heroLane, others, up]) scene.add(l.build());
  const legs = new THREE.InstancedMesh(new THREE.BoxGeometry(0.16, 1, 0.16), std(0x3a4a66, 0.6), bridges.length * 8 * 2), m4 = new THREE.Matrix4(); let li = 0;
  for (const b of bridges) for (const z of [-23.95, -18, -11.95, -5.95, 3.0, 9.0, 15, 21]) for (const s of [-0.58, 0.58]) { m4.makeScale(1, b.y - 0.15, 1).setPosition(b.x + s, (b.y - 0.15) / 2, z); legs.setMatrixAt(li++, m4); }
  legs.castShadow = true; scene.add(legs);

  // лампы под потолком
  const pts = []; for (let x = -42; x <= 42; x += 6) for (let z = -39; z <= 21; z += 6) pts.push(V(x + 3, 8.6, z));
  const lamps = new THREE.InstancedMesh(new THREE.BoxGeometry(1.8, 0.07, 0.16), new THREE.MeshBasicMaterial({ color: 0xfff1d0, toneMapped: false }), pts.length); pts.forEach((p, i) => lamps.setMatrixAt(i, m4.makeTranslation(p.x, p.y, p.z))); scene.add(lamps);

  // сигнальные столбики у лент: загораются янтарным, когда лента встала
  const posts = P.lanes.filter((_, i) => i % 3 === 1 || _ === 0).map((z) => {
    const g = new THREE.Group(); g.position.set(-1.55, P.y, z - 0.62);
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.62, 10), std(0x8fa0ba, 0.4, 0.5)); pole.position.y = 0.3; pole.castShadow = true; g.add(pole);
    const lamp = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.13, 16), new THREE.MeshBasicMaterial({ color: 0x2f7a4a, toneMapped: false })); lamp.position.y = 0.67; g.add(lamp);
    const gl = makeGlow(0xffa53a, 1.1, 0); gl.position.y = 0.67; g.add(gl);
    scene.add(g); return { z, lamp, gl };
  });

  // сумки: на каждой ленте вплотную; j — место в очереди (чем дальше от начала, тем позже упрётся)
  const swarm = new BagSwarm(new THREE.MeshStandardMaterial({ color: 0xffffff, vertexColors: true, roughness: 0.5 }), { maxHi: 160, maxLo: 1600 }); scene.add(swarm.group);
  const bags = [], Y = V(0, 1, 0);
  const stopAt = (z) => TL.stop + (TL.lift - TL.stop) * 0.5 * Math.pow(clamp(Math.abs(z) / 28), 0.8);
  for (const z of P.lanes) {
    const v = z === 0 ? P.speed : Math.abs(z) < 2 ? (z < 0 ? 0.35 : 0.7) : rng.range(0.55, 1.35);      // соседние ленты ползут по-разному: видно движение
    const front = z === 0 ? P.heroJ * (P.pitch + P.slack) : rng.range(-2, 2);
    for (let j = -44; j < 52; j++) {
      if (z === 0 && j === P.heroJ) continue;
      const x = front - (j > 0 ? j * (P.pitch + P.slack) : j * P.pitch);
      if (x < -P.half - 3 || x > P.half) continue;
      const look = bagLook(rng), yaw = rng.range(-0.1, 0.1) + (rng() < 0.5 ? Math.PI : 0);
      bags.push({ v, x, z: z + rng.range(-0.04, 0.04), lane: z, j: Math.max(0, j), look, q: new THREE.Quaternion().setFromAxisAngle(Y, yaw), s: V(1, 1, 1).setScalar(look.scale) });
    }
  }
  for (const b of bridges) for (let k = 0; k < 62; k++) bags.push({ bridge: b, k, x: b.x, look: bagLook(rng), q: new THREE.Quaternion().setFromAxisAngle(Y, Math.PI / 2 + rng.range(-0.1, 0.1)), s: V(1, 1, 1) });
  const travel = (t, ts) => (t < ts ? t : ts + 0.11 * (1 - Math.exp(-(t - ts) / 0.11))) - ts;       // путь ленты: едет, потом мягко встаёт (0 — момент остановки)
  const tStop = (z, j) => stopAt(z) + Math.min(j, 26) * P.slack / P.speed;      // домино: каждая следующая сумка упирается чуть позже

  const hero = makeSuitcase({ hero: true }); scene.add(hero); hero.traverse((o) => { o.renderOrder = -5; });
  const heroStop = tStop(0, P.heroJ);
  const hx = (t) => P.speed * travel(t, heroStop);

  // камера: рядом с чемоданом → взлёт назад и вверх
  const T1 = TL.stop + (TL.lift - TL.stop) * 0.12;
  const pos = V(0, 0, 0), look = V(0, 0, 0), fr = new THREE.Frustum(), pv = new THREE.Matrix4(), sph = new THREE.Sphere(V(0, 0, 0), 0.6);
  function update(t) {
    const k = ease.inOut3(ramp(T1 - 0.2, TL.lift + 0.45, t)), x = hx(t), k0 = ramp(0, TL.stop, t);
    const a = lerp(0.42, 0.95, k0 * 0.2 + k), r = lerp(lerp(2.7, 2.35, k0), 17.5, k), y = lerp(lerp(0.66, 0.82, k0), 8.4, Math.pow(k, 0.9));
    const fx0 = x * 0.45;                                // камера почти стоит, чемодан подъезжает к ней
    pos.set(fx0 * (1 - k) + Math.cos(a) * r, P.y + y, Math.sin(a) * r * lerp(0.82, 1, k));
    look.set(lerp(lerp(x, fx0, 0.35), 0, k) + lerp(0.05, -3.2, k), P.y + lerp(0.06, -1.6, k), lerp(-0.1, -4.2, k));
    camera.position.copy(pos); camera.position.y += 0.012 * wobble(t * 1.3, 4);
    const jolt = t > heroStop ? dampedCos(t - heroStop - 0.03, 3.4, 6) : 0;
    camera.up.set(0, 1, 0); camera.fov = lerp(40, 46, k); camera.lookAt(look); camera.updateProjectionMatrix(); camera.updateMatrixWorld();

    hero.position.set(x, P.y, 0); hero.rotation.set(0, 0.03, -0.05 * jolt);
    for (const w of hero.userData.wheels) w.rotation.z = 0.2;
    const tau = Math.max(0, t - heroStop);
    hero.userData.tag.userData.pose({ alpha: 0.12 * wobble(t * 2.2, 5) + 0.7 * Math.exp(-1.6 * tau) * Math.sin(7.5 * tau), curl: 0.1, flutter: 0.03, phase: t * 5 });

    fr.setFromProjectionMatrix(pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    swarm.begin();
    for (const b of bags) {
      if (b.bridge) { const L = 62 * 1.15, s = ((b.k * 1.15 + b.bridge.v * t) % L + L) % L; sph.center.set(b.x, b.bridge.y, -41 + s); }
      else sph.center.set(b.x + b.v * travel(t, tStop(b.lane, b.j)), P.y, b.z);
      if (!fr.intersectsSphere(sph)) continue;
      const d = sph.center.distanceTo(camera.position);
      m4.compose(sph.center, b.q, b.s); swarm.add(m4, b.look, d < 7);
    }
    swarm.end();
    heroLane.scroll(P.speed * travel(t, heroStop)); others.scroll(P.speed * travel(t, stopAt(8))); up.scroll(0.8 * t);
    for (const p of posts) { const on = smooth(0, 0.3, t - stopAt(p.z)); p.lamp.material.color.setHex(0x3fae6a).lerp(new THREE.Color(0xff9a2e), on); p.gl.material.opacity = 0.75 * on; }

    const ext = lerp(5, 24, k), c = key.shadow.camera; c.left = -ext; c.right = ext; c.top = ext; c.bottom = -ext; c.near = 1; c.far = 60; c.updateProjectionMatrix();
    const fx = lerp(x, -3, k), fz = lerp(0, -4, k); key.target.position.set(fx, 0, fz); key.position.set(fx - 7, 18, fz + 7);
    key.shadow.intensity = 1 - smooth(0.25, 0.6, k); key.castShadow = key.shadow.intensity > 0.001;      // на общем плане тени не читаются, а стоят дорого
    spot.target.position.set(x, P.y, 0); spot.position.set(x + 2.5, 8.2, 3.5); spot.intensity = lerp(40, 210, k);
    scene.fog.near = lerp(8, 20, k); scene.fog.far = lerp(48, 62, k);
    return { vignette: 0.45 };
  }
  void COLORS; void monotone;
  return { scene, camera, update, info: { bags: bags.length } };
}
