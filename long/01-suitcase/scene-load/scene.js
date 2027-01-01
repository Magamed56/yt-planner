// «Погрузка в большой самолёт»: чемоданы встают в контейнер, шторка закрывается, погрузчик поднимает его к люку.
//
//   pack → hero_in      «тетрис»: чемоданы влетают на свои места, последним — жёлтый
//   close               шторка опускается
//   lift → roll_in      платформа поднимает контейнер к люку, камера отъезжает краном — виден весь самолёт
//   roll_in → end       контейнер по роликам уходит в трюм; next — трогается второй
//
// Рендер: node long/render/render.mjs long/01-suitcase/scene-load --shared ../scene --out …
import * as THREE from 'three';
import { clamp, lerp, smooth, ramp, monotone, wobble, dampedCos, ease } from 'kit/util.js';
import { makeStage, loadAnchors } from 'kit/stage.js';
import { makeJet, makeSky, skyEnvironment, makeApron, groundLine, makeSkyline } from 'kit/airfield.js';
import { shared } from '/shared/props.js';
import { makeContainer } from './container.js';
import { makePacking } from './packing.js';
import { makeLoader } from './loader.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
// ------------------------------- параметры -------------------------------
const LOAD = {
  h0: 1.02,                                 // высота стола внизу
  z: { first: 3.98, second: 6.22 },         // где стоят контейнеры на столе
  inside: { z: -0.62, x: -2.5 },            // куда уходит первый: вглубь, потом вдоль трюма
  sun: V(-0.62, 0.42, 0.66),
};
const st = makeStage();
const TL = await loadAnchors(['pack', 'hero_in', 'close', 'lift', 'roll_in', 'next', 'end'], { gap: 0.3 });
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(38, st.aspect, 0.1, 600);
const sky = makeSky({ stops: [[0, 0x4f97dc], [0.5, 0x86bff0], [0.7, 0xbfe0f4], [0.84, 0xffe9cb], [1, 0xffcb8e]], glow: { dir: V(0.75, 0.1, -0.35), color: 0xffefcf, size: 9, power: 0.6 } });
scene.add(sky); sky.renderOrder = 5;                    // небо рисуем последним — только там, где его видно
scene.environment = skyEnvironment(st.renderer, sky, 0xb59a80); scene.environmentIntensity = 0.8;
scene.fog = new THREE.Fog(0xffdfb8, 60, 380);
const hemi = new THREE.HemisphereLight(0xc4ddff, 0xd6c3b0, 1.5), sun = new THREE.DirectionalLight(0xffdcb0, 3.8);
sun.castShadow = true; sun.shadow.mapSize.set(1536, 1536); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.025;
scene.add(hemi, sun, sun.target);

const jet = makeJet({ hatch: { w: 2.7, y0: 2.72, y1: 4.5 }, holdLight: 10 }); scene.add(jet.group); jet.door(1);
scene.add(makeApron({ tint: 0xfff2e2 }));
for (const [a, b, w, c] of [[V(-60, 0, 9.6), V(60, 0, 9.6), 0.18, 0xe0aa1c], [V(-1.9, 0, 1.5), V(-1.9, 0, 9.6), 0.12, 0xf2f0ea], [V(1.9, 0, 1.5), V(1.9, 0, 9.6), 0.12, 0xf2f0ea], [V(-70, 0, 0), V(70, 0, 0), 0.22, 0xe0aa1c]]) scene.add(groundLine(a, b, w, c));
const skyline = makeSkyline({ body: 0xe8d3bd, glassColor: 0xffdca6, lit: 0.25, litColor: 0xfff0c8, tower: false }); skyline.position.set(150, 0, -52); skyline.rotation.y = -1.1; scene.add(skyline);
// далёкий самолёт набирает высоту
const far = new THREE.Group(); { const m = new THREE.MeshBasicMaterial({ color: 0x8fa3bd, fog: false }), b = new THREE.Mesh(new THREE.CapsuleGeometry(0.5, 7, 6, 12).rotateZ(Math.PI / 2), m), w = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.08, 8), m), tl = new THREE.Mesh(new THREE.BoxGeometry(1.1, 1.7, 0.1), m); tl.position.set(-3.6, 1, 0); far.add(b, w, tl); scene.add(far); }

