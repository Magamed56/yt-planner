// «Пересадка-погоня»: самая быстрая сцена главы.
//
//   start → race        «глазами чемодана»: люк самолёта → спуск → зал → вираж → рамка (зелёная вспышка) → развилка
//   race → final        вид сверху/сбоку: наш и второй чемодан мчатся к люку, люк медленно закрывается
//   final → end         у самого люка; второй остаётся на вставшей ленте; обрыв за миг до исхода
//
// Часы/таймер рисует монтаж — правый верхний угол кадра держим спокойным.
// Рендер: node long/render/render.mjs long/01-suitcase/scene-transfer --shared ../scene --out …
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import * as THREE from 'three';
import { clamp } from 'kit/util.js';
import { makeStage, loadAnchors, SpeedBlur } from 'kit/stage.js';
import { SCAN } from '/shared/world_scan.js';
import { buildWorldRun } from './world_run.js';
import { buildWorldRace } from './world_race.js';

const st = makeStage(), blur = new SpeedBlur(st.renderer, st.W, st.H, 9);
const TL = await loadAnchors(['start', 'wall', 'scan', 'fork', 'race', 'merge', 'final', 'stop', 'end'], { gap: 0.35 });
SCAN.resolution = [st.W, st.H];
const env = new THREE.PMREMGenerator(st.renderer).fromScene(new RoomEnvironment(), 0.04).texture;
const ctx = { TL, env, renderer: st.renderer, aspect: st.aspect }, run = buildWorldRun(ctx), race = buildWorldRace(ctx);

window.sceneDuration = TL.end;
window.renderAt = (tIn) => {
  const t = clamp(tIn, TL.start, TL.end), w = t < TL.race ? run : race, ov = w.update(t);
  st.renderer.render(w.scene, w.camera);
  if (ov.blur) blur.apply(ov.blur, ov.center, ov.keep);
  st.post.overlay(ov);
  return true;
};
window.ready = true;
