// Реквизит: главный жёлтый чемодан с биркой, чужие сумки, резиновые шторки, свечения.
// Система координат лежащего багажа: +X — вперёд (к ручке), +Y — вверх, +Z — вправо; начало — центр дна.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mulberry32, clamp } from 'kit/util.js';
import * as TX from './textures.js';

export const COLORS = {
  hero: 0xffc20e,          // жёлтый чемодан — самый яркий объект кадра
  charcoal: 0x2b2e36,
  steel: 0xa9b4c2,
  steelDark: 0x56606e,
  rubber: 0x1c1e23,
  // приглушённые цвета чужих сумок (ни одного жёлтого/оранжевого)
  bags: [0x2f7f8a, 0xb5483f, 0x35508f, 0x6f4a8e, 0x5d7a3a, 0x8a8f99, 0x9c3f63, 0x3c8f6e, 0x4a4f5e, 0x7d5a44],
};

export function roundedRectShape(w, h, r) {
  const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.absarc(x + w - r, y + r, r, -Math.PI / 2, 0, false);
  s.lineTo(x + w, y + h - r); s.absarc(x + w - r, y + h - r, r, 0, Math.PI / 2, false);
  s.lineTo(x + r, y + h); s.absarc(x + r, y + h - r, r, Math.PI / 2, Math.PI, false);
  s.lineTo(x, y + r); s.absarc(x + r, y + r, r, Math.PI, Math.PI * 1.5, false);
  return s;
}

export const shadowed = (m, cast = true, receive = true) => { m.castShadow = cast; m.receiveShadow = receive; return m; };
export const std = (color, roughness = 0.5, metalness = 0, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness, metalness, ...extra });

/**
 * Насыщенный материал: общий тонмаппинг на ярком свету уводит жёлтый в персиковый, поэтому здесь яркость сжимается
 * без потери оттенка, а сам оттенок подтянут к «родному» (lock 0..1 — насколько).
 */
export function vivid(material, lock = 0.6, gain = 0.72) {
  const c = material.color, m = Math.max(c.r, c.g, c.b), g = (x) => (x / m).toFixed(5);
  material.onBeforeCompile = (sh) => {
    sh.fragmentShader = sh.fragmentShader.replace('#include <tonemapping_fragment>', `
      #ifdef TONE_MAPPING
      {
        vec3 vc = gl_FragColor.rgb * toneMappingExposure * ${gain.toFixed(3)};
        float vp = max(max(vc.r, vc.g), max(vc.b, 1e-4));
        float vq = vp < 0.55 ? vp : 0.55 + 0.42 * (1.0 - exp(-(vp - 0.55) / 0.42));
        gl_FragColor.rgb = mix(vc / vp, vec3(${g(c.r)}, ${g(c.g)}, ${g(c.b)}), ${lock.toFixed(3)}) * vq;
      }
      #endif`);
  };
  material.customProgramCacheKey = () => `vivid-${c.getHexString()}-${lock}-${gain}`;
  return material;
}

let _shared = null;
/** Общие текстуры и материалы (создаются один раз). */
export function shared() {
  if (_shared) return _shared;
  const tex = {
    belt: TX.beltTexture(), hazard: TX.hazardTexture(), tag: TX.tagTexture(), glow: TX.glowTexture(), rubber: TX.rubberTexture(),
  };
  const mat = {
    charcoal: std(COLORS.charcoal, 0.55),
    rubber: std(COLORS.rubber, 0.7),
    steel: std(COLORS.steel, 0.32, 0.85),
    steelDark: std(COLORS.steelDark, 0.45, 0.7),
    chrome: std(0xdfe6ee, 0.18, 1.0),
    white: std(0xf1f3f6, 0.45),
  };
  _shared = { tex, mat };
  return _shared;
}

