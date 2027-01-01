// Геометрия «вытягиванием профиля вдоль пути»: ленты, борта, жёлобы, рельсы, трубы.
import * as THREE from 'three';

const UP = new THREE.Vector3(0, 1, 0);

/**
 * Кадры (системы координат) вдоль ломаной points (Vector3[]), желательно с равным шагом.
 * Возвращает [{p, t, r, u, s}] — точка, касательная, «вправо», «вверх», пройденный путь.
 * bank(s) — крен в радианах: плюс наклоняет правый край вниз (вираж вправо).
 */
export function makeFrames(points, { bank = null } = {}) {
  const n = points.length, frames = [];
  let s = 0;
  for (let i = 0; i < n; i++) {
    const a = points[Math.max(0, i - 1)], b = points[Math.min(n - 1, i + 1)];
    const t = b.clone().sub(a).normalize();
    const r = t.clone().cross(UP).normalize();
    const u = r.clone().cross(t).normalize();
    if (i > 0) s += points[i].distanceTo(points[i - 1]);
    frames.push({ p: points[i].clone(), t, r, u, s });
  }
  if (bank) {
    for (const f of frames) {
      const b = bank(f.s), c = Math.cos(b), si = Math.sin(b);
      const r = f.r.clone().multiplyScalar(c).addScaledVector(f.u, -si);
      const u = f.u.clone().multiplyScalar(c).addScaledVector(f.r, si);
      f.r = r; f.u = u;
    }
  }
  frames.length_ = s;
  return frames;
}

/** Прямой отрезок a→b как пара кадров. */
export const straightFrames = (a, b) => makeFrames([a, b]);

/** Интерполированный кадр на расстоянии s от начала. */
export function frameAt(frames, s, out = {}) {
  const n = frames.length;
  let lo = 0, hi = n - 1;
  if (s <= frames[0].s) { lo = 0; hi = 1; } else if (s >= frames[n - 1].s) { lo = n - 2; hi = n - 1; } else {
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (frames[m].s <= s) lo = m; else hi = m; }
  }
  const A = frames[lo], B = frames[hi], k = (s - A.s) / (B.s - A.s || 1);
  out.p = (out.p ?? new THREE.Vector3()).copy(A.p).lerp(B.p, k);
  if (k < 0 || k > 1) out.p.copy(A.p).addScaledVector(B.p.clone().sub(A.p), k);   // экстраполяция за концы
  out.t = (out.t ?? new THREE.Vector3()).copy(A.t).lerp(B.t, Math.min(1, Math.max(0, k))).normalize();
  out.r = (out.r ?? new THREE.Vector3()).copy(A.r).lerp(B.r, Math.min(1, Math.max(0, k))).normalize();
  out.u = (out.u ?? new THREE.Vector3()).copy(out.r).cross(out.t).normalize();
  return out;
}

/** Матрица объекта, стоящего на пути: локальный +X — вперёд, +Y — вверх, +Z — вправо. */
export function frameMatrix(f, out = new THREE.Matrix4()) {
  return out.makeBasis(f.t, f.u, f.r).setPosition(f.p);
}

/**
 * Вытянуть профиль вдоль кадров. profile — ломаная [[вправо, вверх], ...] в сечении.
 * Каждый отрезок профиля — своя полоса (жёсткое ребро поперёк, гладко вдоль).
 * Нормаль отрезка смотрит «влево от направления обхода»: слева-направо → вверх.
 * UV: u = путь / uScale (для бегущей текстуры), v = 0..1 поперёк отрезка.
 */
export function sweep(frames, profile, { uScale = 1, vRange = null } = {}) {
  const segs = profile.length - 1, n = frames.length;
  const pos = new Float32Array(segs * n * 2 * 3), uv = new Float32Array(segs * n * 2 * 2);
  const idx = [];
  const v = new THREE.Vector3();
  let k = 0, ku = 0;
  for (let sg = 0; sg < segs; sg++) {
    const base = sg * n * 2;
    for (let i = 0; i < n; i++) {
      const f = frames[i];
      for (let e = 0; e < 2; e++) {
        const [x, y] = profile[sg + e];
        v.copy(f.p).addScaledVector(f.r, x).addScaledVector(f.u, y);
        pos[k++] = v.x; pos[k++] = v.y; pos[k++] = v.z;
        uv[ku++] = f.s / uScale;
        uv[ku++] = vRange ? vRange[0] + (vRange[1] - vRange[0]) * e : e;
      }
      if (i < n - 1) {
        const a = base + i * 2, b = a + 1, c = a + 2, d = a + 3;
        idx.push(a, b, d, a, d, c);
      }
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

/** Точки кривой с равным шагом ≈ step. */
export function spaced(curve, step) {
  const n = Math.max(2, Math.round(curve.getLength() / step));
  return curve.getSpacedPoints(n);
}