// утренние облака — мягкие пятна далеко за полем
const clouds = new THREE.Group(); scene.add(clouds);
for (const [yaw, el, w, h, o] of [[-0.2, 0.15, 60, 7, 0.75], [-0.34, 0.2, 80, 9, 0.7], [-0.5, 0.27, 90, 9, 0.6], [-0.66, 0.2, 70, 7, 0.6], [-0.82, 0.3, 100, 10, 0.55], [-0.28, 0.3, 70, 6, 0.5], [-1.0, 0.24, 80, 8, 0.5], [-0.42, 0.12, 90, 5, 0.6]]) { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: shared().tex.glow, color: 0xfff6ea, transparent: true, opacity: o, depthWrite: false, fog: false, toneMapped: false })); s.position.set(Math.cos(yaw) * 230, el * 230, Math.sin(yaw) * 230); s.scale.set(w, h, 1); clouds.add(s); }

const loader = makeLoader(); scene.add(loader.group);
const c1 = makeContainer(), c2 = makeContainer(), pack = makePacking(); c1.add(pack.group); scene.add(c1, c2);
const c3 = makeContainer(); c3.userData.curtain(1); c3.position.set(0.2, 0.72, 0.05);
const dolly = new THREE.Group(), dWheels = []; dolly.add(c3); scene.add(dolly);                                    // третий подъезжает на тележке
{ const mat = new THREE.MeshStandardMaterial({ color: 0x3a4350, roughness: 0.6, metalness: 0.3 }), b = new THREE.Mesh(new THREE.BoxGeometry(1.9, 0.16, 2.3), mat); b.position.set(0.2, 0.62, 0); b.castShadow = b.receiveShadow = true; dolly.add(b); for (const x of [-0.6, 1.0]) for (const z of [-0.85, 0.75]) { const w = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.16, 20).rotateZ(Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x1c1e23, roughness: 0.8 })); w.position.set(x, 0.24, z); w.castShadow = true; dolly.add(w); const sp = new THREE.Mesh(new THREE.BoxGeometry(0.17, 0.3, 0.06), new THREE.MeshStandardMaterial({ color: 0xaab3bd, roughness: 0.5 })); w.add(sp); dWheels.push(w); } }

// порядок рисования «от ближнего к дальнему»: закрытое передним планом не считается второй раз (кадр дешевле на треть)
const order = (o, n) => o.traverse((m) => { if (m.isMesh) m.renderOrder = n; });
order(c1, -3); order(pack.group, -4); order(c2, -2); order(loader.group, -1); order(jet.group, 1);

// ---------- движение ----------
const h1 = jet.floorY + 0.045, tUp = lerp(TL.lift, TL.roll_in, 0.9), Zs = LOAD.z, inD = Math.max(0.8, (TL.next - TL.roll_in) * 1.05);
const zIn = (t) => lerp(Zs.first, LOAD.inside.z, ease.inOut2(ramp(TL.roll_in, TL.roll_in + inD, t)));
const xIn = (t) => LOAD.inside.x * ease.inOut2(ramp(TL.roll_in + inD * 0.92, TL.roll_in + inD * 0.92 + 1.1, t));
const z2 = (t) => { const d = Math.max(0.6, TL.end - TL.next); return Zs.second - 4.1 * ease.inOut2(ramp(TL.next - 0.1, TL.next + Math.max(d, 1.9) + 0.35, t)); };
const K = [
  [TL.pack, [-3.75, 1.62, 2.55], [0, 1.82, 4.32], 38],
  [TL.hero_in, [-3.4, 2.02, 4.5], [0, 1.93, 4.12], 37],
  [Math.max(TL.close + 0.5, TL.hero_in + 0.35), [-3.6, 1.98, 5.75], [0, 1.88, 4.1], 37.5],
  [lerp(TL.lift, TL.roll_in, 0.72), [-9.2, 2.5, 11.4], [0.9, 3.05, 2.6], 41],
  [TL.roll_in + 0.25, [-9.9, 3.5, 11.9], [1.1, 3.35, 2.1], 41],
  [TL.end, [-6.1, 4.15, 9.3], [0.35, 3.3, 1.5], 38],
];
for (let i = 1; i < K.length; i++) K[i][0] = Math.max(K[i][0], K[i - 1][0] + 0.15);
const ch = (i, j) => monotone(K.map((k) => k[0]), K.map((k) => (j === null ? k[i] : k[i][j])), { m0: 0, m1: 0 });
const cam = { p: [0, 1, 2].map((j) => ch(1, j)), l: [0, 1, 2].map((j) => ch(2, j)), f: ch(3, null) }, look = V(0, 0, 0);