// =====================================================================================
//  БИРКА — бумажная петля на ручке с болтающимся «хвостом»
// =====================================================================================
export function makeTag() {
  const { tex } = shared();
  const N = 7, LEN = 0.24, W = 0.054, seg = LEN / N, R0 = 0.022;
  const group = new THREE.Group();
  const paper = new THREE.MeshStandardMaterial({ color: 0xffffff, map: tex.tag, roughness: 0.8, side: THREE.DoubleSide, emissive: 0xffffff, emissiveMap: tex.tag, emissiveIntensity: 0.12 });
  const loop = shadowed(new THREE.Mesh(new THREE.TorusGeometry(R0, 0.004, 6, 18), new THREE.MeshStandardMaterial({ color: 0xfbfaf5, roughness: 0.8 })));
  loop.scale.z = 6.5;
  group.add(loop);

  const pos = new Float32Array((N + 1) * 2 * 3), uv = new Float32Array((N + 1) * 2 * 2), idx = [];
  for (let k = 0; k <= N; k++) {
    uv.set([k / N, 0, k / N, 1], k * 4);
    if (k < N) { const a = k * 2; idx.push(a, a + 1, a + 3, a, a + 3, a + 2); }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  geo.setIndex(idx);
  const tail = shadowed(new THREE.Mesh(geo, paper));
  tail.frustumCulled = false;
  group.add(tail);

  /**
   * alpha — направление хвоста в плоскости X–Y: 0 — висит вниз, 90° — вперёд, 180° — вверх, 270° — лежит назад на крышке.
   * curl — дополнительный изгиб к кончику; flutter — амплитуда трепета; phase — его фаза.
   * minY(x) — «пол» для хвоста в локальных координатах бирки (не даёт провалиться в корпус).
   */
  group.userData.pose = ({ alpha = 0, curl = 0, flutter = 0, phase = 0, twist = 0, minY = null }) => {
    let x = Math.sin(alpha) * R0, y = -Math.cos(alpha) * R0;
    for (let k = 0; k <= N; k++) {
      const f = k / N;
      if (minY) y = Math.max(y, minY(x));
      const tw = twist * f + flutter * 0.6 * f * Math.sin(phase * 1.3 - k * 0.7);
      const dz = (W / 2) * Math.cos(tw), dy = (W / 2) * Math.sin(tw);
      pos.set([x, y - dy, -dz, x, y + dy, dz], k * 6);
      const a = alpha + curl * f + flutter * Math.pow(f, 1.1) * Math.sin(phase - k * 0.95);
      x += Math.sin(a) * seg; y -= Math.cos(a) * seg;
    }
    geo.attributes.position.needsUpdate = true;
    geo.computeVertexNormals();
  };
  group.userData.pose({});
  group.userData.paper = paper;
  return group;
}

// =====================================================================================
//  ЧЕМОДАН (жёсткий, с рёбрами). hero: true — наш жёлтый герой с наклейками и биркой.
// =====================================================================================
const HERO_STICKERS = [[0.125, 0.045, 0.052, 0xf26b5c], [0.0, 0.08, 0.052, 0x3fbfb8]];   // [x, z, радиус, цвет]
export function makeSuitcase({ color = COLORS.hero, L = 0.70, W = 0.46, T = 0.28, hero = false, handleOut = hero ? 0.075 : 0.02, glow = hero ? 0.16 : 0 } = {}) {
  const { tex, mat } = shared();
  const g = new THREE.Group();
  const R = Math.min(0.075, T * 0.27);
  const shell = std(color, hero ? 0.36 : 0.42, 0, glow ? { emissive: color, emissiveIntensity: glow } : {});
  if (hero) vivid(shell);
  const body = shadowed(new THREE.Mesh(new RoundedBoxGeometry(L, T, W, 6, R), shell));
  body.position.y = T / 2;
  g.add(body);

  // рёбра жёсткости поперёк крышек (у стоящего чемодана — горизонтальные)
  // широкие плоские выступы с узкими канавками; лежат только на плоской части крышки и не торчат за скругление
  const ribN = 7, ribStep = (L - 2 * R - 0.068) / (ribN - 1), ribW = ribStep * 0.72 - 0.012;
  const ribGeo = new THREE.ExtrudeGeometry(roundedRectShape(ribW, W - 2 * R + 0.012, ribW * 0.42), { depth: 0.005, bevelEnabled: true, bevelThickness: 0.005, bevelSize: 0.006, bevelSegments: 3, curveSegments: 6 }).rotateX(-Math.PI / 2);
  for (const y of [T - 0.003, 0.003]) for (let i = 0; i < ribN; i++) {
    const rib = shadowed(new THREE.Mesh(ribGeo, shell));
    rib.position.set((i - (ribN - 1) / 2) * ribStep, y, 0); if (y < 0.1) rib.rotation.x = Math.PI;
    g.add(rib);
  }
  if (hero) {                                                            // затенённые канавки между рёбрами
    const groove = vivid(std(0xdb9404, 0.6), 0.6);
    for (let i = 0; i < ribN - 1; i++) {
      const gr = new THREE.Mesh(new THREE.PlaneGeometry(ribStep - ribW - 0.008, W - 2 * R - 0.005), groove); gr.rotation.x = -Math.PI / 2; gr.receiveShadow = true;
      gr.position.set((i - (ribN - 2) / 2) * ribStep, T + 0.0008, 0); g.add(gr); g.userData.grooves = (g.userData.grooves ?? []).concat(gr);
    }
  }
  // тёмный пояс-молния по периметру
  const band = shadowed(new THREE.Mesh(new THREE.ExtrudeGeometry(roundedRectShape(L + 0.007, W + 0.007, R + 0.0035), { depth: 0.018, bevelEnabled: false, curveSegments: 8 }), mat.charcoal));
  band.rotation.x = -Math.PI / 2; band.position.y = T / 2 - 0.009;
  g.add(band);

  // колёса на заднем торце
  const wheelGeo = new THREE.CylinderGeometry(0.031, 0.031, 0.018, 18).rotateX(Math.PI / 2);
  const hubGeo = new THREE.CylinderGeometry(0.013, 0.013, 0.02, 12).rotateX(Math.PI / 2);
  const houseGeo = new RoundedBoxGeometry(0.055, 0.06, 0.066, 2, 0.014);
  const wheels = [];
  for (const y of [0.058, T - 0.058]) for (const z of [-(W / 2 - 0.062), W / 2 - 0.062]) {
    const house = shadowed(new THREE.Mesh(houseGeo, mat.charcoal)); house.position.set(-L / 2 - 0.004, y, z); g.add(house);
    for (const dz of [-0.013, 0.013]) {
      const wh = new THREE.Group();
      wh.add(shadowed(new THREE.Mesh(wheelGeo, mat.rubber)));
      wh.add(new THREE.Mesh(hubGeo, mat.steel));
      const dot = new THREE.Mesh(new THREE.BoxGeometry(0.006, 0.02, 0.021), mat.charcoal); dot.position.x = 0.012; wh.add(dot);   // метка, чтобы было видно вращение
      wh.position.set(-L / 2 - 0.043, y, z + dz);
      g.add(wh); wheels.push(wh);
    }
  }
  // боковая ручка
  const sideH = shadowed(new THREE.Mesh(new THREE.TorusGeometry(0.055, 0.0095, 8, 20, Math.PI), mat.charcoal));
  sideH.rotation.x = -Math.PI / 2; sideH.scale.y = 0.55; sideH.position.set(0, T / 2 + 0.03, -W / 2 + 0.004);
  g.add(sideH);

  // выдвижная ручка: канал на крышке, две трубки, рукоять
  const hy = T - 0.03, hz = 0.085;
  if (!hero) {                                                           // у героя лицевая сторона чистая: только рёбра и два стикера
    const channel = shadowed(new THREE.Mesh(new RoundedBoxGeometry(L * 0.55, 0.012, 0.115, 2, 0.005), std(new THREE.Color(color).multiplyScalar(0.72), 0.5)));
    channel.position.set(L * 0.2, T + 0.001, 0); g.add(channel);
  }
  const collar = shadowed(new THREE.Mesh(new RoundedBoxGeometry(0.03, 0.036, 0.24, 2, 0.01), mat.charcoal));
  collar.position.set(L / 2 - 0.012, hy, 0); g.add(collar);
  const tubeLen = handleOut + 0.04;
  const tubeR = hero ? 0.011 : 0.0085;                                   // у героя ручка целиком чёрная
  const tubeGeo = new THREE.CylinderGeometry(tubeR, tubeR, tubeLen, 10).rotateZ(Math.PI / 2);
  for (const z of [-hz, hz]) { const t = shadowed(new THREE.Mesh(tubeGeo, hero ? mat.charcoal : mat.chrome)); t.position.set(L / 2 - 0.02 + tubeLen / 2, hy, z); g.add(t); }
  const grip = shadowed(new THREE.Mesh(new RoundedBoxGeometry(0.034, 0.03, 0.235, 3, 0.013), mat.charcoal));
  grip.position.set(L / 2 + handleOut + 0.012, hy, 0); g.add(grip);
  const btn = new THREE.Mesh(new RoundedBoxGeometry(0.018, 0.008, 0.05, 2, 0.003), mat.steel); btn.position.set(L / 2 + handleOut + 0.012, hy + 0.016, 0); g.add(btn);

  if (hero) {
    // два простых круглых стикера на лицевой стороне: коралловый ближе к ручке, бирюзовый под ним
    for (const [x, z, r, c] of HERO_STICKERS) {
      for (const [rr, cc, dy] of [[r * 1.09, 0xf4f1ea, 0], [r, c, 0.0006]]) {
        const st = new THREE.Mesh(new THREE.CircleGeometry(rr, 48), vivid(new THREE.MeshStandardMaterial({ color: cc, roughness: 0.5, emissive: cc, emissiveIntensity: 0.06 }), 0.75, cc === c ? 0.57 : 0.66));
        st.rotation.x = -Math.PI / 2; st.position.set(x, T + 0.0078 + dy, z); st.receiveShadow = true;
        g.add(st);
      }
    }
    const tag = makeTag();
    tag.position.set(L / 2 + handleOut + 0.012, hy, 0.055);
    g.add(tag);
    g.userData.tag = tag;
    // «пол» для хвоста бирки: трубки ручки, затем крышка с рёбрами
    g.userData.tagFloor = (x) => (x < -handleOut - 0.005 ? 0.03 + 0.012 : x < -0.02 ? 0.014 : -1);
  }
  g.userData.dims = { L, W, T, nose: L / 2 + handleOut + 0.03 };
  g.userData.wheels = wheels;
  g.userData.shell = shell;
  return g;
}

// =====================================================================================
//  ЧУЖИЕ СУМКИ — разные типы и размеры, приглушённые цвета
// =====================================================================================
export function makeBag(kind, { color = 0x35508f, scale = 1 } = {}) {
  const g = new THREE.Group();
  const dark = std(new THREE.Color(color).multiplyScalar(0.55), 0.6);
  let dims;
  if (kind === 'suitcase') {
    const s = makeSuitcase({ color, L: 0.66 * scale, W: 0.44 * scale, T: 0.26 * scale });
    s.userData.kind = kind;
    return s;
  } else if (kind === 'duffel') {
    const r = 0.16 * scale, len = 0.42 * scale;
    const body = shadowed(new THREE.Mesh(new THREE.CapsuleGeometry(r, len, 8, 20).rotateZ(Math.PI / 2), std(color, 0.75)));
    body.scale.y = 0.82; body.position.y = r * 0.82; g.add(body);
    for (const x of [-len / 2, len / 2]) { const b = shadowed(new THREE.Mesh(new THREE.TorusGeometry(r * 0.985, 0.012, 6, 24).rotateY(Math.PI / 2), dark)); b.scale.y = 0.82; b.position.set(x * 0.72, r * 0.82, 0); g.add(b); }
    for (const z of [-0.05, 0.05]) { const h = shadowed(new THREE.Mesh(new THREE.TorusGeometry(0.1 * scale, 0.011, 6, 18, Math.PI), dark)); h.position.set(0, r * 1.58, z * scale); h.rotation.x = z > 0 ? 0.5 : -0.5; h.scale.y = 0.6; g.add(h); }
    dims = { L: len + 2 * r, W: 2 * r, T: 2 * r * 0.82 };
  } else if (kind === 'backpack') {
    const L = 0.5 * scale, W = 0.34 * scale, T = 0.2 * scale;
    const body = shadowed(new THREE.Mesh(new RoundedBoxGeometry(L, T, W, 5, T * 0.42), std(color, 0.8))); body.position.y = T / 2; g.add(body);
    const pocket = shadowed(new THREE.Mesh(new RoundedBoxGeometry(L * 0.5, T * 0.5, W * 0.72, 4, T * 0.2), dark)); pocket.position.set(-L * 0.14, T * 0.86, 0); g.add(pocket);
    const loop = shadowed(new THREE.Mesh(new THREE.TorusGeometry(0.035 * scale, 0.008, 6, 14, Math.PI), dark)); loop.rotation.z = -Math.PI / 2; loop.position.set(L / 2 - 0.01, T / 2, 0); g.add(loop);
    dims = { L, W, T: T * 1.1 };
  } else {                                              // 'box' — коробка, перетянутая лентой
    const L = 0.5 * scale, W = 0.38 * scale, T = 0.3 * scale;
    const body = shadowed(new THREE.Mesh(new RoundedBoxGeometry(L, T, W, 2, 0.012), std(0x8d6b4a, 0.85))); body.position.y = T / 2; g.add(body);
    const tape = new THREE.Mesh(new THREE.BoxGeometry(L + 0.004, T + 0.004, 0.06), std(color, 0.5)); tape.position.y = T / 2; g.add(tape);
    dims = { L, W, T };
  }
  g.userData.dims = { ...dims, nose: dims.L / 2 };
  g.userData.kind = kind;
  return g;
}

/** Случайная чужая сумка (детерминированно от rng). */
export function randomBag(rng, { kinds = ['suitcase', 'suitcase', 'duffel', 'backpack', 'box'] } = {}) {
  return makeBag(rng.pick(kinds), { color: rng.pick(COLORS.bags), scale: rng.range(0.82, 1.12) });
}

// =====================================================================================
//  РЕЗИНОВЫЕ ШТОРКИ — полосы на верхней кромке проёма, гнутся по длине
// =====================================================================================
export function makeFlaps({ width = 1.1, height = 0.8, count = 9, seed = 1 } = {}) {
  const M = 12, rng = mulberry32(seed);
  const group = new THREE.Group();
  const map = shared().tex.rubber;
  const mats = [0xfff8f6, 0xdedad9, 0xefebea].map((c) => vivid(new THREE.MeshStandardMaterial({ color: c, map, roughness: 0.55, side: THREE.DoubleSide }), 0.7, 0.62));   // без синевы в тенях
  const pitch = width / count, strips = [];
  for (let i = 0; i < count; i++) {
    const w = pitch * 1.015, len = height * (0.965 + rng() * 0.025);
    const geo = new THREE.PlaneGeometry(w, len, 1, M);
    const mesh = shadowed(new THREE.Mesh(geo, mats[(i * 2) % 3]));
    mesh.position.set((i % 2) * 0.014, 0, -width / 2 + pitch * (i + 0.5));
    mesh.frustumCulled = false;
    group.add(mesh);
    strips.push({ mesh, geo, w, len, z: mesh.position.z, k: i, freq: 0.9 + rng() * 0.25, damp: 1.0 + rng() * 0.5, phase: rng() * 6.28, side: Math.abs(mesh.position.z) < 0.01 ? (seed % 2 ? 0.5 : -0.5) : Math.sign(mesh.position.z) });
  }
  group.userData.strips = strips;
  /**
   * Задать отклонение каждой полосы: число — угол кончика (рад, плюс — по ходу движения +X), либо { th, whip, twist, fan }:
   * whip — отставание кончика на скорости, twist — скручивание к кончику, fan — увод вбок (м).
   * Полоса гнётся: у подвеса меньше, к концу больше.
   */
  group.userData.setAngles = (fn) => {
    for (const s of strips) {
      const r = fn(s), { th, whip = 0, twist = 0, fan = 0 } = typeof r === 'number' ? { th: r } : r, p = s.geo.attributes.position;
      let x = 0, y = 0, a = 0;
      for (let j = 0; j <= M; j++) {
        const f = j / M, tw = twist * Math.pow(f, 1.4), c = Math.cos(tw) * s.w / 2, n = Math.sin(tw) * s.w / 2, dz = fan * Math.pow(f, 1.5);
        a = th * Math.pow((j + 0.5) / M, 0.75) * 1.12 + whip * Math.pow((j + 0.5) / M, 2);
        for (let e = 0; e < 2; e++) { const k = e ? 1 : -1; p.setXYZ(j * 2 + e, x + k * n * Math.cos(a), y + k * n * Math.sin(a), dz + k * c); }
        if (j < M) { x += Math.sin(a) * (s.len / M); y -= Math.cos(a) * (s.len / M); }
      }
      p.needsUpdate = true;
      s.geo.computeVertexNormals();
    }
  };
  group.userData.setAngles(() => 0);
  return group;
}

/**
 * Просчёт полос как затухающих маятников, связанных с соседями: удар «ящика» подбрасывает их, они падают на крышку,
 * а когда ящик ушёл — захлопываются и раскачиваются. Считается один раз при сборке сцены (детерминированно).
 * contact(strip, t) → угол, меньше которого полосе не даёт отклониться ящик (или −Infinity, если не касается).
 * Возвращает sample(k, t) → { th, om } (угол и угловая скорость).
 */
export function simulateFlaps(strips, contact, { t0, t1, freq = 1.45, damp = 2.6, couple = 30, kick = 1.5, dt = 1 / 480 }) {
  const n = strips.length, N = Math.ceil((t1 - t0) / dt) + 1, th = new Float32Array(n), om = new Float32Array(n), prev = new Float32Array(n).fill(-Infinity), touched = new Array(n).fill(false);
  const TH = strips.map(() => new Float32Array(N)), OM = strips.map(() => new Float32Array(N));
  for (let i = 0; i < N; i++) {
    const t = t0 + i * dt, old = Float32Array.from(th);
    for (let k = 0; k < n; k++) {
      const s = strips[k], w = 2 * Math.PI * freq * (0.8 + 0.4 * (s.freq - 0.9) / 0.25), nb = [old[k - 1], old[k + 1]].filter((v) => v !== undefined);
      const pull = nb.reduce((q, v) => q + v - old[k], 0) * 0.5;
      om[k] += (-w * w * Math.sin(th[k]) - damp * (0.8 + 0.4 * (s.damp - 1)) * om[k] + couple * pull) * dt;
      th[k] += om[k] * dt;
      const lim = contact(s, t);
      if (lim > -Infinity && th[k] <= lim) {
        const rate = prev[k] > -Infinity ? Math.max(0, (lim - prev[k]) / dt) : 0;
        if (!touched[k] && rate > 0) { om[k] = rate * (1 + kick); touched[k] = true; }        // первый удар — полоса взлетает
        else om[k] = Math.max(om[k] < 0 ? -0.3 * om[k] : om[k], rate);                        // потом ложится на крышку с отскоком
        th[k] = lim;
      }
      prev[k] = lim;
      TH[k][i] = th[k]; OM[k][i] = om[k];
    }
  }
  return (k, t) => {
    const u = clamp((t - t0) / dt, 0, N - 1.001), i = Math.floor(u), f = u - i;
    return { th: TH[k][i] * (1 - f) + TH[k][i + 1] * f, om: OM[k][i] * (1 - f) + OM[k][i + 1] * f };
  };
}

/**
 * Угол кончика полосы, которую толкает «ящик» (чемодан/камера), едущий сквозь проём.
 * dxFront / dxRear — на сколько перед/зад ящика ушли за плоскость шторки; h — высота ящика над лентой;
 * H — высота подвеса над лентой; Ls — длина полосы.
 */
export function flapContact(dxFront, dxRear, h, H, Ls) {
  const drop = Math.max(0.02, H - h), top = Math.acos(clamp(drop / Ls, 0, 1));
  const reach = Ls * Math.sin(top);                      // где кончик лежит на крышке
  if (dxFront <= 0) return { theta: 0, contact: false, top, reach };
  if (dxRear > reach) return { theta: 0, contact: false, released: true, top, reach };
  return { theta: Math.min(Math.atan2(dxFront, drop), top), contact: true, top, reach };
}

/** Спрайт-свечение (аддитивное). */
export function makeGlow(color, size, opacity = 1) {
  const { tex } = shared();
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex.glow, color, transparent: true, opacity, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
  s.scale.set(size, size, 1);
  return s;
}
