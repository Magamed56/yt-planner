// Схема главы «Потерялся?»: сколько чемоданов теряется на самом деле.
//   A  0 → four      тысяча пассажиров (ровно 40×25), пятеро подсвечены
//   B  four → field  четверо ждут: к троим чемодан прилетает позже (парашют), четвёртый остался без
//   C  field → end   пять тысяч пассажиров (ровно 100×50), подсвечен один
// Числа в кадр не рисуем — их кладёт монтаж. Времена — timeline.json.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Post } from 'kit/post.js';
import { clamp, lerp, ramp, smooth, ease, hash, hop, mulberry32, wobble, TAU } from 'kit/util.js';
import { makeSuitcase } from '/shared/props.js';
import { gradientTexture, glowTexture } from '/shared/textures.js';

const LOOK = {
  calm: [0x4f86c6, 0x5f9ad2, 0x4677b4, 0x6aa9c9, 0x5a7fc0], skin: 0xf2c6a0,
  bad: 0xff6a4d, ok: 0x49d68a, floor: 0x0b1b33, ring: 0x66e0ff,
};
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
const glowTex = glowTexture();

function sky(scene) {
  const m = new THREE.Mesh(new THREE.SphereGeometry(190, 24, 16), new THREE.MeshBasicMaterial({
    map: gradientTexture([[0, '#123a63'], [0.48, '#0a1d38'], [1, '#050d1b']]), side: THREE.BackSide, depthWrite: false, toneMapped: false }));
  scene.add(m);
}
function lights(scene, k = 1) {
  scene.environment = env; scene.environmentIntensity = 0.35 * k;
  scene.add(new THREE.HemisphereLight(0xbfe0ff, 0x10203a, 0.9 * k));
  const key = new THREE.DirectionalLight(0xfff1dc, 2.1 * k); key.position.set(-8, 16, 10); scene.add(key); scene.add(key.target);
  return key;
}
const bodyProfile = [[0, 0], [0.2, 0], [0.25, 0.05], [0.25, 0.28], [0.2, 0.52], [0.1, 0.64], [0, 0.66]].map(([x, y]) => new THREE.Vector2(x, y));
const geo = (n) => ({ body: new THREE.LatheGeometry(bodyProfile, n), head: new THREE.SphereGeometry(0.19, n, Math.max(5, Math.round(n * 0.7))).translate(0, 0.83, 0), bag: new THREE.BoxGeometry(0.15, 0.34, 0.24).translate(0.36, 0.2, 0),
  hair: new THREE.SphereGeometry(0.205, n, Math.max(4, Math.round(n * 0.5)), 0, TAU, 0, Math.PI * 0.52).rotateX(-0.42).translate(0, 0.845, 0) });
const eyesGeo = mergeGeometries([-0.066, 0.066].map((x) => new THREE.SphereGeometry(0.025, 8, 6).translate(x, 0.85, 0.176)));
const HAIR = [0x2a211d, 0x4a3022, 0x7a4a24, 0xb9853f, 0x1d1d24, 0x8f8f95, 0xa8482a];

