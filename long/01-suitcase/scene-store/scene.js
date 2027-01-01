// Глава «Магазин»: A — чемодан ждёт хозяина три месяца (три листа календаря), потом уезжает;
//                  B — весы: чемоданы покупают не глядя, на вес, растёт столбик монет.
// Букв и цифр в кадре нет. Времена — timeline.json.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Post } from 'kit/post.js';
import { clamp, lerp, ramp, smooth, ease, hop, dampedCos, mulberry32, wobble, TAU } from 'kit/util.js';
import { makeSuitcase, makeBag } from '/shared/props.js';
import { glowTexture } from '/shared/textures.js';

const q = new URLSearchParams(location.search);
const W = Number(q.get('w')) || 1920, H = Number(q.get('h')) || 1080;
const canvas = document.getElementById('c');
canvas.width = W; canvas.height = H; canvas.style.width = W + 'px'; canvas.style.height = H + 'px';
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W, H, false);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NeutralToneMapping;
const TL = await (await fetch('./timeline.json')).json();
const env = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
const post = new Post(renderer, W, H);
const sh = (m) => { m.castShadow = true; m.receiveShadow = true; return m; };
const mat = (color, roughness = 0.6, metalness = 0, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness, metalness, ...extra });
const box = (w, h, d, m, r = 0.015) => sh(new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 3, r), m));
const at = (o, x, y, z) => { o.position.set(x, y, z); return o; };
function shadowBox(l, s, far = 20) { l.castShadow = true; l.shadow.mapSize.set(2048, 2048); l.shadow.radius = 5; l.shadow.bias = -0.0006; l.shadow.normalBias = 0.01; Object.assign(l.shadow.camera, { left: -s, right: s, top: s, bottom: -s, near: 0.5, far }); }

