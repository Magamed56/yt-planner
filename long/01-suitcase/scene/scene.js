// «Куда исчезает твой чемодан в аэропорту?» — пробный фрагмент: поездка чемодана за стеной.
// Пять сцен в четырёх «мирах»; кадр полностью определяется временем t (см. window.renderAt).
//
//   A  0 → pov            стойка регистрации, чемодан уезжает сквозь шторки      (world_ab.js)
//   B  pov → portal       «глазами чемодана»: спуск, вираж, слияние               (world_ab.js)
//   C  portal → ct        рамка-сканер бирок: лазеры, 10 цифр, зелёная галочка    (world_scan.js)
//   D  ct → junction      въезд в томограф → кольцевой переход → «рентген», утка  (world_scan.js + world_xray.js)
//   E  junction → end     развилка с толкателями → подъём над огромным залом      (world_sort.js)
//
// Времена сцен — в timeline.json (секунды итогового ролика). Параметры каждой сцены — вверху её файла
// (AB, SCAN, XRAY, SORT). Общие модули — в long/render/kit/.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Post } from 'kit/post.js';
import { clamp, ramp, ease } from 'kit/util.js';
import { buildWorldAB } from './world_ab.js';
import { buildWorldScan, SCAN } from './world_scan.js';
import { buildWorldXray } from './world_xray.js';
import { buildWorldSort } from './world_sort.js';

// ------------------------------- общие параметры -------------------------------
const LOOKDEV = {
  exposure: 1.0,
  irisIn: { color: 0x66e0ff, width: 0.022 },      // кольцо «томограф → рентген»
  irisOut: { before: 0.14, after: 0.16 },         // «рентген → развилка»: сколько секунд до и после TL.junction
};

const q = new URLSearchParams(location.search);
const W = Number(q.get('w')) || 1920, H = Number(q.get('h')) || 1080;
const canvas = document.getElementById('c');
canvas.width = W; canvas.height = H; canvas.style.width = W + 'px'; canvas.style.height = H + 'px';

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(W, H, false);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = LOOKDEV.exposure;

const TL = await (await fetch('./timeline.json')).json();
SCAN.resolution = [W, H];
const env = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
const ctx = { TL, env, aspect: W / H };
const post = new Post(renderer, W, H);

const AB = buildWorldAB(ctx);
const SC = buildWorldScan(ctx);
const XR = buildWorldXray(ctx);
const SO = buildWorldSort(ctx);
console.log('worlds', JSON.stringify({ ab: AB.info, sort: SO.info }));

const draw = (w) => renderer.render(w.scene, w.camera);

window.sceneDuration = TL.end;
window.renderAt = (tIn) => {
  const t = clamp(tIn, 0, TL.end);
  const { before, after } = LOOKDEV.irisOut;
  let ov;
  if (t < TL.portal) { ov = AB.update(t); draw(AB); }
  else if (t < TL.ct) { ov = SC.update(t); draw(SC); }
  else if (t < SC.tRing0) { ov = SC.update(t); draw(SC); }
  else if (t < XR.tRing1) {
    // кольцо раскрывается из тоннеля томографа: внутри — рентген, снаружи — машина
    ov = SC.update(t); XR.update(t);
    post.renderToTarget(XR.scene, XR.camera);
    draw(SC);
    const c = SC.boreUV(), k = ramp(SC.tRing0, XR.tRing1, t);
    post.iris({ center: c, radius: post.coverRadius(c) * ease.in2(k) + 0.02 * k, ringColor: LOOKDEV.irisIn.color, ringWidth: LOOKDEV.irisIn.width, ringAmount: 1 });
  } else if (t < TL.junction - before) { ov = XR.update(t); draw(XR); }
  else if (t < TL.junction + after) {
    // рентгеновский круг схлопывается в наш чемодан на развилке
    ov = SO.update(t); XR.update(t);
    post.renderToTarget(XR.scene, XR.camera);
    draw(SO);
    const c = SO.heroUV(), k = ramp(TL.junction - before, TL.junction + after, t);
    post.iris({ center: c, radius: post.coverRadius(c) * (1 - ease.out2(k)), ringColor: LOOKDEV.irisIn.color, ringWidth: LOOKDEV.irisIn.width, ringAmount: 1 - k * 0.3 });
  } else { ov = SO.update(t); draw(SO); }
  post.overlay(ov);
  return true;
};
window.ready = true;
