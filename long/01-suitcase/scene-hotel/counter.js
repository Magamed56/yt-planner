// Крупное число поверх кадра: 0 → 2400 вместе с волной света. Рисуется на 2D-холсте в размер кадра, пиксель в пиксель.
// Разряды стоят в ячейках равной ширины и выровнены вправо, поэтому цифры не дрожат, пока число бежит.
import * as THREE from 'three';
import { clamp, lerp, smooth, dampedCos } from 'kit/util.js';

export async function makeCounter(W, H, { total = 2400, x = 0.275, y = 0.155, size = 0.27 } = {}) {
  const font = new FontFace('HotelDigits', 'local("Inter ExtraBold"), local("Inter-ExtraBold")'); await font.load(); document.fonts.add(font);      // нет шрифта — сцена упадёт сразу, а не нарисует чужой
  const c = document.createElement('canvas'), ch = Math.round(H * 0.42); c.width = W; c.height = ch; const g = c.getContext('2d');
  const px = Math.round(H * size), face = `${px}px HotelDigits`; g.font = face; const cw = Math.max(...'0123456789'.split('').map((d) => g.measureText(d).width)) * 0.985, cap = g.measureText('0').actualBoundingBoxAscent;
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.NoColorSpace; tex.generateMipmaps = false; tex.minFilter = tex.magFilter = THREE.LinearFilter; tex.premultiplyAlpha = true;
  const mat = new THREE.ShaderMaterial({ transparent: true, depthTest: false, depthWrite: false, premultipliedAlpha: true, toneMapped: false, uniforms: { t: { value: tex } }, vertexShader: 'varying vec2 u; void main(){ u = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }', fragmentShader: 'uniform sampler2D t; varying vec2 u; void main(){ gl_FragColor = texture2D(t, u); }' });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2 * ch / H).translate(0, 1 - ch / H, 0), mat), scene = new THREE.Scene(); quad.frustumCulled = false; scene.add(quad); const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  /** p — доля счёта 0..1; tau — секунды от начала счёта; done — секунды после конца (<0, пока бежит). */
  return function draw(renderer, { p, tau, done }) {
    const a = smooth(-0.06, 0.12, tau); if (a <= 0) return;
    const text = String(Math.round(total * clamp(p))), s = lerp(0.86, 1, smooth(-0.06, 0.25, tau)) * lerp(0.95, 1, clamp(p)) * (1 + (done > 0 ? 0.085 * Math.exp(-5.5 * done) * Math.sin(17 * done) : 0));
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, ch); g.font = face; g.textAlign = 'center'; g.textBaseline = 'alphabetic'; g.globalAlpha = a;
    g.setTransform(s, 0, 0, s, W * x, H * y);
    for (const pass of [0, 1]) {
      g.fillStyle = pass ? '#ffffff' : '#04101f'; g.shadowColor = pass ? 'transparent' : 'rgba(2,8,20,0.85)'; g.shadowBlur = pass ? 0 : H * 0.03; g.shadowOffsetY = 0;
      for (let i = 0; i < text.length; i++) g.fillText(text[text.length - 1 - i], (1.5 - i) * cw, cap / 2);
    }
    tex.needsUpdate = true; const keep = renderer.autoClear; renderer.autoClear = false; renderer.render(scene, cam); renderer.autoClear = keep;
  };
}
void dampedCos;
