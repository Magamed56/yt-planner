// Общая «сцена-площадка»: рендерер в той же настройке, что у утверждённого фрагмента, и якоря timeline.json.
import * as THREE from 'three';
import { Post } from 'kit/post.js';

/** Канвас, WebGL-рендерер (Neutral-тонмаппинг, мягкие тени), постобработка. Размер — из ?w=&h=. */
export function makeStage({ exposure = 1.0 } = {}) {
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
  renderer.toneMappingExposure = exposure;
  return { renderer, canvas, W, H, aspect: W / H, post: new Post(renderer, W, H) };
}

/**
 * Якоря из timeline.json в заданном порядке. Если монтаж сдвинул якорь за соседний, порядок сохраняется:
 * каждый следующий не раньше предыдущего + gap (секунд).
 */
export async function loadAnchors(order, { gap = 0.2, url = './timeline.json' } = {}) {
  const raw = await (await fetch(url)).json(), q = new URLSearchParams(location.search), out = {};
  let prev = -Infinity;
  for (const k of order) {
    const v = Number(q.get('tl_' + k) ?? raw[k]);                  // ?tl_имя=сек — проверить сдвиг якоря, не правя файл
    if (!Number.isFinite(v)) throw new Error(`timeline.json: нет якоря «${k}»`);
    out[k] = Math.max(v, prev === -Infinity ? v : prev + gap);
    prev = out[k];
  }
  return out;
}

/**
 * Радиальный смаз (ощущение скорости) поверх уже нарисованного кадра: копия кадра размывается от точки схода,
 * а область «keep» (эллипс вокруг нашего чемодана) и центр остаются резкими.
 */
export class SpeedBlur {
  constructor(renderer, W, H, taps = 10) {
    this.renderer = renderer;
    this.tex = new THREE.FramebufferTexture(W, H);
    this.tex.minFilter = this.tex.magFilter = THREE.LinearFilter;
    this.mat = new THREE.ShaderMaterial({
      depthTest: false, depthWrite: false, toneMapped: false,
      uniforms: { tMap: { value: this.tex }, uC: { value: new THREE.Vector2(0.5, 0.5) }, uAmt: { value: 0 }, uAspect: { value: W / H }, uKeep: { value: new THREE.Vector4(0.5, 0, 0.3, 0.45) } },
      vertexShader: /* glsl */ `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
      fragmentShader: /* glsl */ `
        uniform sampler2D tMap; uniform vec2 uC; uniform float uAmt, uAspect; uniform vec4 uKeep; varying vec2 vUv;
        float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
        void main(){
          vec2 d = vUv - uC;
          float r = length(d * vec2(uAspect, 1.0));
          vec2 k = (vUv - uKeep.xy) / uKeep.zw;
          float a = uAmt * smoothstep(0.08, 0.9, r) * smoothstep(0.75, 1.25, length(k));
          vec3 c = vec3(0.0); float w = 0.0, j = h(gl_FragCoord.xy) - 0.5;
          for (int i = 0; i < ${taps}; i++) { float f = (float(i) + 0.5 + j) / ${taps.toFixed(1)}; vec2 q = clamp(vUv - d * a * f, 0.001, 0.999); float g = 1.0 - 0.5 * f; c += texture2D(tMap, q).rgb * g; w += g; }
          gl_FragColor = vec4(c / w, 1.0);
        }`,
    });
    this.scene = new THREE.Scene();
    this.scene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.mat));
    this.cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  }
  /** amount 0..~0.35 — доля пути до точки схода; center — точка схода в долях кадра; keep — [x, y, rx, ry] резкого эллипса. */
  apply(amount, center, keep) {
    if (amount < 0.003) return;
    const u = this.mat.uniforms, r = this.renderer, auto = r.autoClear;
    r.copyFramebufferToTexture(this.tex);
    u.uAmt.value = amount; u.uC.value.set(center[0], center[1]); if (keep) u.uKeep.value.set(...keep);
    r.autoClear = false; r.render(this.scene, this.cam); r.autoClear = auto;
  }
}

/** Большие плоскости (пол, небо) — рисовать последними: закрытые предметами пиксели не считаются дважды. */
export function floorsLast(scene, order = 3, min = 30) {
  scene.traverse((o) => { if (o.isMesh && !o.material.transparent && o.geometry.type === 'PlaneGeometry' && o.geometry.parameters.width > min) o.renderOrder = order; });
}
