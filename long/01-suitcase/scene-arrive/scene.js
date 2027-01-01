// «Выдача»: зеркало первой сцены. Вид глазами чемодана — темнота, полоска света, шторки всё ближе, хлоп, светлый зал;
// затем снаружи: жёлтый чемодан выезжает на карусель. Дальше монтаж ставит картинку s03-carousel.png.
//   0 → jerk        чемодан стоит в темноте, свет только в щелях
//   jerk → flaps    лента дёрнулась и поехала; flaps — ручка касается шторок
//   clear           камера прошла сквозь полосы, впереди зал
//   outside         склейка: вид снаружи; out — ручка показалась из шторок
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Post } from 'kit/post.js';
import { frameAt, frameMatrix } from 'kit/sweep.js';
import { clamp, lerp, smooth, ramp, ease, monotone, solve, wobble, dampedCos } from 'kit/util.js';
import { makeSuitcase, makeBag, makeFlaps, simulateFlaps, flapContact, makeGlow } from 'shared/props.js';
import { HALL, buildHall } from './hall.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const q = new URLSearchParams(location.search), W = Number(q.get('w')) || 1920, H = Number(q.get('h')) || 1080;
const canvas = document.getElementById('c'); canvas.width = W; canvas.height = H; canvas.style.width = W + 'px'; canvas.style.height = H + 'px';
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W, H, false); renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1.0;
const TL = window.TL_OVERRIDE ?? await (await fetch('./timeline.json')).json();
const post = new Post(renderer, W, H);

// ------------------------------- параметры -------------------------------
const P = {
  startGap: 1.75,                                       // от ручки до шторок в начале, м
  flapX: -0.05,                                         // плоскость шторок
  pov: { back: 0.38, up: 0.3, pitch: 0.2, ahead: 4.5, fov: 70 },       // как во «взгляде чемодана» первой сцены
  out: { pos: [3.15, 1.36, -1.75], look: [0.3, 0.74, 0.42], pos2: [3.75, 1.26, -1.35], look2: [0.9, 0.72, 0.62], fov: 44 },
  endX: 1.55,                                           // где центр чемодана в последнем кадре
};

const scene = new THREE.Scene();
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture; scene.environmentIntensity = 0.7;
scene.background = new THREE.Color(0xdfe7f0); scene.fog = new THREE.Fog(0xe6e8ec, 18, 70);
const camera = new THREE.PerspectiveCamera(70, W / H, 0.025, 120);
const hemi = new THREE.HemisphereLight(0xffffff, 0xa39c98, 0.95);
const key = new THREE.DirectionalLight(0xffeedd, 2.3); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0004; key.shadow.normalBias = 0.02;
Object.assign(key.shadow.camera, { left: -5.5, right: 5.5, top: 5.5, bottom: -5.5, near: 0.5, far: 24 }); key.target.position.set(1.6, 0.4, 1.2); key.position.set(6.2, 8.5, -4.6);
scene.add(hemi, key, key.target);

const hall = buildHall(); scene.add(hall.group);
const B = HALL.beltY;

