// «Гостиница для чемоданов»: зал, где деваться некуда → лифт вдоль стеллажа → робот-кран → ячейка и ночник →
// стеллаж целиком (сверху место под число) → побудка. Кадр полностью определяется временем t.
//   (а) 0 → lift          очередь: лента встаёт                         world_queue.js
//   (б) lift → crane      лифт                                          world_rack.js
//   (в) crane → reveal    кран забирает чемодан и ставит в ячейку       world_rack.js
//   (г) reveal → wake     отъезд; с wide — стеллаж целиком              world_rack.js
//   (д) wake → end        побудка (начинается самостоятельно)           world_rack.js
// Если в timeline есть якорь robots (после wide): robots → count−0,9 — отдельный план с двумя кранами (robots.js), затем общий план
// крупнее, волна света и бегущее число 2400 (counter.js). Без robots этих планов нет.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Post } from 'kit/post.js';
import { clamp } from 'kit/util.js';
import { buildQueue } from './world_queue.js';
import { buildRackWorld } from './world_rack.js';
import { makeCounter } from './counter.js';

const q = new URLSearchParams(location.search);
const W = Number(q.get('w')) || 1920, H = Number(q.get('h')) || 1080;
const canvas = document.getElementById('c');
canvas.width = W; canvas.height = H; canvas.style.width = W + 'px'; canvas.style.height = H + 'px';
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(W, H, false);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1.0;

const TL = window.TL_OVERRIDE ?? await (await fetch(q.get('tl') ? `./${q.get('tl')}` : './timeline.json')).json();
const env = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
const ctx = { TL, env, aspect: W / H }, post = new Post(renderer, W, H);
const A = buildQueue(ctx), R = buildRackWorld(ctx), counter = TL.robots === undefined ? null : await makeCounter(W, H);

window.sceneDuration = TL.end;
window.renderAt = (tIn) => {
  const t = clamp(tIn, 0, TL.end), w = t < TL.lift ? A : R;
  const ov = w.update(t);
  renderer.render(w.scene, w.camera);
  post.overlay(ov);
  if (counter && ov.count) counter(renderer, ov.count);
  return true;
};
window.debug = { A, R, renderer, TL };
window.ready = true;
