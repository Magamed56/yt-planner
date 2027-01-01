// Свет стеллажа: у каждой ячейки своя лампочка. 1200+ настоящих источников не потянет ничто, поэтому яркость ламп лежит
// в маленькой текстуре (столбец × ярус), а шейдер сам находит «свою» ячейку по мировой точке и считает свет от её лампы.
// Туда же добавлены затенение в глубине ячейки и до четырёх фар кранов.
import * as THREE from 'three';

export const RACK = {
  cols: 50, levels: 24,        // 50 × 24 × 2 стороны = 2400 мест
  cw: 1.06, ch: 0.64, depth: 0.74,
  face: 0.9,                   // полуширина прохода: лицо стеллажа — на z = ±face
  y0: 0.62,                    // высота опоры нижнего яруса
  lift: { x: -1.06 },          // центр платформы лифта (перед первым столбцом), на оси дальнего стеллажа
};
export const cellX = (c) => (c + 0.5) * RACK.cw;
export const cellY = (l) => RACK.y0 + l * RACK.ch;
export const cellZ = (side) => (side ? 1 : -1) * (RACK.face + RACK.depth / 2);
export const LENGTH = RACK.cols * RACK.cw, TOP = RACK.y0 + RACK.levels * RACK.ch;

export function makeCellLight() {
  const { cols, levels } = RACK, data = new Float32Array(cols * levels * 2 * 4);
  const tex = new THREE.DataTexture(data, cols, levels * 2, THREE.RGBAFormat, THREE.FloatType);
  tex.minFilter = tex.magFilter = THREE.NearestFilter; tex.needsUpdate = true;
  const uniforms = {
    uCells: { value: tex },
    uCrane: { value: [0, 1, 2, 3].map(() => new THREE.Vector4(0, -99, 0, 0)) },
    uCraneCol: { value: new THREE.Color(0xfff0d2) },
    uBoost: { value: 1 },        // общая яркость ламп ячеек («глаз привык к темноте» на общем плане)
  };
  return {
    uniforms, data, tex,
    set(side, c, l, r, g, b, occupied = 1) { const i = ((l + side * levels) * cols + c) * 4; data[i] = r; data[i + 1] = g; data[i + 2] = b; data[i + 3] = occupied; },
    commit() { tex.needsUpdate = true; },
  };
}

const f = (x) => Number(x).toFixed(4);
const CHUNK = /* glsl */ `
  uniform sampler2D uCells; uniform vec4 uCrane[4]; uniform vec3 uCraneCol; uniform float uBoost;
  varying vec3 vWP; varying vec3 vWN;
  vec3 rackLight(vec3 wp, vec3 n, out float ao){
    ao = 1.0; vec3 sum = vec3(0.0);
    float side = wp.z < 0.0 ? 0.0 : 1.0, az = abs(wp.z), dep = az - ${f(RACK.face)};
    float cx = wp.x / ${f(RACK.cw)}, cy = (wp.y - ${f(RACK.y0 - 0.056)}) / ${f(RACK.ch)}, ic = floor(cx), il = floor(cy);
    if (ic >= 0.0 && ic < ${f(RACK.cols)} && il >= 0.0 && il < ${f(RACK.levels)} && dep > -0.12 && dep < ${f(RACK.depth + 0.1)}) {
      vec4 cell = texelFetch(uCells, ivec2(int(ic), int(il + side * ${f(RACK.levels)})), 0);
      float k = clamp(dep / ${f(RACK.depth)}, 0.0, 1.0);
      ao = mix(0.85, 0.2, sqrt(k));
      vec2 q = vec2(fract(cx) - 0.5, dep - ${f(RACK.depth / 2)}) / vec2(0.5, 0.36);
      if (n.y > 0.6 && fract(cy) < 0.12) ao *= 1.0 - 0.75 * cell.a * (1.0 - smoothstep(0.35, 1.0, length(q)));        // тень под сумкой
      vec3 lamp = vec3((ic + 0.5) * ${f(RACK.cw)}, ${f(RACK.y0)} + (il + 1.0) * ${f(RACK.ch)} - 0.15, (side * 2.0 - 1.0) * ${f(RACK.face + 0.13)});
      vec3 d = lamp - wp; float r2 = dot(d, d), nl = dot(n, d) / sqrt(r2);
      sum += cell.rgb * uBoost * (max(nl, 0.0) * 0.85 + 0.14) / (0.5 + r2 * 5.5);
    }
    for (int i = 0; i < 4; i++) {
      if (uCrane[i].w <= 0.0) continue;
      vec3 d = uCrane[i].xyz - wp; float r2 = dot(d, d), nl = dot(n, d) / sqrt(r2);
      sum += uCraneCol * uCrane[i].w * (max(nl, 0.0) * 0.9 + 0.1) * mix(1.0, ao, 0.6) / (0.5 + r2);
    }
    return sum;
  }`;