// ---------------------------------------------------------------- A + C: поле пассажиров
function buildField() {
  const scene = new THREE.Scene(); sky(scene); lights(scene);
  const camera = new THREE.PerspectiveCamera(38, W / H, 0.1, 400);
  const floor = new THREE.Mesh(new THREE.CircleGeometry(150, 64).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: LOOK.floor, roughness: 0.85 }));
  floor.position.y = -0.002; scene.add(floor);
  const NX = 100, NZ = 50, cx0 = 30, cz0 = 12, inner = [], outer = [];
  const at = (i, j) => [(i - 49.5) * 1.0, (j - 24) * 1.0];
  for (let j = 0; j < NZ; j++) for (let i = 0; i < NX; i++) (i >= cx0 && i < cx0 + 40 && j >= cz0 && j < cz0 + 25 ? inner : outer).push([i, j]);
  if (inner.length !== 1000 || outer.length !== 4000) throw new Error(`людей ${inner.length}+${outer.length}`);
  const five = [[36, 20], [43, 31], [50, 23], [57, 29], [63, 18]];      // 5 из 1000; третий — «насовсем»
  const isFive = ([i, j]) => five.some(([a, b]) => a === i && b === j);
  const uni = { uT: { value: 0 }, uGrow: { value: 0 } };
  const crowd = (cells, n, grow) => {
    const g = geo(n), rng = mulberry32(5), m4 = new THREE.Matrix4(), col = new THREE.Color(), list = [];
    for (const [key, base] of [['body', null], ['head', LOOK.skin], ['hair', null], ['bag', null], ...(grow ? [] : [['eyes', 0x1b1f2a]])]) {
      const mat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.55 });
      mat.onBeforeCompile = (sh) => {
        sh.uniforms.uT = uni.uT; sh.uniforms.uGrow = uni.uGrow;
        sh.vertexShader = 'uniform float uT, uGrow;\n' + sh.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
          { vec3 ip = instanceMatrix[3].xyz; float ph = fract(sin(dot(ip.xz, vec2(12.9898, 78.233))) * 43758.5453);
            ${key === 'bag' ? '' : 'transformed.x += sin(uT * (1.6 + ph) + ph * 40.0) * 0.045 * transformed.y; transformed.y *= 1.0 + 0.03 * sin(uT * 3.1 + ph * 31.0);'}
            ${grow ? 'float r = length(ip.xz * vec2(0.6, 1.0)) / 34.0; float s = smoothstep(r, r + 0.18, uGrow * 1.25); transformed *= s;' : ''} }`);
      };
      mat.customProgramCacheKey = () => `crowd-${key}-${grow}`;
      const im = new THREE.InstancedMesh(key === 'eyes' ? eyesGeo : g[key], mat, cells.length); im.frustumCulled = false;
      const r2 = mulberry32({ bag: 9, hair: 21 }[key] ?? 5), pal = { bag: [0x2f7f8a, 0x35508f, 0x6f4a8e, 0x8a8f99, 0x3c8f6e, 0x7d5a44], hair: HAIR }[key] ?? LOOK.calm;
      cells.forEach(([i, j], k) => {
        const [x, z] = at(i, j), h = hash(i * 131 + j * 977), s = 0.92 + 0.2 * h;
        m4.makeRotationY((hash(i * 7 + j * 13) - 0.5) * 1.1).scale(new THREE.Vector3(s, s, s)).setPosition(x + (h - 0.5) * 0.16, 0, z + (hash(i + j * 57) - 0.5) * 0.16);
        im.setMatrixAt(k, m4);
        col.set(base ?? r2.pick(pal)); im.setColorAt(k, col);
      });
      scene.add(im); list.push(mat);
    }
    return list;
  };
  const matsIn = crowd(inner.filter((c) => !isFive(c)), 18, false), matsOut = crowd(outer, 7, true);
  const marked = five.map(([i, j], k) => {
    const g = geo(20), [x, z] = at(i, j), p = new THREE.Group(); p.position.set(x, 0, z);
    const mb = new THREE.MeshStandardMaterial({ color: LOOK.calm[k], roughness: 0.5, emissive: LOOK.bad, emissiveIntensity: 0 });
    const mh = new THREE.MeshStandardMaterial({ color: LOOK.skin, roughness: 0.55, emissive: LOOK.bad, emissiveIntensity: 0 });
    p.add(new THREE.Mesh(g.body, mb), new THREE.Mesh(g.head, mh), new THREE.Mesh(g.hair, new THREE.MeshStandardMaterial({ color: HAIR[k], roughness: 0.7 })), new THREE.Mesh(eyesGeo, new THREE.MeshStandardMaterial({ color: 0x1b1f2a, roughness: 0.3 })));
    const bag = new THREE.Mesh(g.bag, new THREE.MeshStandardMaterial({ color: 0x8a8f99, roughness: 0.5, transparent: true })); p.add(bag);
    const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.75, 9, 24, 1, true).translate(0, 4.5, 0), new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { c: { value: new THREE.Color(LOOK.bad) }, a: { value: 0 } },
      vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'uniform vec3 c; uniform float a; varying vec2 vUv; void main(){ gl_FragColor = vec4(c, a * pow(1.0 - vUv.y, 1.6)); }' }));
    const spot = new THREE.Mesh(new THREE.PlaneGeometry(6, 6).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: glowTex, color: LOOK.bad, transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending }));
    spot.position.y = 0.01; p.add(beam, spot); scene.add(p);
    return { p, mb, mh, bag, beam, spot, base: new THREE.Color(LOOK.calm[k]), k };
  });
  const bad = new THREE.Color(LOOK.bad), L = new THREE.Vector3();
  const lost = marked[2];
  return {
    scene, camera,
    lostUV() { const v = lost.p.position.clone().setY(0.6).project(camera); return [v.x / 2 + 0.5, v.y / 2 + 0.5]; },
    update(t) {
      uni.uT.value = t;
      const late = t >= (TL.four + TL.field) / 2;
      uni.uGrow.value = late ? ramp(TL.grow, TL.grow + 1.7, t) : 0;
      const dimA = smooth(TL.five - 0.1, TL.five + 0.6, t), dimC = smooth(TL.one - 0.2, TL.one + 0.5, t), dim = late ? 0.72 - 0.26 * dimC : 1 - 0.5 * dimA;
      for (const m of [...matsIn, ...matsOut]) m.color.setScalar(dim);
      for (const o of marked) {
        const on = late ? (o === lost ? 0.35 + 0.65 * smooth(TL.one - 0.1, TL.one + 0.35, t) : 0) : smooth(TL.five + o.k * 0.16, TL.five + o.k * 0.16 + 0.3, t);
        const pulse = 0.85 + 0.15 * Math.sin(t * 5 + o.k);
        o.mb.color.copy(o.base).lerp(bad, on).multiplyScalar(on > 0 ? 1 : dim); o.mh.color.set(LOOK.skin).multiplyScalar(on > 0 ? 1 : dim);
        o.mb.emissiveIntensity = 0.55 * on * pulse; o.mh.emissiveIntensity = 0.12 * on;
        o.beam.material.uniforms.a.value = 0.5 * on * pulse; o.spot.material.opacity = 0.55 * on * pulse;
        o.bag.material.opacity = 1 - on; o.bag.visible = on < 0.99;
        const t0 = late ? TL.one : TL.five + o.k * 0.16;
        o.p.position.y = 0.55 * hop(t - t0, 0.42); o.p.rotation.y = on * 0.5 * Math.sin(t * 2.3 + o.k);
        const big = late ? 1 + 1.5 * ease.outBack(ramp(TL.one - 0.1, TL.one + 0.5, t)) * (o === lost ? 1 : 0) : 1 + 0.35 * on; o.p.scale.setScalar(big);
      }
      if (!late) {
        // камера: между людьми на уровне голов → вверх, пока в кадр не войдёт вся тысяча
        const a = ease.inOutSine(ramp(TL.up, TL.full, t)), s = t * 0.9, d = smooth(TL.five, TL.four, t);
        camera.position.set(lerp(-3.5 + s * 0.6, lerp(2.5, -2.5, ramp(TL.full, TL.four, t)), a), lerp(1.35, 23 - 2.5 * d, a), lerp(13.5 - s, 31 - 4 * d, a));
        L.set(lerp(0.5 + s * 0.3, 0, a), lerp(0.85, -2.6, a), lerp(2, 1.2, a)); camera.fov = lerp(46, 38, a);
      } else {
        const a = ease.inOutSine(ramp(TL.field, TL.grow + 1.9, t)), d = ramp(TL.grow + 1.9, TL.end, t), z = smooth(TL.one, TL.end, t);
        const lp = lost.p.position;
        camera.position.set(lerp(lp.x + 1.2, lerp(-7, 4, d), a), lerp(4.5, 50 - 9 * z, a), lerp(lp.z + 9, 66 - 13 * z, a));
        L.set(lerp(lp.x, lp.x * 0.3 * z, a), lerp(0.6, -4, a), lerp(lp.z, 3, a)); camera.fov = 38;
      }
      camera.lookAt(L); camera.updateProjectionMatrix();
      return { vignette: 0.4 };
    },
  };
}

// ---------------------------------------------------------------- B: трое дождались
function buildFour() {
  const scene = new THREE.Scene(); sky(scene); const key = lights(scene, 1.05);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.radius = 5; key.shadow.bias = -0.0006;
  Object.assign(key.shadow.camera, { left: -7, right: 7, top: 7, bottom: -4, near: 1, far: 45 });
  const camera = new THREE.PerspectiveCamera(32, W / H, 0.1, 400);
  const floor = new THREE.Mesh(new THREE.CircleGeometry(60, 64).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x0f2442, roughness: 0.75 }));
  floor.receiveShadow = true; scene.add(floor);
  const g = geo(40), sh = (m) => { m.castShadow = true; m.receiveShadow = true; return m; };
  const cols = [0x4f86c6, 0x8a6fc4, 0x3fa39a, 0x5f9ad2], bags = [0x3c8f6e, 0x9c3f63, 0x35508f], T = [TL.late1, TL.late2, TL.late3, 1e9];
  const P = cols.map((c, k) => {
    const o = new THREE.Group(); o.position.set((k - 1.5) * 2.15, 0, 0); scene.add(o);
    const who = new THREE.Group(); who.scale.setScalar(1.55); who.position.x = -0.42; o.add(who);
    who.add(sh(new THREE.Mesh(g.body, new THREE.MeshStandardMaterial({ color: c, roughness: 0.5 }))));
    const head = new THREE.Group(); head.position.y = 0.83; who.add(head);
    head.add(sh(new THREE.Mesh(new THREE.SphereGeometry(0.19, 32, 24), new THREE.MeshStandardMaterial({ color: LOOK.skin, roughness: 0.55 }))));
    const eyeM = new THREE.MeshStandardMaterial({ color: 0x1b1f2a, roughness: 0.25 }), eyes = [];
    for (const x of [-0.066, 0.066]) { const e = new THREE.Mesh(new THREE.SphereGeometry(0.024, 14, 10), eyeM); e.position.set(x, 0.02, 0.174); head.add(e); eyes.push(e); }
    // причёски разные; рот — дуга, которая из грустной становится улыбкой
    const hm = new THREE.MeshStandardMaterial({ color: [0x3a2620, 0xa8482a, 0x1d1d24, 0xb9853f][k], roughness: 0.75 });
    const cap = (r, th, x = 0, y = 0, z = 0) => { const c = sh(new THREE.Mesh(new THREE.SphereGeometry(r, 28, 16, 0, TAU, 0, Math.PI * th), hm)); c.rotation.x = -0.5; c.position.set(x, y + 0.012, z - 0.006); head.add(c); return c; };
    cap(0.207, 0.52);
    if (k === 1) for (const x of [-1, 1]) { const b = sh(new THREE.Mesh(new THREE.SphereGeometry(0.085, 18, 14), hm)); b.position.set(x * 0.19, 0.1, -0.06); head.add(b); }
    if (k === 2) { const b = sh(new THREE.Mesh(new THREE.SphereGeometry(0.09, 18, 14), hm)); b.position.set(0, 0.24, -0.05); head.add(b); }
    if (k === 0 || k === 3) for (const [x, y, z, q2] of [[-0.09, 0.19, 0.05, 0.07], [0.02, 0.215, 0.06, 0.08], [0.11, 0.18, 0.04, 0.065]]) { const b = sh(new THREE.Mesh(new THREE.SphereGeometry(q2, 14, 10), hm)); b.position.set(x, y, z); head.add(b); }
    const mouth = new THREE.Mesh(new THREE.TorusGeometry(0.042, 0.0085, 8, 18, Math.PI), eyeM); mouth.position.set(0, -0.062, 0.176); head.add(mouth);
    const bag0 = sh(new THREE.Mesh(new THREE.SphereGeometry(0.11, 18, 14).scale(1, 1.25, 0.7), new THREE.MeshStandardMaterial({ color: [0xe2a33a, 0x3fa39a, 0xc95f4a, 0x6f4a8e][k], roughness: 0.6 }))); bag0.position.set(0, 0.42, -0.25); who.add(bag0);   // рюкзак
    const ringM = new THREE.MeshBasicMaterial({ color: LOOK.bad, transparent: true, toneMapped: false });
    const ring = new THREE.Group(); ring.position.set(0.5, 0.012, 0.15); o.add(ring);                 // пустое место под чемодан — пунктир
    for (let i = 0; i < 12; i++) { const a = new THREE.Mesh(new THREE.RingGeometry(0.44, 0.5, 8, 1, i / 12 * TAU, TAU / 12 * 0.6).rotateX(-Math.PI / 2), ringM); ring.add(a); }
    const glow = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 2.6).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: glowTex, color: LOOK.bad, transparent: true, opacity: 0.35, depthWrite: false, blending: THREE.AdditiveBlending })); glow.position.set(0.5, 0.006, 0.15); o.add(glow);
    let fly = null, chute = null;
    if (k < 3) {
      fly = new THREE.Group(); o.add(fly);
      const s = makeSuitcase({ color: bags[k] }); s.scale.setScalar(1.35); s.rotation.z = Math.PI / 2; s.position.set(0.19, 0.55, 0);
      const turn = new THREE.Group(); turn.rotation.y = -Math.PI / 2 + 0.35; turn.add(s); s.position.set(0.19, 0.56, 0); fly.add(turn);
      chute = new THREE.Group(); chute.position.y = 2.35; fly.add(chute);
      const cap = sh(new THREE.Mesh(new THREE.SphereGeometry(0.72, 32, 12, 0, TAU, 0, Math.PI * 0.42), new THREE.MeshStandardMaterial({ color: 0xf4efe4, roughness: 0.7, side: THREE.DoubleSide }))); cap.position.y = -0.2; chute.add(cap);
      const lineM = new THREE.LineBasicMaterial({ color: 0xcfd8e6, transparent: true, opacity: 0.8 });
      for (let i = 0; i < 6; i++) { const a = i / 6 * TAU, pts = [new THREE.Vector3(Math.cos(a) * 0.69, -0.03, Math.sin(a) * 0.69), new THREE.Vector3(0, -1.2, 0)]; chute.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), lineM)); }
    }
    return { o, who, head, eyes, mouth, ring, ringM, glow, fly, chute, t: T[k], k };
  });
  const bad = new THREE.Color(LOOK.bad), ok = new THREE.Color(LOOK.ok), L = new THREE.Vector3();
  return {
    scene, camera,
    update(t) {
      for (const p of P) {
        const land = ramp(p.t - 1.25, p.t, t), done = smooth(p.t - 0.05, p.t + 0.2, t), sad = p.k === 3;
        if (p.fly) {
          const y = 7.5 * (1 - ease.out2(land)), sway = (1 - land) * Math.sin(t * 3 + p.k * 2) * 0.16;
          p.fly.visible = land > 0; p.fly.position.set(0.5 + sway, y, 0.15); p.fly.rotation.z = sway * 0.9;
          const off = ease.in2(ramp(p.t, p.t + 0.55, t)); p.chute.visible = off < 1; p.chute.position.set(off * 0.15, 2.35 - off * 2.0, -off * 1.9); p.chute.scale.set(1 + off * 0.25, Math.max(0.03, 1 - off), 1 + off * 0.25);
          p.fly.scale.y = 1 - 0.07 * hop(t - p.t, 0.22);
        }
        p.ringM.color.copy(bad).lerp(ok, done); p.glow.material.color.copy(p.ringM.color);
        p.ring.rotation.y = t * 0.5; p.ring.scale.setScalar(1 + 0.25 * hop(t - p.t, 0.35)); p.glow.material.opacity = 0.3 + 0.12 * Math.sin(t * 4 + p.k) + 0.35 * hop(t - p.t, 0.6);
        // радость: два прыжка; до этого смотрят вверх, четвёртый крутит головой
        p.who.position.y = 0.42 * hop(t - p.t - 0.12, 0.42) + 0.26 * hop(t - p.t - 0.58, 0.36);
        p.who.rotation.z = 0.05 * wobble(t * 1.3, p.k) + (sad ? 0.09 * smooth(TL.stay - 0.5, TL.stay, t) : 0);
        const look = (1 - done) * (sad ? 1 - 0.0 * t : 1), up = sad ? lerp(0.55, -0.35, smooth(TL.stay - 0.4, TL.stay + 0.1, t)) : lerp(0.5, 0.05, done);
        p.head.rotation.set(-up * 0.7, (sad ? Math.sin(t * 2.1) * 0.5 : 0.35 * look) + 0.1 * wobble(t, p.k + 9), 0);
        const mood = lerp(0.55, -1, done); p.mouth.scale.y = Math.abs(mood) < 0.12 ? 0.12 : mood; p.mouth.position.y = -0.062 - 0.02 * mood;
        const blink = 1 - 0.92 * hop(((t + p.k * 0.77) % 2.6) - 2.3, 0.16); for (const e of p.eyes) e.scale.y = blink;
      }
      const a = ease.inOutSine(ramp(TL.four, TL.stay, t)), b = ease.inOutSine(ramp(TL.stay - 0.6, TL.field, t));
      camera.position.set(lerp(lerp(-1.9, 0.7, a), 3.0, b), lerp(1.95, 1.5, b), lerp(lerp(9.6, 9.0, a), 5.6, b));
      L.set(lerp(0.05, 3.1, b), lerp(0.98, 0.72, b), 0); camera.lookAt(L);
      return { vignette: 0.42 };
    },
  };
}

const F = buildField(), B = buildFour(), IR = 0.34;
const draw = (w) => renderer.render(w.scene, w.camera);
window.sceneDuration = TL.end;
window.renderAt = (tIn) => {
  const t = clamp(tIn, 0, TL.end); let ov;
  const mix = (base, over, c, k) => { ov = base.update(t); over.update(t); post.renderToTarget(over.scene, over.camera); draw(base); post.iris({ center: c, radius: post.coverRadius(c) * ease.in2(k) + 0.02 * k, ringColor: LOOK.ring, ringWidth: 0.018, ringAmount: 1 }); };
  if (t < TL.four - IR) { ov = F.update(t); draw(F); }
  else if (t < TL.four) { F.update(t); mix(F, B, F.lostUV(), ramp(TL.four - IR, TL.four, t)); }
  else if (t < TL.field - IR) { ov = B.update(t); draw(B); }
  else if (t < TL.field) mix(B, F, [0.5, 0.52], ramp(TL.field - IR, TL.field, t));
  else { ov = F.update(t); draw(F); }
  post.overlay(ov);
  return true;
};
window.ready = true;