window.sceneDuration = TL.end;
window.renderAt = (tIn) => {
  const t = clamp(tIn, TL.pack, TL.end);
  const shake = pack.update(t, { from: TL.pack - 0.25, heroAt: TL.hero_in });
  const k = ease.inOut2(ramp(TL.close, Math.min(TL.close + 0.85, TL.lift + 0.1), t)), vel = k > 0 && k < 1 ? 1 : 0, slam = dampedCos(t - Math.min(TL.close + 0.85, TL.lift + 0.1), 3, 5);
  c1.userData.curtain(k, 0.03 * vel * Math.sin(Math.PI * k) + 0.02 * slam, t); c2.userData.curtain(1, 0.004 * Math.sin(t * 2), t);
  pack.group.visible = k < 1;
  const up = ease.inOut2(ramp(TL.lift, tUp, t)), h = lerp(LOAD.h0, h1, up) + 0.006 * dampedCos(t - tUp, 3, 5);
  loader.set(h, t);
  c1.position.set(xIn(t), h + 0.024, zIn(t)); c1.rotation.set(0.005 * shake, 0, 0.007 * shake); c2.position.set(0, h + 0.024, z2(t));
  const dz = 5.5 * (1 - ease.out2(ramp(TL.lift, TL.next, t))); dolly.position.z = 10.9 + dz; for (const w of dWheels) w.rotation.x = -dz / 0.24;
  for (const f of jet.fans) f.rotation.x = t * 1.6;
  const bump = 0.004 * Math.sin(t * 38) * (ramp(TL.roll_in, TL.roll_in + 0.2, t) * (1 - ramp(TL.roll_in + inD - 0.2, TL.roll_in + inD, t))); c1.position.y += bump;
  far.position.set(96 + 4.5 * t, 31 + 1.5 * t, -58 + 1.5 * t); far.rotation.set(0, -0.25, 0.22);

  camera.position.set(cam.p[0](t) + 0.03 * wobble(t * 0.9, 1), cam.p[1](t) + 0.02 * wobble(t * 1.1, 2), cam.p[2](t)); look.set(cam.l[0](t), cam.l[1](t), cam.l[2](t));
  camera.fov = cam.f(t); camera.up.set(0, 1, 0); camera.lookAt(look); camera.updateProjectionMatrix(); sky.position.copy(camera.position); clouds.position.set(camera.position.x, 0, camera.position.z - 1.2 * t);
  const wide = smooth(TL.lift, lerp(TL.lift, TL.roll_in, 0.7), t), ext = lerp(5.5, 13, wide), sc = sun.shadow.camera; sc.left = -ext; sc.right = ext; sc.top = ext; sc.bottom = -ext; sc.near = 1; sc.far = 80; sc.updateProjectionMatrix();
  sun.target.position.set(lerp(0, 1.5, wide), 1.5, lerp(4, 4, wide)); sun.position.copy(sun.target.position).addScaledVector(LOAD.sun, 40);
  st.renderer.render(scene, camera);
  st.post.overlay({ vignette: 0.16, vignetteColor: 0x2a1808 });
  return true;
};
window.ready = true;
