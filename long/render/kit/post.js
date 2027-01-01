// Дешёвая «постобработка» без отдельных проходов по сцене:
//  • overlay — полноэкранный слой поверх кадра: виньетка, затемнение, цветная вспышка;
//  • iris    — круговой переход: вторая сцена (из render target) видна внутри/снаружи круга
//              со светящимся кольцом по границе.
import * as THREE from 'three';

const VERT = /* glsl */ `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;

export class Post {
  constructor(renderer, width, height) {
    this.renderer = renderer;
    this.aspect = width / height;
    this.cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const quad = new THREE.PlaneGeometry(2, 2);

    this.overlayMat = new THREE.ShaderMaterial({
      transparent: true, depthTest: false, depthWrite: false, premultipliedAlpha: true, toneMapped: false,
      uniforms: {
        uAspect: { value: this.aspect }, uVig: { value: 0.35 }, uVigColor: { value: new THREE.Color(0x000000) },
        uFade: { value: 0 }, uFlash: { value: new THREE.Vector4(1, 1, 1, 0) },
      },
      vertexShader: VERT,
      fragmentShader: /* glsl */ `
        uniform float uAspect, uVig, uFade; uniform vec3 uVigColor; uniform vec4 uFlash; varying vec2 vUv;
        float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
        void main(){
          vec2 p = (vUv - 0.5) * vec2(uAspect, 1.0);
          float r = length(p) / length(vec2(uAspect, 1.0) * 0.5);
          float v = smoothstep(0.42, 1.08, r) * uVig;
          float a = 1.0 - (1.0 - v) * (1.0 - uFade);
          a = clamp(a + (h(gl_FragCoord.xy) - 0.5) / 128.0 * step(0.002, a), 0.0, 1.0);   // дизеринг против полос
          vec3 rgb = uVigColor * a;
          rgb = uFlash.rgb * uFlash.a + rgb * (1.0 - uFlash.a);
          gl_FragColor = vec4(rgb, uFlash.a + a * (1.0 - uFlash.a));
        }`,
    });
    this.overlayScene = new THREE.Scene();
    this.overlayScene.add(new THREE.Mesh(quad, this.overlayMat));

    this.irisMat = new THREE.ShaderMaterial({
      transparent: true, depthTest: false, depthWrite: false, premultipliedAlpha: true,
      uniforms: {
        tMap: { value: null }, uAspect: { value: this.aspect }, uCenter: { value: new THREE.Vector2(0.5, 0.5) },
        uRadius: { value: 0 }, uSoft: { value: 0.004 }, uInvert: { value: 0 },
        uRing: { value: new THREE.Color(0x66e0ff) }, uRingW: { value: 0.02 }, uRingAmt: { value: 1 },
      },
      vertexShader: VERT,
      fragmentShader: /* glsl */ `
        uniform sampler2D tMap; uniform float uAspect, uRadius, uSoft, uInvert, uRingW, uRingAmt; uniform vec2 uCenter; uniform vec3 uRing;
        varying vec2 vUv;
        void main(){
          float d = length((vUv - uCenter) * vec2(uAspect, 1.0));
          float inside = 1.0 - smoothstep(uRadius - uSoft, uRadius + uSoft, d);
          if (uInvert > 0.5) inside = 1.0 - inside;
          gl_FragColor = vec4(texture2D(tMap, vUv).rgb, 1.0);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
          float k = (d - uRadius) / uRingW;
          float ring = (exp(-k * k) + 0.35 * exp(-k * k * 0.08)) * uRingAmt;
          gl_FragColor = vec4(gl_FragColor.rgb * inside + uRing * ring, inside);
        }`,
    });
    this.irisScene = new THREE.Scene();
    this.irisScene.add(new THREE.Mesh(quad, this.irisMat));

    this.rt = new THREE.WebGLRenderTarget(width, height, { type: THREE.HalfFloatType, samples: 4, depthBuffer: true });
  }

  /** Отрисовать scene/camera во внутренний render target (для последующего iris). */
  renderToTarget(scene, camera) {
    const r = this.renderer;
    r.setRenderTarget(this.rt);
    r.clear();
    r.render(scene, camera);
    r.setRenderTarget(null);
  }

  /** Круговой переход поверх уже нарисованного кадра. center — в долях кадра (0..1, y вверх), radius — в высотах кадра. */
  iris({ center = [0.5, 0.5], radius, invert = false, ringColor = 0x66e0ff, ringWidth = 0.02, ringAmount = 1 }) {
    const u = this.irisMat.uniforms;
    u.tMap.value = this.rt.texture;
    u.uCenter.value.set(center[0], center[1]);
    u.uRadius.value = radius; u.uInvert.value = invert ? 1 : 0;
    u.uRing.value.set(ringColor); u.uRingW.value = ringWidth; u.uRingAmt.value = ringAmount;
    this.#draw(this.irisScene);
  }

  /** Виньетка / затемнение / вспышка поверх кадра. */
  overlay({ vignette = 0.35, fade = 0, flash = 0, flashColor = 0xffffff, vignetteColor = 0x000000 } = {}) {
    const u = this.overlayMat.uniforms;
    u.uVig.value = vignette; u.uFade.value = fade; u.uVigColor.value.set(vignetteColor);
    const c = new THREE.Color(flashColor).convertLinearToSRGB();   // Color хранит линейные значения, а пишем прямо в sRGB-кадр
    u.uFlash.value.set(c.r, c.g, c.b, flash);
    this.#draw(this.overlayScene);
  }

  /** Максимальный радиус (в высотах кадра), закрывающий весь кадр из точки center. */
  coverRadius(center) {
    const dx = Math.max(center[0], 1 - center[0]) * this.aspect, dy = Math.max(center[1], 1 - center[1]);
    return Math.hypot(dx, dy) + 0.02;
  }

  #draw(scene) {
    const r = this.renderer, keep = r.autoClear;
    r.autoClear = false;
    r.render(scene, this.cam);
    r.autoClear = keep;
  }
}
