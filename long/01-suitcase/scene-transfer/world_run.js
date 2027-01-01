// Кусок «а»: «глазами чемодана» на полной скорости — люк самолёта, спуск, зал, вираж, рамка, развилка.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { makeFrames, frameAt, frameMatrix, spaced, sweep } from 'kit/sweep.js';
import { clamp, lerp, smooth, monotone, wobble, mulberry32 } from 'kit/util.js';
import { bakedMesh, weld } from 'kit/bake.js';
import { floorsLast } from 'kit/stage.js';
import { shared, makeSuitcase, makeBag, makeGlow, COLORS, std, shadowed } from '/shared/props.js';
import { LaneSet, buildHall } from '/shared/conveyor.js';
import { makeScannerPortal, SCAN } from '/shared/world_scan.js';
import { makeDisplay } from '/shared/textures.js';
import { buildField, duskLights, DUSK } from './dusk.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
export const RUN = {
  // путь: трюм → порог люка → спуск → проём в стене (z = wall) → вираж вправо → прямая (рамка) → развилка влево → выход
  path: [[0, 2.79, -4], [0, 2.79, -1], [0, 2.79, 1.6], [0, 2.77, 2.7], [0, 2.5, 3.8], [0, 1.9, 6.0], [0, 1.25, 8.6], [0, 0.98, 10.6], [0, 0.95, 13], [0, 0.95, 16], [0, 0.95, 19.5],
    [-0.5, 0.95, 22.6], [-2.1, 0.95, 25.4], [-4.7, 0.95, 27.5], [-7.9, 0.95, 28.4], [-11, 0.95, 28.5], [-15, 0.95, 28.5], [-20, 0.95, 28.5], [-26, 0.95, 28.5], [-31, 0.95, 28.5],
    [-33.2, 0.95, 28.7], [-35.2, 0.95, 29.5], [-37.2, 0.95, 31.0], [-39.6, 0.95, 33.4], [-42.5, 0.95, 36.4], [-47, 0.95, 41], [-54, 0.95, 48]],
  wall: 13, portalX: -21.5, forkX: -32.2,
  heroZ0: -0.75,                            // где чемодан в первом кадре (в трюме)
  cam: { back: 0.62, up: 0.42, ahead: 5.2, pitch: 0.17, fov: 80 },
  bank: 0.34, gantry: 3.4,
};

