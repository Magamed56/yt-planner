// Мир «б»: вид сверху — сотня чемоданов едет ровно; у всех зелёная точка, а два-три остались без «имени» (красные).
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { straightFrames } from 'kit/sweep.js';
import { clamp, lerp, smooth, ramp, monotone, wobble, mulberry32, ease, dampedCos } from 'kit/util.js';
import { bakeGroup, weld } from 'kit/bake.js';
import { shared, makeSuitcase, roundedRectShape, makeGlow, COLORS, std } from '/shared/props.js';
import { LaneSet } from '/shared/conveyor.js';
import { crumple } from './tag.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

export const CROWD = {
  rows: 8, cols: 13, dx: 1.36, dz: 1.06,         // 8 лент × 13 мест — около сотни чемоданов в кадре
  speed: 0.85,
  hero: [3, 5],                                  // [лента, место] нашего чемодана
  reds: [[1, 9], [6, 8]],                        // ещё двое «без имени»
  cam: { near: { h: 6.2, tilt: 2.3, fov: 32 }, far: { h: 17.2, tilt: 4.9, fov: 32 } },
};

/** Лёгкий чемодан для толпы (≈900 треугольников): корпус красится цветом экземпляра. */
function liteSuitcase() {
  const g = new THREE.Group(), shell = std(0xffffff), dark = std(0x24262c), L = 0.7, W = 0.46, T = 0.27;
  const add = (geo, m, x, y, z) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); g.add(o); };
  add(new RoundedBoxGeometry(L, T, W, 3, 0.07), shell, 0, T / 2, 0);
  for (let i = 0; i < 6; i++) add(new RoundedBoxGeometry(0.066, 0.02, W - 0.13, 1, 0.009), shell, (i - 2.5) * 0.092, T + 0.001, 0);
  add(new THREE.ExtrudeGeometry(roundedRectShape(L + 0.008, W + 0.008, 0.074), { depth: 0.02, bevelEnabled: false, curveSegments: 4 }).rotateX(-Math.PI / 2), dark, 0, T / 2 - 0.01, 0);
  for (const z of [-0.17, 0.17]) { add(new RoundedBoxGeometry(0.07, 0.07, 0.06, 1, 0.015), dark, -L / 2 - 0.02, T - 0.06, z); add(new THREE.CylinderGeometry(0.03, 0.03, 0.05, 10).rotateX(Math.PI / 2), dark, -L / 2 - 0.05, T - 0.06, z); add(new THREE.CylinderGeometry(0.03, 0.03, 0.05, 10).rotateX(Math.PI / 2), dark, -L / 2 - 0.05, 0.06, z); }
  add(new THREE.BoxGeometry(0.1, 0.02, 0.02), dark, L / 2 + 0.03, T - 0.04, -0.08); add(new THREE.BoxGeometry(0.1, 0.02, 0.02), dark, L / 2 + 0.03, T - 0.04, 0.08); add(new RoundedBoxGeometry(0.035, 0.03, 0.22, 1, 0.012), dark, L / 2 + 0.08, T - 0.04, 0);
  return bakeGroup(g, { tint: shell });
}