/** Подмешать свет стеллажа в материал (Standard или Lambert); прежний onBeforeCompile (например, vivid) сохраняется. */
export function withCells(material, U) {
  const before = material.onBeforeCompile, key = material.customProgramCacheKey ? material.customProgramCacheKey.bind(material) : () => '';
  const own = Object.prototype.hasOwnProperty.call(material, 'customProgramCacheKey') ? key() : '';
  material.onBeforeCompile = (sh, r) => {
    if (before) before.call(material, sh, r);
    Object.assign(sh.uniforms, U);
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP; varying vec3 vWN;')
      .replace('#include <project_vertex>', `#include <project_vertex>
        { vec4 w_ = vec4(transformed, 1.0); vec3 n_ = objectNormal;
          #ifdef USE_INSTANCING
            w_ = instanceMatrix * w_; n_ = mat3(instanceMatrix) * n_;
          #endif
          vWP = (modelMatrix * w_).xyz; vWN = mat3(modelMatrix) * n_; }`);
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\n' + CHUNK)
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
        { float ao_; vec3 wn_ = normalize(vWN) * (gl_FrontFacing ? 1.0 : -1.0); vec3 rl_ = rackLight(vWP, wn_, ao_);
          reflectedLight.indirectDiffuse *= ao_; reflectedLight.directDiffuse *= mix(0.45, 1.0, ao_);
          #ifdef STANDARD
            reflectedLight.indirectSpecular *= ao_;
          #endif
          reflectedLight.directDiffuse += diffuseColor.rgb * rl_; }`);
  };
  material.customProgramCacheKey = () => 'cells-' + own;
  return material;
}

/**
 * Тёмный полированный пол: отражает «окна» дальней стены. Луч отражения пересекаем с плоскостью стеллажа и берём яркость
 * ячеек из той же текстуры, размывая по вертикали, — вместо второго прохода по сцене.
 */
export function makeGlossFloor(U) {
  const m = new THREE.ShaderMaterial({
    fog: true,
    uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, { uGloss: { value: 0.5 }, uCam: { value: new THREE.Vector3() } }, {}]),
    vertexShader: `varying vec3 vWP; #include <fog_pars_vertex>
      void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vWP = w.xyz; vec4 mvPosition = viewMatrix * w; gl_Position = projectionMatrix * mvPosition; 
      #include <fog_vertex>
      }`.replace('varying vec3 vWP; #include', 'varying vec3 vWP;\n#include'),
    fragmentShader: `uniform sampler2D uCells; uniform vec4 uCrane[4]; uniform vec3 uCraneCol; uniform float uBoost, uGloss; uniform vec3 uCam; varying vec3 vWP;
      #include <common>
      #include <dithering_pars_fragment>
      #include <fog_pars_fragment>
      vec3 cellAt(float x, float y){
        float cx = x / ${f(RACK.cw)}, cy = (y - ${f(RACK.y0)}) / ${f(RACK.ch)} - 0.5, l0 = floor(cy), k = cy - l0;
        if (cx < 0.0 || cx >= ${f(RACK.cols)}) return vec3(0.0);
        float edge = smoothstep(0.0, 3.0, cx) * smoothstep(0.0, 3.0, ${f(RACK.cols)} - cx), c0 = min(floor(cx), ${f(RACK.cols - 1)});
        vec3 a = l0 < 0.0 || l0 >= ${f(RACK.levels)} ? vec3(0.0) : texelFetch(uCells, ivec2(int(c0), int(l0)), 0).rgb;
        vec3 b = l0 + 1.0 < 0.0 || l0 + 1.0 >= ${f(RACK.levels)} ? vec3(0.0) : texelFetch(uCells, ivec2(int(c0), int(l0 + 1.0)), 0).rgb;
        return mix(a, b, k) * edge;
      }
      void main(){
        vec2 g = vWP.xz / 3.0; vec2 e = abs(fract(g) - 0.5) / fwidth(g);                          // швы плит
        float seam = 1.0 - clamp(min(0.5 / fwidth(g).x - e.x, 0.5 / fwidth(g).y - e.y), 0.0, 1.0);
        vec3 col = vec3(0.011, 0.017, 0.031) * (1.0 - 0.35 * seam * smoothstep(60.0, 10.0, distance(uCam, vWP)));
        vec3 dir = normalize(vWP - uCam); dir.y = -dir.y;
        float fres = 0.05 + 0.95 * pow(1.0 - clamp(dir.y, 0.0, 1.0), 4.0);
        if (vWP.z > -${f(RACK.face)} && dir.z < -0.02) {
          float s = (vWP.z + ${f(RACK.face)}) / -dir.z; vec3 h = vWP + dir * s; h.x += (sin(vWP.z * 1.7 + vWP.x * 0.9) + sin(vWP.z * 3.1)) * 0.12 * min(1.0, s * 0.1); float blur = 0.4 + 0.09 * s; vec3 sum = vec3(0.0); float ws = 0.0;
          for (int i = -3; i <= 3; i++) for (int j = -1; j <= 1; j++) { float o = float(i), q = float(j), w = exp(-o * o * 0.18 - q * q * 0.5); sum += w * cellAt(h.x + (q + 0.3 * o) * 1.06, h.y + o * blur * 1.3); ws += w; }
          col += sum / ws * uBoost * uGloss * fres * vec3(0.92, 1.0, 1.35) * 0.17 * exp(-s * 0.06);
        }
        for (int i = 0; i < 4; i++) if (uCrane[i].w > 0.0) { vec3 d = uCrane[i].xyz - vWP; col += uCraneCol * uCrane[i].w * 0.02 / (0.6 + 0.25 * dot(d, d)); }
        gl_FragColor = vec4(col, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
        #include <fog_fragment>
        #include <dithering_fragment>
      }`,
  });
  Object.assign(m.uniforms, U);      // текстура ячеек и фары — те же объекты, что у всех материалов стеллажа
  return m;
}