// ---------------------------------------------------------------- A: полка и календарь
function buildWait() {
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0x1a2433); scene.environment = env;
  const camera = new THREE.PerspectiveCamera(33, W / H, 0.05, 60);
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(14, 8), mat(0x7f95a8, 0.9)); wall.position.set(0, 1.5, -0.62); wall.receiveShadow = true; scene.add(wall);
  const wood = mat(0xa9713f, 0.6), steel = mat(0x56606e, 0.45, 0.5);
  for (const y of [-0.03, 0.98]) scene.add(at(box(5.4, 0.06, 0.95, wood, 0.012), 0, y, -0.12));
  for (const x of [-2.55, 2.55]) scene.add(at(box(0.08, 3.2, 0.9, steel, 0.01), x, 0.6, -0.12));
  const sun = new THREE.DirectionalLight(0xffffff, 2); shadowBox(sun, 3.2); scene.add(sun, sun.target); sun.target.position.set(0, 0.3, 0);
  const hemi = new THREE.HemisphereLight(0xdfeaff, 0x4a3a2c, 0.8); scene.add(hemi);
  // соседи на полке и наш (не жёлтый: наш жёлтый герой сюда не попал)
  const stand = (s, x, ry = 0, k = 1) => { const g = new THREE.Group(); s.rotation.z = Math.PI / 2; s.position.set(0.14 * k, 0.35 * k + 0.055 * k, 0); s.scale.setScalar(k); g.add(s); g.rotation.y = -Math.PI / 2 + ry; g.position.set(x, 0, 0); scene.add(g); return g; };
  stand(makeSuitcase({ color: 0x3b3f49 }), -1.72, 0.12); stand(makeSuitcase({ color: 0x6f4a8e }), 1.95, -0.2, 0.92);
  const rng = mulberry32(4);
  for (const [k, x, c] of [['box', -1.9, 0xa98658], ['duffel', -0.75, 0x35508f], ['backpack', 1.35, 0xb5483f]]) { const b = makeBag(k, { color: c, scale: 1.05 }); b.position.set(x, 1.01, 0); b.rotation.y = rng.range(-0.4, 0.4); scene.add(b); }
  const who = new THREE.Group(); scene.add(who);
  const s = makeSuitcase({ color: 0x2f8f7c }); const g = new THREE.Group(); s.rotation.z = Math.PI / 2; s.position.set(0.14, 0.405, 0); g.add(s); g.rotation.y = -Math.PI / 2 + 0.22; who.add(g);
  // пыль на верхней кромке копится с каждым месяцем
  const dust = new THREE.Mesh(new THREE.BoxGeometry(0.40, 0.012, 0.2), mat(0xcfc8ba, 1, 0, { transparent: true })); dust.position.set(0, 0.765, 0); dust.rotation.y = 0.22; who.add(dust);
  // календарь: три листа без букв, дни зачёркиваются
  const cal = new THREE.Group(); cal.position.set(-0.86, 0.47, -0.57); scene.add(cal);
  cal.add(at(box(0.66, 0.74, 0.03, mat(0x8c3f38, 0.6), 0.02), 0, 0, 0));
  const N = 30, px = 560;
  const sheets = [0, 1, 2].map((k) => {
    const c = document.createElement('canvas'); c.width = px; c.height = 620; const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
    const piv = new THREE.Group(); piv.position.set(0, 0.34, 0.022 + (2 - k) * 0.004); cal.add(piv);
    const geo = new THREE.PlaneGeometry(0.6, 0.66, 1, 14).translate(0, -0.33, 0), m = sh(new THREE.Mesh(geo, mat(0xffffff, 0.85, 0, { map: tex, side: THREE.DoubleSide }))); piv.add(m);
    return { c, g: c.getContext('2d'), tex, piv, m, geo, base: geo.attributes.position.array.slice(), k, n: -1, head: ['#e2574c', '#e2a33a', '#3f8fbf'][k] };
  });
  function paint(o, n) {
    if (o.n === n) return; o.n = n; const { g: x, c } = o;
    x.fillStyle = '#fbf7ee'; x.fillRect(0, 0, c.width, c.height); x.fillStyle = o.head; x.fillRect(0, 0, c.width, 96);
    x.fillStyle = '#ffffff'; for (const q2 of [150, 410]) { x.beginPath(); x.arc(q2, 48, 15, 0, TAU); x.fill(); }
    for (let i = 0; i < N; i++) {
      const cx = 62 + (i % 6) * 87, cy = 150 + Math.floor(i / 6) * 93; x.fillStyle = '#e6dfd0'; x.beginPath(); x.roundRect(cx - 34, cy - 34, 68, 68, 12); x.fill();
      if (i < n) { x.strokeStyle = '#d2453a'; x.lineWidth = 11; x.lineCap = 'round'; x.beginPath(); x.moveTo(cx - 21, cy - 21); x.lineTo(cx + 21, cy + 21); x.moveTo(cx + 21, cy - 21); x.lineTo(cx - 21, cy + 21); x.stroke(); }
    }
    o.tex.needsUpdate = true;
  }
  const T = [0, TL.m1, TL.m2, TL.m3], L = new THREE.Vector3(), day = new THREE.Color(0xfff2dd), night = new THREE.Color(0x6f8fd0);
  return { scene, camera, update(t) {
    sheets.forEach((o, k) => {
      paint(o, Math.floor(N * ramp(T[k] + 0.12, T[k + 1] - 0.12, t) + 1e-6));
      const f = ramp(T[k + 1], T[k + 1] + 0.55, t), e = ease.in2(f), p = o.geo.attributes.position; o.piv.visible = f < 1;
      for (let i = 0; i < p.count; i++) { const y = o.base[i * 3 + 1], u = -y / 0.66; p.array[i * 3 + 2] = Math.sin(u * 2.4) * 0.16 * smooth(0, 0.35, f) + 0.004 * u * Math.sin(t * 6 + k); } p.needsUpdate = true; o.geo.computeVertexNormals();
      o.piv.position.set(e * 0.55, 0.34 + 0.16 * hop(f, 1.0) - e * 0.95, 0.022 + (2 - k) * 0.004 + f * 0.5); o.piv.rotation.set(-f * 1.3, 0, -f * 1.5);
    });
    // дни бегут: свет ходит по дуге и темнеет; к концу — ровный день
    const run = smooth(0.1, 0.5, t) * (1 - smooth(TL.m3 - 0.15, TL.m3 + 0.25, t)), ph = t * TAU * 1.15, d = 0.5 + 0.5 * Math.cos(ph), lit = lerp(1, lerp(0.3, 1, smooth(0.1, 0.9, d)), run);
    sun.position.set(lerp(1.6, 3.4 * Math.sin(ph * 0.5), run), 1.9, 6.2); sun.intensity = 2.5 * lit; sun.color.copy(night).lerp(day, lit); hemi.intensity = 0.3 + 0.6 * lit; scene.environmentIntensity = 0.15 + 0.3 * lit;
    const out = ease.in2(ramp(TL.leave, TL.sale, t)); who.position.set(0.28 + out * 2.9, 0, 0.1 + 0.25 * smooth(TL.leave - 0.35, TL.leave, t)); who.rotation.z = -0.07 * hop(t - TL.leave + 0.35, 0.4) - 0.04 * out;
    dust.material.opacity = 0.9 * smooth(TL.m1, TL.m3, t) * (1 - smooth(TL.leave - 0.35, TL.leave - 0.1, t)); dust.visible = dust.material.opacity > 0.01;
    const a = ease.inOutSine(ramp(0, TL.m3, t)), b = ease.inOutSine(ramp(TL.m3, TL.sale, t));
    camera.position.set(lerp(lerp(-0.75, -0.1, a), 0.85, b), lerp(0.62, 0.72, a), lerp(lerp(2.35, 3.05, a), 3.5, b) - 0.57 * (1 - a)); L.set(lerp(lerp(-0.62, -0.28, a), 0.75, b), lerp(0.36, 0.3, a), -0.3); camera.lookAt(L);
    return { vignette: 0.42 };
  } };
}