export function buildWorldCrowd({ TL, env, aspect }) {
  const P = CROWD, rng = mulberry32(70);
  const scene = new THREE.Scene();
  scene.environment = env; scene.environmentIntensity = 0.42; scene.background = new THREE.Color(0x0a1220); scene.fog = new THREE.Fog(0x0a1220, 24, 60);
  const camera = new THREE.PerspectiveCamera(32, aspect, 0.5, 80);
  const hemi = new THREE.HemisphereLight(0xa9c4f4, 0x1c1c2a, 1.15), key = new THREE.DirectionalLight(0xffe6c4, 2.3);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0005; key.shadow.normalBias = 0.03;
  Object.assign(key.shadow.camera, { left: -14, right: 14, top: 9, bottom: -9, near: 1, far: 40 }); key.position.set(-6, 15, -7);
  scene.add(hemi, key);

  const zRow = (r) => (r - (P.rows - 1) / 2) * P.dz, lanes = new LaneSet(), LEN = 27;
  for (let r = 0; r < P.rows; r++) lanes.add(straightFrames(V(-LEN / 2, 0, zRow(r)), V(LEN / 2, 0, zRow(r))), { width: 0.78, guard: 0.07, lip: 0.045, skirt: 0.2 });
  lanes.mats.belt = new THREE.MeshLambertMaterial({ map: lanes.beltTex, color: new THREE.Color(2.3, 2.25, 2.2) }); lanes.mats.dark = new THREE.MeshLambertMaterial({ color: 0x2c3750 });   // почти весь кадр — ленты: дешёвый материал
  scene.add(lanes.build());
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(80, 60), new THREE.MeshLambertMaterial({ color: 0x1d2b45 })); floor.rotation.x = -Math.PI / 2; floor.position.y = -1.2; floor.receiveShadow = true; scene.add(floor);
  for (const z of [zRow(0) - 1.15, zRow(P.rows - 1) + 1.15]) { const l = new THREE.Mesh(new THREE.PlaneGeometry(80, 0.07), std(0xa98310, 0.7)); l.rotation.x = -Math.PI / 2; l.position.set(0, -1.19, z); scene.add(l); }

  // ---------- толпа ----------
  const period = Math.ceil(LEN / P.dx) * P.dx, per = Math.round(period / P.dx), list = [], isRed = (r, c) => P.reds.findIndex(([a, b]) => a === r && b === c);
  let prev = -1;
  for (let r = 0; r < P.rows; r++) for (let c = 0; c < per; c++) {
    if (r === P.hero[0] && c === P.hero[1]) continue;
    let k; do k = Math.floor(rng() * COLORS.bags.length); while (k === prev); prev = k;
    list.push({ r, x0: c * P.dx + (r % 2) * P.dx * 0.5 + rng.range(-0.1, 0.1), z: rng.range(-0.04, 0.04), yaw: rng.range(-0.09, 0.09), s: [rng.range(0.86, 1.06), rng.range(0.85, 1.1), rng.range(0.88, 1.08)], color: new THREE.Color(isRed(r, c) >= 0 ? [0x2f6fd0, 0x2f9a86][isRed(r, c)] : COLORS.bags[k]), red: isRed(r, c), c });
  }
  const bag = new THREE.InstancedMesh(liteSuitcase(), new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.5 }), list.length);
  bag.castShadow = bag.receiveShadow = true; bag.frustumCulled = false; scene.add(bag);
  // «имя»: белая бирка со штрихкодом и зелёная точка
  const plate = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.3, 0.085).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ map: shared().tex.tag, roughness: 0.8, emissive: 0xffffff, emissiveMap: shared().tex.tag, emissiveIntensity: 0.18 }), list.length);
  const dot = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.062, 0.062, 0.02, 20), new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false }), list.length);
  plate.frustumCulled = dot.frustumCulled = false; scene.add(plate, dot);
  const gGeo = new THREE.BufferGeometry(); gGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(list.length * 3), 3));
  const glow = new THREE.Points(gGeo, new THREE.PointsMaterial({ map: shared().tex.glow, color: 0x35ff7a, size: 0.62, sizeAttenuation: true, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false })); glow.frustumCulled = false; scene.add(glow);

  const hero = weld(makeSuitcase({ hero: true })); crumple(hero); scene.add(hero);
  // метки «без имени»: красная точка, кольцо вокруг, свет
  const mk = () => {
    const g = new THREE.Group(), m = new THREE.MeshBasicMaterial({ color: 0xff3424, toneMapped: false, transparent: true });
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.53, 0.6, 56).rotateX(-Math.PI / 2), m), wave = new THREE.Mesh(new THREE.RingGeometry(0.56, 0.6, 56).rotateX(-Math.PI / 2), m.clone());
    const d = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.075, 0.02, 24), m), gl = makeGlow(0xff2a1c, 2.7, 0.6);
    ring.position.y = wave.position.y = 0.36; d.position.set(-0.2, 0.3, 0); gl.position.y = 0.02; g.add(ring, wave, d, gl); scene.add(g);
    return { g, m, ring, wave, d, gl };
  };
  const marks = [{ ...mk(), t0: -1 }, { ...mk(), t0: 0 }, { ...mk(), t0: 0.34 }];

  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), p = V(0, 0, 0), sc = V(1, 1, 1), col = new THREE.Color(), one = V(1, 1, 1), zero = V(0, 0, 0), look = V(0, 0, 0);
  const wrap = (x) => ((x % period) + period) % period - period / 2;
  const tMid = lerp(TL.crowd, TL.divert, 0.5);                      // в середине плана «наши» трое стоят удобно для кадра
  const xOf = (x0, t) => wrap(x0 - ((P.hero[1] + 0.5) * P.dx) + period / 2 + P.speed * (t - tMid) - 1.3);

  function update(t) {
    lanes.scroll(P.speed * (t - TL.crowd) + 5);
    const tR = Math.min(TL.reds, TL.divert - 0.6), dim = lerp(1, 0.5, smooth(tR - 0.05, tR + 0.35, t)), gp = gGeo.attributes.position;
    list.forEach((b, i) => {
      const x = xOf(b.x0, t), z = zRow(b.r) + b.z, top = 0.27 * b.s[1] + 0.022;
      q.setFromEuler(e.set(0, b.yaw, 0)); bag.setMatrixAt(i, m4.compose(p.set(x, 0, z), q, sc.set(...b.s)));
      bag.setColorAt(i, col.copy(b.color).multiplyScalar(b.red >= 0 ? 1 : lerp(1, 0.75, 1 - dim)));
      const c = Math.cos(b.yaw), s = -Math.sin(b.yaw);
      plate.setMatrixAt(i, m4.compose(p.set(x + 0.06 * c, top, z + 0.06 * s), q, b.red >= 0 ? zero : one));
      p.set(x - 0.2 * c, top + 0.004, z - 0.2 * s);
      dot.setMatrixAt(i, m4.compose(p, q, b.red >= 0 ? zero : one)); dot.setColorAt(i, col.setHex(0x3dff80));
      gp.setXYZ(i, p.x, b.red >= 0 ? -50 : p.y + 0.06, p.z);
      if (b.red >= 0) marks[b.red + 1].g.position.set(x, 0, z);
    });
    for (const m of [bag, plate, dot]) { m.instanceMatrix.needsUpdate = true; if (m.instanceColor) m.instanceColor.needsUpdate = true; }
    gp.needsUpdate = true;
    const hx = xOf((P.hero[1] + (P.hero[0] % 2) * 0.5) * P.dx, t), hz = zRow(P.hero[0]);
    hero.position.set(hx, 0, hz); hero.rotation.y = 0.05; hero.userData.tag.userData.pose({ alpha: 4.1, flutter: 0.03, phase: t * 9 });
    marks[0].g.position.set(hx, 0, hz);
    for (const k of marks) {
      const u = k.t0 < 0 ? 9 : t - tR - k.t0, on = smooth(0, 0.12, u), pop = 1 + 0.45 * Math.exp(-u * 9) * (u > 0 ? 1 : 0), w = ((t * 0.9 + (k.t0 > 0 ? k.t0 : 0)) % 1);
      k.g.visible = on > 0; k.ring.scale.setScalar(pop); k.m.opacity = on;
      k.wave.scale.setScalar(1 + 0.75 * ease.out2(w)); k.wave.material.opacity = on * 0.7 * (1 - w);
      k.d.visible = k.t0 >= 0; k.gl.material.opacity = on * (0.5 + 0.18 * Math.sin(t * 6));
    }
    hemi.intensity = 1.15 * lerp(0.62, 1, dim); key.intensity = 2.3 * lerp(0.5, 1, dim); scene.environmentIntensity = 0.42 * lerp(0.6, 1, dim);
    glow.material.opacity = 0.5;

    // камера: от нашего чемодана вверх — открывается вся сотня; лёгкий поворот продолжается
    const k = ease.inOut2(ramp(TL.crowd - 0.15, lerp(TL.crowd, TL.reds, 1.0) + 0.25, t)), N = P.cam.near, F = P.cam.far, drift = (t - TL.crowd) / (TL.divert - TL.crowd);
    const h = lerp(N.h, F.h, k) + 0.5 * drift, tilt = lerp(N.tilt, F.tilt, k);
    look.set(lerp(hx + 0.35, 0.2, k), 0, lerp(hz + 0.3, 0.95, k));
    camera.position.set(look.x + lerp(-0.9, 0.8, drift), h, look.z + tilt);
    camera.up.set(lerp(0.085, 0.006, ease.inOutSine(clamp(drift))), 1, 0).normalize(); camera.fov = F.fov; camera.lookAt(look); camera.updateProjectionMatrix();
    return { vignette: 0.42 };
  }
  return { scene, camera, update, info: { bags: list.length + 1 } };
}