export function buildWorldRun({ TL, env, renderer, aspect }) {
  const P = RUN, rng = mulberry32(61), scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(P.cam.fov, aspect, 0.05, 600);
  const field = buildField({ renderer, skyline: false, detail: false, holdLight: 20 }); scene.add(field.group); field.jet.door(1); field.spill.visible = false;
  // перрон и разметка — только до стены, пол зала — только за ней
  renderer.localClippingEnabled = true; const out1 = [new THREE.Plane(V(0, 0, -1), P.wall + 0.1)], in1 = [new THREE.Plane(V(0, 0, 1), -P.wall - 0.1)], clip = (g, pl) => g.traverse((o) => { if (o.isMesh && o.geometry.type === 'PlaneGeometry' && o.rotation.x < -1.5) o.material.clippingPlanes = pl; }); clip(field.group, out1);
  const dusk = new THREE.Color(DUSK.fog), dark = new THREE.Color(0x0c1626); scene.fog = new THREE.Fog(DUSK.fog, 30, 200); scene.background = new THREE.Color(0x0c1626);
  scene.environment = env; const { hemi, key } = duskLights(scene, 9); key.shadow.camera.far = 60; const lamp = new THREE.PointLight(0xffd9a0, 0, 8, 1.6); scene.add(lamp);

  // ---------- путь и лента ----------
  const raw = spaced(new THREE.CatmullRomCurve3(P.path.map((p) => V(...p)), false, 'centripetal'), 0.12), flat = makeFrames(raw), curv = flat.map((f, i) => { const a = flat[Math.max(0, i - 6)], b = flat[Math.min(flat.length - 1, i + 6)]; return Math.asin(clamp(a.t.x * b.t.z - a.t.z * b.t.x, -1, 1)) / Math.max(0.01, b.s - a.s); });
  const sOf = (fn) => flat.find(fn).s, inFork = (s) => s > sFork - 1.5, sFork = sOf((f) => f.p.x < P.forkX + 1.2);
  const bankAt = (s) => { if (inFork(s)) return 0; let sum = 0, w = 0; for (let k = -14; k <= 14; k++) { const i = clamp(Math.round(s / (flat.length_ / (flat.length - 1))) + k, 0, flat.length - 1); sum += curv[i]; w++; } return clamp((sum / w) * 2.6, -P.bank, P.bank); };
  const path = makeFrames(raw, { bank: bankAt }), W = 0.5, LIP = 0.05, GH = 0.13, lanes = new LaneSet(), cut = (fn) => path.filter(fn);
  const guard = (fr, s) => { if (fr.length > 1) lanes.parts.steel.push(sweep(fr, s < 0 ? [[-W - LIP, -0.01], [-W - LIP, GH], [-W, GH], [-W, 0]] : [[W, 0], [W, GH], [W + LIP, GH], [W + LIP, -0.01]])); };
  const edge = (f, s) => f.p.clone().addScaledVector(f.r, s * (W + LIP)), zL = 28.5;
  // другая ветка развилки — прямо и вправо
  const altRaw = spaced(new THREE.CatmullRomCurve3([V(-29, 0.942, zL), V(-32, 0.942, zL), V(-34, 0.942, zL - 0.25), V(-36, 0.942, zL - 1.1), V(-38.4, 0.942, zL - 2.9), V(-42, 0.942, zL - 6.2), V(-48, 0.942, zL - 12)], false, 'centripetal'), 0.12), alt = makeFrames(altRaw);
  // левый борт нашей ветки цел; правый прерывается, пока ветки не разошлись (и наоборот)
  const gapAt = (f) => { let d = 1e9; for (const a of alt) d = Math.min(d, Math.hypot(a.p.x - f.p.x, a.p.z - f.p.z)); return d; }, sSplit = path.find((f) => f.p.x < -32 && gapAt(f) > 1.12).s, altSplit = alt.find((f) => { let d = 1e9; for (const a of path) d = Math.min(d, Math.hypot(a.p.x - f.p.x, a.p.z - f.p.z)); return f.p.x < -32 && d > 1.12; }).s;
  const sOpen = sOf((f) => f.p.x < -31.6), vis = cut((f) => (f.p.z > 2.1 || f.p.x < -0.2) && f.p.x > -46.2);
  lanes.add(vis, { left: false, right: false, legs: { floorY: 0, every: 2.8, start: 7.4 } }); guard(vis, -1); guard(vis.filter((f) => f.s <= sOpen), 1); guard(vis.filter((f) => f.s >= sSplit), 1);
  const altV = alt.filter((f) => f.p.x < -32.1); lanes.add(altV, { left: false, right: false }); guard(altV, 1); guard(altV.filter((f) => f.s >= altSplit), -1);
  const hz = (fr, s) => { if (fr.length > 1) lanes.parts.hazard.push(sweep(fr, s < 0 ? [[-W + 0.003, GH - 0.01], [-W + 0.003, 0.012]] : [[W - 0.003, 0.012], [W - 0.003, GH - 0.01]], { uScale: 0.4 })); };
  hz(vis.filter((f) => f.s >= sSplit && f.s < sSplit + 1.8), 1); hz(altV.filter((f) => f.s >= altSplit && f.s < altSplit + 1.8), -1); hz(vis.filter((f) => f.p.x < -4 && f.p.x > -7.6), -1); hz(vis.filter((f) => f.p.z < 12 && f.p.z > 10.8), -1); hz(vis.filter((f) => f.p.z < 12 && f.p.z > 10.8), 1);
  lanes.mats.belt.color.setRGB(1.25, 1.25, 1.3); lanes.mats.steel.metalness = 0.5;
  scene.add(lanes.build());
  { const f = vis[0], r = shadowed(new THREE.Mesh(new THREE.CylinderGeometry(0.078, 0.078, 1.08, 24).rotateZ(Math.PI / 2), std(0xaab4c0, 0.35, 0.6))); r.position.set(f.p.x, f.p.y - 0.08, f.p.z); scene.add(r); }      // концевой вал у порога люка

  // ---------- нос развилки: мигающий клин ----------
  const splitP = edge(path.find((f) => f.s >= sSplit), 1).lerp(edge(alt.find((f) => f.s >= altSplit), -1), 0.5), nose = new THREE.Group(); nose.position.copy(splitP).setY(0.95); scene.add(nose);
  const htex = shared().tex.hazard.clone(); htex.repeat.set(1.4, 1.1); const post = shadowed(new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.17, 0.5, 28), new THREE.MeshStandardMaterial({ map: htex, roughness: 0.45 }))); post.position.set(-0.3, 0.2, 0); nose.add(post);
  const cap = shadowed(new THREE.Mesh(new THREE.CylinderGeometry(0.19, 0.19, 0.06, 28), std(0x1c8fa8, 0.4))); cap.position.set(-0.3, 0.48, 0); nose.add(cap);
  const nLed = new THREE.Mesh(new THREE.SphereGeometry(0.07, 16, 12), new THREE.MeshBasicMaterial({ color: 0xffb640, toneMapped: false })); nLed.position.set(-0.3, 0.56, 0); nose.add(nLed); const nGlow = makeGlow(0xffb640, 1.5, 0.8); nGlow.position.copy(nLed.position); nose.add(nGlow);

  // ---------- стена с проёмом ----------
  const wall = new THREE.Group(); scene.add(wall);
  {
    const m = new THREE.MeshLambertMaterial({ color: 0x9aa7cc }), box = (w, h, x, y) => { const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.4), m); b.position.set(x, y, P.wall + (x ? 0.2 : 0.19)); b.receiveShadow = true; wall.add(b); };
    box(40, 5.4, -21.4, 2.7); box(40, 5.4, 21.4, 2.7); box(2.9, 2.97, 0, 3.9); box(2.8, 0.55, 0, 0.275);
    const up = new THREE.Mesh(new THREE.BoxGeometry(84, 7.4, 0.36), new THREE.MeshLambertMaterial({ color: 0x7c89b2 })); up.position.set(0, 9.1, P.wall + 0.24); wall.add(up);
    const coping = new THREE.Mesh(new THREE.BoxGeometry(84, 0.3, 0.7), new THREE.MeshLambertMaterial({ color: 0x56618a })); coping.position.set(0, 5.5, P.wall + 0.2); wall.add(coping);
    for (let i = -5; i <= 5; i++) if (i) { const x = i * 4.2, l = new THREE.Mesh(new RoundedBoxGeometry(0.5, 0.12, 0.16, 2, 0.03), new THREE.MeshBasicMaterial({ color: 0xffdca0, toneMapped: false })); l.position.set(x, 4.3, P.wall - 0.1); const g = makeGlow(0xffb766, 4.6, 0.7); g.position.set(x, 3.7, P.wall - 0.15); wall.add(l, g); }
    // коробка зала: снаружи через проём видна темнота, а не небо
    const shell = new THREE.Mesh(new THREE.BoxGeometry(150, 12.6, 90), new THREE.MeshBasicMaterial({ color: 0x0c1626, side: THREE.BackSide, fog: false })); shell.position.set(0, 6.2, P.wall + 0.45 + 45); shell.renderOrder = 5; scene.add(shell);
    const led = new THREE.MeshBasicMaterial({ color: 0xffc27a, toneMapped: false }), f = std(0xe8912a, 0.5), add = (w, h, x, y, mt, z, d) => { const b = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 2, 0.02), mt); b.position.set(x, y, z); wall.add(b); };
    for (const x of [-1.42, 1.42]) { add(0.14, 1.95, x, 1.48, f, P.wall - 0.03, 0.12); add(0.04, 1.8, x * 0.93, 1.48, led, P.wall - 0.06, 0.05); } add(2.98, 0.14, 0, 2.47, f, P.wall - 0.03, 0.12); add(2.6, 0.04, 0, 2.37, led, P.wall - 0.06, 0.05);
    const gl = makeGlow(0xffb766, 6, 0.35); gl.position.set(0, 1.8, P.wall - 0.3); wall.add(gl); wall.userData.glow = gl;
  }

  // ---------- рамка-сканер с большим табло навстречу ----------
  const sPortal = sOf((f) => f.p.x < P.portalX), portal = makeScannerPortal({ withDisplay: false }); portal.group.position.set(P.portalX, 0.95, zL); portal.group.rotation.y = Math.PI; scene.add(portal.group);
  const ledM = new THREE.MeshBasicMaterial({ color: 0x8fc4ff, toneMapped: false }), disp = makeDisplay(10), board = new THREE.Group(); portal.group.add(board);
  {
    const strip = (w, h, d, x, y, z) => { const m = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 2, 0.01), ledM); m.position.set(x, y, z); portal.group.add(m); };
    for (const z of [-0.78, 0.78]) strip(0.014, 1.0, 0.05, -0.435, 0.5, z); strip(0.014, 0.05, 1.5, -0.435, portal.height, 0);
    const b = shadowed(new THREE.Mesh(new RoundedBoxGeometry(0.12, 0.56, 1.72, 3, 0.04), shared().mat.charcoal)); b.position.set(-0.38, portal.height + 0.42, 0); board.add(b);
    const s = new THREE.Mesh(new THREE.PlaneGeometry(1.6, 0.44), new THREE.MeshBasicMaterial({ map: disp.texture, toneMapped: false })); s.position.set(-0.445, portal.height + 0.42, 0); s.rotation.y = -Math.PI / 2; board.add(s);
  }
  const pGlow = makeGlow(0x35ff7a, 5, 0); pGlow.position.set(-0.3, 0.9, 0); portal.group.add(pGlow);

  // ---------- рамки с лампами над лентой ----------
  const gm = std(0x3a4557, 0.6, 0.4), lm = new THREE.MeshBasicMaterial({ color: 0xffe2b0, toneMapped: false }), gs = [];
  for (let s = sOf((f) => f.p.z > P.wall + 2.2); s < path.length_ - 13; s += P.gantry) { if (Math.abs(s - sPortal) < 1.9 || (s > sOpen - 1 && s < sSplit + 2.6)) continue; gs.push(s); }
  const gPost = new THREE.InstancedMesh(new THREE.BoxGeometry(0.08, 2.5, 0.08), gm, gs.length * 2), gBar = new THREE.InstancedMesh(new THREE.BoxGeometry(0.1, 0.1, 1.72), gm, gs.length), gLamp = new THREE.InstancedMesh(new THREE.BoxGeometry(0.2, 0.05, 1.2), lm, gs.length), m4 = new THREE.Matrix4(), F = {};
  gs.forEach((s, i) => { const f = frameAt(path, s, F), yaw = new THREE.Matrix4().makeBasis(V(f.t.x, 0, f.t.z).normalize(), V(0, 1, 0), V(f.r.x, 0, f.r.z).normalize()); [-1, 1].forEach((k, j) => gPost.setMatrixAt(i * 2 + j, yaw.clone().setPosition(f.p.clone().setY(1.25).addScaledVector(V(f.r.x, 0, f.r.z).normalize(), k * 0.86)))); gBar.setMatrixAt(i, yaw.clone().setPosition(f.p.x, 2.5, f.p.z)); gLamp.setMatrixAt(i, yaw.clone().setPosition(f.p.x, 2.43, f.p.z)); });
  scene.add(gPost, gBar, gLamp);

  // ---------- зал ----------
  const keep = [new THREE.Box3(V(-40, 0, -30), V(40, 20, P.wall + 1))];
  for (const fr of [path, alt]) for (let i = 0; i < fr.length; i += 10) { const p = fr[i].p; if (p.z > P.wall - 1) keep.push(new THREE.Box3(V(p.x - 1.5, 0, p.z - 1.5), V(p.x + 1.5, 3.2, p.z + 1.5))); }
  const hall = buildHall({ seed: 23, floorY: 0, cx: -22, cz: 38, sizeX: 84, sizeZ: 50, keepOut: keep, lampY: 7.4, columnH: 11, speed: 2.4, ramps: 9, bagEvery: 3.4, legEvery: 4, levels: [{ y: 0.95, axis: 'x', spacing: 5.2, width: 1.0 }, { y: 3.3, axis: 'z', spacing: 8, width: 1.0, offset: 1 }, { y: 5.0, axis: 'x', spacing: 9, width: 1.0, offset: 3 }] });
  hall.group.traverse((o) => { o.castShadow = false; }); clip(hall.group, in1); scene.add(hall.group);

  // ---------- выход на вечерний свет ----------
  const sEnd = sOf((f) => f.p.x < -43), exit = new THREE.Group(), fe = frameAt(path, sEnd + 4.6, {}); exit.position.set(fe.p.x, 0, fe.p.z); exit.rotation.y = Math.atan2(-fe.t.x, -fe.t.z); scene.add(exit);
  {
    const m = new THREE.MeshLambertMaterial({ color: 0x33415f }), box = (w, h, x, y) => { const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.3), m); b.position.set(x, y, 0); exit.add(b); }; box(9, 7, -5.8, 3.5); box(9, 7, 5.8, 3.5); box(2.6, 4.4, 0, 4.8); box(2.6, 0.5, 0, 0.25);
    const c = document.createElement('canvas'); c.width = 8; c.height = 128; const g = c.getContext('2d'), gr = g.createLinearGradient(0, 0, 0, 128); [[0, '#8f86c8'], [0.45, '#ffb58a'], [0.72, '#ffe0a8'], [0.78, '#c98a78'], [1, '#6a5a7c']].forEach(([k, q]) => gr.addColorStop(k, q)); g.fillStyle = gr; g.fillRect(0, 0, 8, 128); const tx = new THREE.CanvasTexture(c); tx.colorSpace = THREE.SRGBColorSpace;
    const sk = new THREE.Mesh(new THREE.PlaneGeometry(2.7, 2.2), new THREE.MeshBasicMaterial({ map: tx, fog: false, toneMapped: false })); sk.position.set(0, 1.55, -0.05); exit.add(sk);
    const f = std(0xe8912a, 0.5); for (const x of [-1.33, 1.33]) { const b = new THREE.Mesh(new RoundedBoxGeometry(0.14, 2.2, 0.14, 2, 0.03), f); b.position.set(x, 1.55, 0.2); exit.add(b); } const t = new THREE.Mesh(new RoundedBoxGeometry(2.8, 0.14, 0.14, 2, 0.03), f); t.position.set(0, 2.66, 0.2); exit.add(t);
    const gl = makeGlow(0xffb878, 7.5, 0.55); gl.position.set(0, 1.6, 0.5); exit.add(gl);
  }

  // ---------- чемоданы ----------
  const hero = weld(makeSuitcase({ hero: true })), D = hero.userData.dims; hero.matrixAutoUpdate = false; scene.add(hero);
  const s0 = sOf((f) => f.p.z > P.heroZ0), sWall = sOf((f) => f.p.z > P.wall), vW = (sWall - s0) / (TL.wall - TL.start), heroS = monotone([TL.start, lerp(TL.start, TL.wall, 0.5), TL.wall, TL.scan, TL.fork, TL.race], [s0, s0 + (sWall - s0) * 0.33, sWall, sPortal, sOpen + 1.1, sEnd], { m0: vW * 0.45 });
  // попутчики: соседние прямые (обгоняем и навстречу) и один впереди, который на развилке уходит вправо
  const near = [], addNear = (kind, c, pos, sc = 1) => { const b = bakedMesh(makeBag(kind, { color: COLORS.bags[c], scale: sc })); b.castShadow = true; b.matrixAutoUpdate = false; scene.add(b); near.push({ b, pos }); };
  const side = new LaneSet(), sideDefs = [[V(-8.6, 0.95, 26.72), V(-29.5, 0.95, 26.72), 5.2, 9], [V(-30, 0.95, 30.28), V(-5.4, 0.95, 30.28), 3.4, 10], [V(1.9, 0.95, 21.8), V(1.9, 0.95, 14.2), 3.2, 3], [V(-43.4, 0.95, 39.7), V(-37.2, 0.95, 33.5), 3.0, 3], [V(-40.6, 0.95, 31.9), V(-45.8, 0.95, 37.1), 3.0, 3]];
  side.mats.belt.color.setRGB(1.25, 1.25, 1.3); side.mats.steel.metalness = 0.5;
  sideDefs.forEach(([a, b, v, n], li) => { const fr = makeFrames([a, b]), L = fr[1].s; side.add(fr, { legs: { floorY: 0, every: 2.8 } }); for (let i = 0; i < n; i++) { const q = ((i + 0.3 + 0.4 * rng()) / n) * L, yaw = rng.range(-0.2, 0.2), kind = ['suitcase', 'duffel', 'suitcase', 'box', 'suitcase', 'backpack', 'suitcase'][(i + li) % 7]; addNear(kind, (i * 3 + li) % 10, (t, out) => { const s = (((q + v * t) % L) + L) % L, k = smooth(0, 0.5, s) * (1 - smooth(L - 0.5, L, s)); return frameMatrix(frameAt(fr, s, F), out).multiply(m4.makeRotationY(yaw)).scale(V(1, 1, 1).multiplyScalar(Math.max(0.001, k))); }, rng.range(0.95, 1.1)); } });
  scene.add(side.build());
  const sAlt0 = sOf((f) => f.p.x <= -29), tF = TL.fork, lead = (gap, kF, kind, c) => addNear(kind, c, (t, out) => {
    const s = lerp(heroS(t), heroS(tF), 1 - kF) + gap; return s > sAlt0 ? frameMatrix(frameAt(alt, s - sAlt0, F), out) : frameMatrix(frameAt(path, s, F), out);
  });
  lead(3.3, 0.8, 'suitcase', 2); lead(8.2, 0.66, 'suitcase', 0);

  const look = V(0, 0, 0), up = V(0, 1, 0), vp = V(0, 0, 0), c1 = new THREE.Color();
  function update(t) {
    const s = heroS(t), v = Math.max(0, heroS.d(t)), vn = clamp(v / 13), f = frameAt(path, s, F), p = f.p.clone(), T = f.t.clone(), U = f.u.clone(), R = f.r.clone();
    const inside = smooth(P.wall - 8.5, P.wall + 2.5, p.z + (p.x < -0.2 ? 20 : 0)), past = p.z > P.wall + 1.2 || p.x < -0.2;
    field.group.visible = !past; wall.visible = !past; hall.group.visible = p.z > 1.0 || past;
    frameMatrix(f, hero.matrix); hero.matrix.multiply(m4.makeRotationFromEuler(new THREE.Euler(0.014 * wobble(t * 9, 1) * vn, 0.045 * wobble(t * 3.1, 2) * vn, 0.01 * wobble(t * 11, 3) * vn))); hero.matrixWorldNeedsUpdate = true;
    hero.userData.tag.userData.pose({ alpha: 4.5 - 0.22 * vn + 0.07 * wobble(t * 5, 7), curl: 0.32, flutter: 0.1 + 0.3 * vn, phase: t * 27, twist: 0.12 * wobble(t * 4, 8), minY: hero.userData.tagFloor });
    for (const n of near) { n.pos(t, n.b.matrix); n.b.matrixWorldNeedsUpdate = true; } hall.update(t); lanes.scroll(s); side.scroll(4 * t);

    // рамка: бегут цифры → номер найден → зелёная вспышка ровно под рамкой
    const tl = TL.scan, lock = smooth(tl - 0.62, tl - 0.42, t), ok = smooth(tl - 0.4, tl - 0.28, t) * (1 - smooth(tl + 0.5, tl + 0.9, t)), hx = s - sPortal;
    const shown = SCAN.digits.map((d, i) => (t > tl - 1.15 + i * 0.07 ? d : Math.floor(t * 24 + i * 3.7) % 10)); disp.draw(shown, ok > 0.5 ? 'ok' : 'scan', 0.5 + 0.5 * Math.sin(t * 9));
    portal.update(t, { active: 1, lock, ok: smooth(tl - 0.4, tl + 0.35, t), hero: Math.abs(hx) < 1.4 ? { x: hx, halfL: D.L / 2, halfW: D.W / 2, top: D.T, tagX: hx + 0.3, tagZ: 0 } : null });
    ledM.color.setHex(0x8fc4ff).lerp(c1.setHex(0x3dff86), ok); pGlow.material.opacity = 0.13 * ok;
    const bl = Math.pow(0.5 + 0.5 * Math.sin(t * 9), 2); nLed.material.color.setRGB(1, 0.5 + 0.25 * bl, 0.15 + 0.2 * bl); nGlow.material.opacity = 0.35 + 0.5 * bl;

    // камера — над задней кромкой чемодана
    const C = P.cam, sh = 0.004 + 0.009 * vn, ahead = frameAt(path, s + C.ahead, {}), ent = smooth(TL.start, TL.start + 0.7, t);
    camera.position.copy(p).addScaledVector(T, -C.back).addScaledVector(U, D.T + C.up + sh * wobble(t * 23, 11)).addScaledVector(R, sh * wobble(t * 17, 12));
    look.copy(p).addScaledVector(T, C.ahead).lerp(ahead.p, 0.6).addScaledVector(U, D.T + C.up - C.ahead * C.pitch); up.set(0, 1, 0).lerp(U, 0.9).normalize(); camera.up.copy(up);
    camera.fov = lerp(66, C.fov + 5 * vn, ent); camera.lookAt(look); camera.updateProjectionMatrix(); camera.updateMatrixWorld();

    // свет и туман: сумерки → тёмный зал
    scene.fog.color.copy(dusk).lerp(dark, inside); scene.fog.near = lerp(30, 7, inside); scene.fog.far = lerp(200, 62, inside); scene.background.copy(scene.fog.color);
    hemi.color.setHex(DUSK.hemiSky).lerp(c1.setHex(0x86a6e6), inside); hemi.groundColor.setHex(DUSK.hemiGround).lerp(c1.setHex(0x20202e), inside); hemi.intensity = lerp(2.5, 1.05, inside);
    key.color.setHex(DUSK.key).lerp(c1.setHex(0xffdcae), inside); key.intensity = lerp(DUSK.keyI * 0.8, 1.7, inside); key.target.position.copy(p).addScaledVector(T, 4); key.position.copy(key.target.position).add(vp.set(lerp(-30, -5, inside), lerp(17, 15, inside), lerp(-3, -5, inside)));
    scene.environmentIntensity = lerp(DUSK.env, 0.36, inside); wall.userData.glow.material.opacity = 0.35 * smooth(0.3, 5, P.wall - camera.position.z);
    let pulse = 0; for (const g of gs) pulse = Math.max(pulse, Math.exp(-Math.pow((g - s - 0.4) / 0.9, 2))); lamp.intensity = inside * (1.5 + 6 * pulse); lamp.position.copy(p).addScaledVector(U, 1.5).addScaledVector(T, 0.5);
    lamp.color.setHex(0xffd9a0).lerp(c1.setHex(0x3dff86), ok * smooth(4, 0.5, Math.abs(hx))); lamp.intensity += 4 * ok * smooth(3, 0.3, Math.abs(hx)); field.sky.position.copy(camera.position);

    vp.copy(look).project(camera); const out = smooth(TL.race - 0.16, TL.race, t), flash = Math.exp(-Math.pow((t - tl) / 0.11, 2));
    return { vignette: 0.44, flash: Math.max(0.2 * flash, 0.5 * out), flashColor: out > 0.01 ? 0xffc890 : 0x46ff8e, blur: 0.2 * Math.pow(vn, 1.5) * ent * (1 - 0.85 * smooth(tl - 0.75, tl - 0.5, t) * (1 - smooth(tl - 0.12, tl + 0.05, t))), center: [clamp(0.5 + vp.x / 2, 0.2, 0.8), clamp(0.5 + vp.y / 2, 0.3, 0.8)], keep: [0.5, 0.0, 0.36, 0.5] };
  }
  floorsLast(scene, 4);
  return { scene, camera, update, debug: { heroS, sPortal, sOpen, sSplit, altSplit, len: path.length_ } };
}