// ---------------------------------------------------------------- B: весы
function buildScale() {
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0xe9c894); scene.environment = env; scene.environmentIntensity = 0.5;
  const camera = new THREE.PerspectiveCamera(34, W / H, 0.05, 60);
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(24, 12), mat(0xe3b578, 0.95)); wall.position.set(0, 3, -3.2); wall.receiveShadow = true; scene.add(wall);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(24, 14).rotateX(-Math.PI / 2), mat(0x9c6a3f, 0.55)); floor.receiveShadow = true; scene.add(floor);
  for (let i = 0; i < 24; i++) { const p = new THREE.Mesh(new THREE.BoxGeometry(0.012, 0.004, 14), mat(0x6f4828, 0.8)); p.position.set((i - 12) * 0.62, 0.001, 0); scene.add(p); }
  // стеллажи магазина в глубине: полки с чужими сумками
  const wood = mat(0x7d4f2b, 0.6), rng = mulberry32(31);
  for (let r = 0; r < 3; r++) { scene.add(at(box(15, 0.07, 0.9, wood, 0.01), 0, 0.55 + r * 0.95, -2.7)); for (let i = 0; i < 16; i++) { const b = makeBag(rng.pick(['duffel', 'backpack', 'box', 'suitcase']), { color: rng.pick([0x2f7f8a, 0xb5483f, 0x35508f, 0x6f4a8e, 0x5d7a3a, 0x3c8f6e]), scale: 1.3 }); b.position.set((i - 7.5) * 0.9 + rng.range(-0.05, 0.05), 0.59 + r * 0.95, -2.68); b.rotation.y = rng.range(-0.5, 0.5); scene.add(b); } }
  const key = new THREE.DirectionalLight(0xffe9c8, 2.7); key.position.set(3.2, 5, 4.5); shadowBox(key, 4); scene.add(key, key.target); scene.add(new THREE.HemisphereLight(0xfff3e0, 0x7a5230, 0.75));
  // весы: станина, площадка, колонна, циферблат без цифр
  const red = mat(0xc8463a, 0.4), steel = mat(0xb9c2cc, 0.3, 0.75), dark = mat(0x2b2e36, 0.5), S = new THREE.Group(); scene.add(S); S.position.set(0, 0, -0.1);
  S.add(at(box(1.2, 0.16, 0.86, red, 0.04), 0, 0.09, 0)); const plate = at(box(1.12, 0.05, 0.8, steel, 0.02), 0, 0.225, 0); S.add(plate);
  S.add(at(box(0.16, 1.5, 0.16, red, 0.04), 0, 0.85, -0.52)); const dial = new THREE.Group(); dial.position.set(0, 1.82, -0.46); S.add(dial);
  const disc = (r, d, m) => sh(new THREE.Mesh(new THREE.CylinderGeometry(r, r, d, 64).rotateX(Math.PI / 2), m)); dial.add(at(disc(0.5, 0.14, red), 0, 0, 0), at(disc(0.44, 0.02, mat(0xfbf7ee, 0.6)), 0, 0, 0.072));
  for (let i = 0; i <= 40; i++) { const a = lerp(-2.3, 2.3, i / 40), big = i % 5 === 0, tk = new THREE.Mesh(new THREE.BoxGeometry(big ? 0.018 : 0.008, big ? 0.075 : 0.04, 0.004), i > 32 ? red : dark); tk.position.set(Math.sin(a) * (big ? 0.37 : 0.387), Math.cos(a) * (big ? 0.37 : 0.387), 0.085); tk.rotation.z = -a; dial.add(tk); }
  const needle = new THREE.Group(); needle.position.z = 0.1; dial.add(needle); needle.add(at(new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.4, 0.008), mat(0xd2453a, 0.4)), 0, 0.14, 0), at(disc(0.04, 0.03, dark), 0, 0, 0.005));
  const hits = [TL.w1, TL.w2, TL.w3], w = [0.28, 0.27, 0.3], cols = [0x2f8f7c, 0x35508f, 0xb5483f], D = 0.38;
  const drop = cols.map((c, k) => { const s = makeSuitcase({ color: c }); s.scale.setScalar(1.08); scene.add(s); return s; });
  // монеты: столбик растёт после каждого чемодана
  const gold = mat(0xffc53a, 0.32, 0.35, { emissive: 0xd98a00, emissiveIntensity: 0.35 }), coinG = new THREE.CylinderGeometry(0.15, 0.15, 0.036, 40), coins = []; for (let i = 0; i < 24; i++) { const c = sh(new THREE.Mesh(coinG, gold)); scene.add(c); coins.push(c); }
  scene.add(at(box(0.7, 0.05, 0.6, mat(0xb07a45, 0.5), 0.015), 1.32, 0.637, 0.05)); for (const [x, z] of [[-0.28, -0.22], [0.28, -0.22], [-0.28, 0.22], [0.28, 0.22]]) scene.add(at(box(0.055, 0.62, 0.055, mat(0x7d4f2b, 0.6), 0.01), 1.32 + x, 0.31, 0.05 + z));
  const L = new THREE.Vector3(), r5 = mulberry32(8), jit = coins.map(() => [r5.range(-0.012, 0.012), r5.range(-0.012, 0.012)]);
  return { scene, camera, update(t) {
    let val = 0, dip = 0;
    hits.forEach((h, k) => { const on = t >= h ? 1 - dampedCos(t - h, 1.7, 3.4) : 0; val += w[k] * on; dip += t >= h ? 0.014 * (1 - dampedCos(t - h, 4, 8)) + 0.02 * hop(t - h, 0.14) : 0; });
    plate.position.y = 0.225 - dip; needle.rotation.z = -lerp(-2.3, 2.3, clamp(val + 0.004 * wobble(t * 9, 3), 0, 1)); dial.rotation.z = hits.reduce((a, h) => a + 0.03 * dampedCos(t - h, 5, 7) * (t >= h ? 1 : 0), 0);
    drop.forEach((s, k) => {
      const f = ramp(hits[k] - D, hits[k], t), y0 = 0.25 + k * 0.315, rest = plate.position.y + 0.025 + k * 0.315; s.visible = f > 0;
      s.position.set([0.02, -0.05, 0.03][k] + (1 - f) * [-0.5, 0.4, -0.35][k], lerp(y0 + 2.9, rest, ease.in2(f)) + (f >= 1 ? 0.035 * hop(t - hits[k], 0.16) : 0), -0.1); s.rotation.set(0, [0.1, -0.16, 0.07][k] + (1 - f) * 0.5, (1 - f) * [0.5, -0.45, 0.4][k]);
      for (let j = k + 1; j < 3; j++) s.position.y -= 0.012 * hop(t - hits[j], 0.12);
    });
    coins.forEach((c, i) => { const k = Math.floor(i / 8), t0 = hits[k] + 0.18 + (i % 8) * 0.045, f = ramp(t0, t0 + 0.2, t); c.visible = f > 0; c.position.set(1.32 + (i % 2 ? 0.0 : 0) + jit[i][0], 0.682 + i * 0.0365 + (1 - ease.out2(f)) * 0.75, 0.05 + jit[i][1]); c.rotation.x = (1 - f) * 2.5; });
    const a = ease.inOutSine(ramp(TL.sale - 0.3, TL.end, t)), sk = hits.reduce((x, h) => x + 0.012 * dampedCos(t - h, 9, 9) * (t >= h ? 1 : 0), 0);
    camera.position.set(lerp(-1.7, 1.5, a), lerp(0.95, 1.4, a) + sk, lerp(4.6, 4.1, a)); L.set(lerp(0.15, 0.42, a), lerp(0.98, 0.92, a) + sk, 0); camera.lookAt(L);
    return { vignette: 0.32, vignetteColor: 0x2a1606 };
  } };
}

const A = buildWait(), B = buildScale(), IR = 0.36, draw = (w) => renderer.render(w.scene, w.camera);
window.sceneDuration = TL.end;
window.renderAt = (tIn) => {
  const t = clamp(tIn, 0, TL.end); let ov;
  if (t < TL.sale - IR) { ov = A.update(t); draw(A); }
  else if (t < TL.sale) { const k = ramp(TL.sale - IR, TL.sale, t), c = [0.62, 0.45]; ov = A.update(t); B.update(t); post.renderToTarget(B.scene, B.camera); draw(A); post.iris({ center: c, radius: post.coverRadius(c) * ease.in2(k) + 0.02 * k, ringColor: 0xffd27a, ringWidth: 0.018, ringAmount: 1 }); }
  else { ov = B.update(t); draw(B); }
  post.overlay(ov); return true;
};
window.ready = true;