// ---------- темнота тоннеля: до шторок общий свет зала не доходит, только то, что светит сквозь щели ----------
const U = { uSlit: { value: 0.3 }, uDark: { value: 0.03 } };
function inTunnel(material, flaps = false) {
  const before = material.onBeforeCompile, own = Object.prototype.hasOwnProperty.call(material, 'customProgramCacheKey') ? material.customProgramCacheKey() : '';
  material.onBeforeCompile = (sh, r) => {
    before?.call(material, sh, r); Object.assign(sh.uniforms, U);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vTP; varying vec3 vTN;').replace('#include <project_vertex>', '#include <project_vertex>\n{ vTP = (modelMatrix * vec4(transformed, 1.0)).xyz; vTN = mat3(modelMatrix) * objectNormal; }');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nuniform float uSlit, uDark; varying vec3 vTP; varying vec3 vTN;').replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
      { vec3 n_ = normalize(vTN) * (gl_FrontFacing ? 1.0 : -1.0);
        float k_ = mix(uDark${flaps ? ' * 3.2' : ''}, 1.0, ${flaps ? 'smoothstep(-0.25, 0.55, n_.x) * smoothstep(-0.5, 0.0, vTP.x)' : 'smoothstep(-0.28, 0.12, vTP.x)'});
        reflectedLight.directDiffuse *= k_; reflectedLight.indirectDiffuse *= k_; reflectedLight.directSpecular *= k_; reflectedLight.indirectSpecular *= k_;
        ${flaps ? '' : `vec3 d_ = vec3(${P.flapX.toFixed(3)}, ${(B + 0.2).toFixed(3)}, clamp(vTP.z, -0.5, 0.5)) - vTP; float r_ = dot(d_, d_);
        if (vTP.x < ${P.flapX.toFixed(3)}) reflectedLight.directDiffuse += diffuseColor.rgb * vec3(1.0, 0.97, 0.92) * uSlit * (max(dot(n_, d_) / sqrt(r_), 0.0) * 0.9 + 0.1) / (0.12 + r_);`}
      }`);
  };
  material.customProgramCacheKey = () => `tunnel-${flaps}-${own}`; return material;
}
const wrapGroup = (g, fl) => { const seen = new Map(); g.traverse((o) => { if (!o.isMesh) return; if (!seen.has(o.material)) { const m = o.material.clone(); m.onBeforeCompile = o.material.onBeforeCompile; if (Object.prototype.hasOwnProperty.call(o.material, 'customProgramCacheKey')) m.customProgramCacheKey = o.material.customProgramCacheKey; seen.set(o.material, inTunnel(m, fl)); } o.material = seen.get(o.material); }); };

const hero = makeSuitcase({ hero: true }); wrapGroup(hero, false); hero.matrixAutoUpdate = false; scene.add(hero);
const D = hero.userData.dims, shellMats = []; hero.traverse((o) => { if (o.isMesh && o.material.emissiveIntensity > 0.1 && o.material.emissive.r > 0.5 && !shellMats.includes(o.material)) shellMats.push(o.material); });
inTunnel(hall.beltMat); inTunnel(hall.tunnelMat);
const flaps = makeFlaps({ width: HALL.openW, height: HALL.openH, count: 9, seed: 3 }); wrapGroup(flaps, true); flaps.position.set(P.flapX, B + HALL.openH, 0); scene.add(flaps);
const flaps2 = makeFlaps({ width: HALL.openW, height: HALL.openH, count: 9, seed: 8 }); flaps2.position.set(HALL.backX + P.flapX, B + HALL.openH, 2 * HALL.R); scene.add(flaps2);

// ---------- кинематика ----------
const S0 = hall.sZero + P.flapX;                                          // путь, на котором стоят шторки
const sRest = S0 - P.startGap - D.nose, sHit = S0 - D.nose, sClear = S0 + P.pov.back + 0.14;
const gapF = TL.flaps - TL.jerk, gapC = TL.clear - TL.flaps, gapO = TL.outside - TL.clear;
const sPov = monotone([0, TL.jerk, TL.jerk + gapF * 0.4, TL.flaps, TL.clear, TL.outside], [sRest, sRest, lerp(sRest, sHit, 0.34), sHit, sClear, sClear + Math.min(1.5, 1.15 * gapO)], { m0: 0 });
const sOut = monotone([TL.outside, TL.out, TL.end], [sHit - Math.min(0.5, 1.0 * (TL.out - TL.outside)), sHit, hall.sZero + P.endX], { extrapolate: true });
const heroS = (t) => (t < TL.outside ? sPov(t) : sOut(t)), heroV = (t) => (t < TL.outside ? sPov.d(t) : sOut.d(t));

// шторки: одна и та же физика, два прогона — «изнутри» (чемодан и за ним камера) и «снаружи»
const boxTouch = (s, st, camToo) => {
  const az = Math.abs(st.z); let lim = -Infinity;
  if (az < D.W / 2 + 0.03) { const c = flapContact(s + (az < 0.135 ? D.nose : D.L / 2 + 0.01) - S0, s - D.L / 2 - 0.05 - S0, D.T + 0.01, HALL.openH, st.len); if (c.contact) lim = c.theta; }
  if (camToo && az < 0.3) { const xc = s - P.pov.back - S0, c = flapContact(xc + 0.16, xc - 0.1, D.T + P.pov.up + 0.07, HALL.openH, st.len); if (c.contact) lim = Math.max(lim, c.theta); }
  return lim;
};
const ST = flaps.userData.strips;
const swingIn = simulateFlaps(ST, (st, t) => boxTouch(sPov(t), st, true), { t0: TL.flaps - 0.2, t1: TL.outside + 0.1, freq: 1.4, damp: 1.5, couple: 9, kick: 1.1 });
const swingOut = simulateFlaps(ST, (st, t) => boxTouch(sOut(t), st, false), { t0: TL.outside, t1: TL.end + 0.1, freq: 1.4, damp: 1.5, couple: 9, kick: 1.6 });
const tOutFree = solve((t) => sOut(t) - D.L / 2 - 0.05 - S0, flapContact(0, 0, D.T + 0.01, HALL.openH, 0.78).reach, TL.out, TL.end + 3);

// ---------- свет в щелях ----------
const lineGlow = makeGlow(0xfff4e2, 1, 0.9); lineGlow.scale.set(2.1, 0.5, 1); lineGlow.position.set(P.flapX - 0.13, B + 0.02, 0); scene.add(lineGlow);
const haze = makeGlow(0xffffff, 2.1, 0); haze.position.set(P.flapX - 0.25, B + 0.42, 0); scene.add(haze);

// ---------- чужие сумки на карусели ----------
const others = [['suitcase', 0x85888e, 1.0, 2.95], ['suitcase', 0x1a2746, 0.95, 4.35], ['duffel', 0x56202c, 1.0, 5.75], ['suitcase', 0x33523b, 0.95, 7.2], ['backpack', 0x1f2f55, 1.05, 8.7], ['suitcase', 0x6b6f77, 1.05, 10.3], ['duffel', 0x25394d, 1.0, 11.9]].map(([kind, color, scale, ds], i) => { const b = makeBag(kind, { color, scale }); b.matrixAutoUpdate = false; scene.add(b); return { b, ds, yaw: [0.12, -0.1, 0.2, -0.16, 0.1, -0.08, 0.15][i] + (i % 2 ? Math.PI : 0) }; });

const f = {}, m4 = new THREE.Matrix4(), look = V(0, 0, 0), up = V(0, 1, 0), L0 = V(...P.out.look), L1 = V(...P.out.look2), C0 = V(...P.out.pos), C1 = V(...P.out.pos2);
window.sceneDuration = TL.end;
window.renderAt = (tIn) => {
  const t = clamp(tIn, 0, TL.end), inside = t < TL.outside, s = heroS(t), v = heroV(t);
  frameAt(hall.frames, s, f);
  const tau = t - TL.jerk, jerk = tau > 0 ? dampedCos(tau, 2.4, 3.2) : 0, hitTau = Math.max(0, t - TL.flaps), vn = clamp(v / 2);
  // чемодан
  frameMatrix(f, hero.matrix);
  const rot = new THREE.Euler(wobble(t * 9, 1) * 0.008 * vn, wobble(t * 3.1, 2) * 0.02 * vn, -0.045 * jerk + (inside ? 0.03 * Math.sin(22 * hitTau) * Math.exp(-5 * hitTau) : 0));
  hero.matrix.multiply(m4.makeRotationFromEuler(rot)); hero.matrixWorldNeedsUpdate = true;
  const flipIn = ease.inOut2(ramp(TL.flaps + 0.02, TL.flaps + 0.36, t)), swingT = tau > 0 ? -0.5 * Math.exp(-1.5 * tau) * Math.sin(7.5 * tau) : 0;
  hero.userData.tag.userData.pose(inside
    ? { alpha: lerp(1.35 + 0.5 * swingT, 4.5 + 0.08 * wobble(t * 5, 7), flipIn), curl: lerp(0.15, 0.32, flipIn), flutter: 0.04 + 0.16 * vn * flipIn, phase: t * 20, minY: hero.userData.tagFloor }
    : { alpha: 4.55 + 0.05 * wobble(t * 4, 7), curl: 0.2, flutter: 0.05, phase: t * 9, minY: hero.userData.tagFloor });
  for (const m of shellMats) m.emissiveIntensity = inside ? lerp(0.05, 0.16, smooth(-0.3, 0.3, f.p.x)) : 0.16;

  // шторки
  const puff = inside ? 0.25 + 0.75 * smooth(TL.jerk, TL.flaps, t) : 0.5;      // сквозняк: чем ближе чемодан, тем заметнее колышутся
  const sw = inside ? swingIn : swingOut;
  flaps.userData.setAngles((st) => {
    const a = sw(st.k, t), idle = puff * (0.03 * Math.sin(t * 2.3 + st.phase) + 0.02 * Math.sin(t * 3.7 + st.phase * 2.1));
    return { th: a.th + idle, whip: clamp(-0.05 * a.om, -0.6, 0.6), twist: 0.2 * Math.sin(st.phase * 3.3 + t * 0.8) * (1 - clamp(a.th)) + 0.12 * a.th + st.side * clamp(0.3 * a.th + 0.05 * a.om, -0.7, 0.7), fan: st.side * 0.16 * clamp(Math.abs(a.th) * 1.1, 0, 1.2) * (0.35 + 1.5 * Math.abs(st.z)) };
  });
  flaps2.userData.setAngles((st) => 0.03 * Math.sin(t * 1.7 + st.phase));
  let open = 0; for (const st of ST) open += clamp(sw(st.k, t).th) / ST.length;

  // карусель
  hall.belt.offset.x = -((s - sRest) / 1.2) % 1;
  for (const o of others) { const so = s + o.ds + (inside ? 0 : 0.35), L = hall.frames[hall.frames.length - 1].s; o.b.visible = so < L - 2.6; frameMatrix(frameAt(hall.frames, so), o.b.matrix); o.b.matrix.multiply(m4.makeRotationY(o.yaw)); o.b.matrixWorldNeedsUpdate = true; }

  // камера
  let fade = 0, flash = 0, vig = 0.28, expo = 1;
  if (inside) {
    const camX = f.p.x - P.pov.back, shake = 0.003 + 0.004 * vn, slap = dampedCos(t - TL.flaps, 6, 7) * (t >= TL.flaps ? 1 : 0), slap2 = t >= TL.clear - 0.12 ? dampedCos(t - TL.clear + 0.12, 6, 7) : 0;
    camera.fov = P.pov.fov - 7 * (1 - smooth(TL.jerk, TL.flaps, t)) * 0.6;
    frameAt(hall.frames, s - P.pov.back, f); camera.position.copy(f.p); camera.position.y += D.T + P.pov.up + wobble(t * 23, 11) * shake * 0.6 + 0.008 * slap; camera.position.addScaledVector(f.r, wobble(t * 17, 12) * shake * 0.5);
    const ahead = frameAt(hall.frames, s + 2.2, {}), frH = frameAt(hall.frames, s, {});
    look.copy(frH.p).addScaledVector(frH.t, P.pov.ahead).lerp(ahead.p, 0.45 * smooth(TL.clear, TL.outside + 0.4, t)); look.y = B + D.T + P.pov.up - P.pov.ahead * P.pov.pitch * lerp(1.15, 0.72, smooth(TL.flaps, TL.clear + 0.5, t)) * (look.distanceTo(camera.position) / 4.9);
    up.set(0.0, 1, 0.012 * slap2); camera.up.copy(up).normalize(); camera.lookAt(look); void camX;
    fade = 0.7 * (1 - smooth(0, 0.2, t)); const tb = TL.clear - 0.2;                                                                     // глаза привыкают к свету
    flash = 0.3 * smooth(tb, TL.clear - 0.09, t) * (1 - smooth(TL.clear - 0.05, TL.clear + Math.min(0.55, gapO * 0.5), t)); expo = 1 + 0.4 * smooth(TL.flaps, TL.flaps + gapC * 0.6, t) * (1 - smooth(TL.clear, TL.clear + Math.min(0.7, gapO * 0.6), t)); vig = lerp(0.4, 0.28, smooth(TL.flaps, TL.clear, t));
  } else {
    const k = ramp(TL.outside, TL.end, t), e = ease.inOutSine(k), slap = t > TL.out ? dampedCos(t - TL.out, 5, 6) : 0;
    camera.fov = P.out.fov - 2 * e; camera.position.lerpVectors(C0, C1, e); camera.position.y += 0.006 * slap; look.lerpVectors(L0, L1, e); camera.up.set(0, 1, 0); camera.lookAt(look);
  }
  camera.updateProjectionMatrix();

  // свет: щели светятся, пока шторки закрыты; открылись — хлынул свет
  U.uSlit.value = inside ? 0.34 - 0.08 * open : 0.04; U.uDark.value = inside ? 0.035 + 0.1 * open : 0.12;
  lineGlow.visible = haze.visible = inside && camera.position.x < P.flapX - 0.1; const nearF = smooth(0.15, 0.85, P.flapX - camera.position.x); lineGlow.material.opacity = 0.75 * (1 - open) * nearF; haze.material.opacity = (0.1 + 0.32 * open) * nearF;      // гаснет плавно, пока камера подходит к шторкам
  renderer.toneMappingExposure = expo; renderer.render(scene, camera);
  post.overlay({ vignette: vig, fade, flash, flashColor: 0xfffaf2 });
  return true;
};
window.debug = { scene, camera, hero, TL, renderer, heroS, sOut, tOutFree, P };
window.ready = true;
