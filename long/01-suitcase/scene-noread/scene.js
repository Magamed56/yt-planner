// «Мятая бирка»: рамка не читает бирку → на сотню таких два-три → стрелка уводит чемодан к светлому посту.
//
//   а  enter → crowd    рамка с лазерами: две попытки, два отказа             (world_gate.js)
//   б  crowd → divert   сотня чемоданов сверху, трое без «имени»               (world_crowd.js)
//   в  divert → end     стрелка, тихая боковая лента, светлый пост в глубине   (world_gate.js)
//
// Якоря — timeline.json. Рендер: node long/render/render.mjs long/01-suitcase/scene-noread --shared ../scene --out …
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { clamp } from 'kit/util.js';
import { makeStage, loadAnchors, floorsLast } from 'kit/stage.js';
import { SCAN } from '/shared/world_scan.js';
import { buildWorldGate } from './world_gate.js';
import { buildWorldCrowd } from './world_crowd.js';

const st = makeStage();
const TL = await loadAnchors(['enter', 'scan', 'fail1', 'retry', 'fail2', 'crowd', 'reds', 'divert', 'switch', 'end'], { gap: 0.25 });
SCAN.resolution = [st.W, st.H];
const env = new THREE.PMREMGenerator(st.renderer).fromScene(new RoomEnvironment(), 0.04).texture;
const ctx = { TL, env, aspect: st.aspect };
const gate = buildWorldGate(ctx), crowd = buildWorldCrowd(ctx);
for (const w of [gate, crowd]) floorsLast(w.scene);

window.sceneDuration = TL.end;
window.renderAt = (tIn) => {
  const t = clamp(tIn, TL.enter, TL.end), w = t >= TL.crowd && t < TL.divert ? crowd : gate, ov = w.update(t);
  st.renderer.render(w.scene, w.camera);
  st.post.overlay(ov);
  return true;
};
window.ready = true;
