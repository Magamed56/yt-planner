// Лётное поле: большой белый самолёт без надписей (с настоящим проёмом грузового люка и трюмом), перрон, небо, дальний план.
// Самолёт лежит вдоль X, нос в −X; люк на борту +Z, его центр — x = 0. Земля — y = 0.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { clamp, lerp, mulberry32, TAU } from 'kit/util.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const std = (color, roughness = 0.5, metalness = 0, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness, metalness, ...extra });
const sh = (m, cast = true, receive = true) => { m.castShadow = cast; m.receiveShadow = receive; return m; };

// ------------------------------- размеры самолёта -------------------------------
export const JET = { R: 2.82, cy: 4.75, nose: -14, tail: 42, noseLen: 7.5, tailLen: 17 };

/** Сечение фюзеляжа на станции x: центр cy и радиус r. */
function station(x) {
  const J = JET, dn = clamp((x - J.nose) / J.noseLen), dt = clamp((J.tail - x) / J.tailLen);
  const rn = Math.pow(1 - Math.pow(1 - dn, 2.3), 0.58), rt = 0.11 + 0.89 * Math.sin((Math.PI / 2) * Math.pow(dt, 0.8));
  return { r: J.R * Math.max(0.004, Math.min(rn, rt)), cy: J.cy - 0.75 * Math.pow(1 - dn, 2) + 1.75 * Math.pow(1 - dt, 1.7) };
}
/** Точка обшивки: a = 0 — верх, a = π/2 — борт +Z; out — отступ наружу. */
export function skin(x, a, out = 0) { const s = station(x); return V(x, s.cy + (s.r + out) * Math.cos(a), (s.r + out) * Math.sin(a)); }
/** Угол, на котором обшивка цилиндрической части находится на высоте y (борт +Z). */
export const angleAt = (y) => Math.acos(clamp((y - JET.cy) / JET.R, -1, 1));

/** Лоскут обшивки x0..x1 × a0..a1 с отступом out (flip — нормали внутрь). */
function patch(x0, x1, a0, a1, out, nx = 8, na = 10, flip = false) {
  const pos = [], idx = [];
  for (let i = 0; i <= nx; i++) for (let j = 0; j <= na; j++) { const p = skin(lerp(x0, x1, i / nx), lerp(a0, a1, j / na), out); pos.push(p.x, p.y, p.z); if (i < nx && j < na) { const q = i * (na + 1) + j, r = q + na + 1; if (flip) idx.push(q, r, q + 1, q + 1, r, r + 1); else idx.push(q, q + 1, r, q + 1, r + 1, r); } }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  return g;
}
/** Полоска на обшивке вдоль ломаной [[x, a], …] шириной w — шов, контур двери. */
function seam(pts, w, out = 0.006) {
  const pos = [], idx = [];
  pts.forEach((p, i) => {
    const A = skin(...pts[Math.max(0, i - 1)], out), B = skin(...pts[Math.min(pts.length - 1, i + 1)], out), c = skin(p[0], p[1], out), s = station(p[0]), n = V(0, c.y - s.cy, c.z).normalize();
    const side = B.sub(A).normalize().cross(n).multiplyScalar(w / 2); pos.push(c.x - side.x, c.y - side.y, c.z - side.z, c.x + side.x, c.y + side.y, c.z + side.z);
    if (i < pts.length - 1) { const k = i * 2; idx.push(k, k + 1, k + 2, k + 1, k + 3, k + 2, k, k + 2, k + 1, k + 1, k + 2, k + 3); }
  });
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  return g;
}
const rectPath = (x0, x1, a0, a1, n = 8) => { const o = []; for (let i = 0; i <= n; i++) o.push([lerp(x0, x1, i / n), a0]); for (let i = 1; i <= n; i++) o.push([x1, lerp(a0, a1, i / n)]); for (let i = 1; i <= n; i++) o.push([lerp(x1, x0, i / n), a1]); for (let i = 1; i <= n; i++) o.push([x0, lerp(a1, a0, i / n)]); return o; };

/** Крыло/киль: сечения [{ p: носок, chord, thick }], ось толщины up. */
function wing(sections, up = V(0, 1, 0)) {
  const N = 12, prof = [];
  for (let i = 0; i <= N; i++) { const x = 0.5 * (1 - Math.cos((Math.PI * i) / N)); prof.push([x, 5 * (0.2969 * Math.sqrt(x) - 0.126 * x - 0.3516 * x * x + 0.2843 * x ** 3 - 0.1036 * x ** 4)]); }
  const ring = [...prof.map(([x, y]) => [x, y]), ...prof.slice(1, -1).reverse().map(([x, y]) => [x, -y * 0.75])], M = ring.length, pos = [], idx = [];
  sections.forEach((s, k) => { for (const [x, y] of ring) { const p = s.p.clone().add(V(x * s.chord, 0, 0)).addScaledVector(up, y * s.thick * s.chord); pos.push(p.x, p.y, p.z); } if (k) for (let i = 0; i < M; i++) { const a = (k - 1) * M + i, b = (k - 1) * M + ((i + 1) % M), c = a + M, d = b + M; idx.push(a, b, c, b, d, c); } });
  const base = (sections.length - 1) * M; for (let i = 1; i < M - 1; i++) idx.push(base, base + i, base + i + 1);
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  return g;
}

/**
 * Самолёт. hatch: { w, y0 (порог), y1 (верх) } — грузовой люк на борту +Z.
 * Возвращает { group, door(k): k = 1 — распахнут, 0 — закрыт; holdLight; lampMat; gap(k) — высота щели над порогом }.
 */
export function makeJet({ hatch = { w: 2.7, y0: 2.72, y1: 4.46 }, openAngle = 1.95, holdLightColor = 0xffe3b8, holdLight = 14, detail = true } = {}) {
  const J = JET, group = new THREE.Group(), fans = [], hx = hatch.w / 2, a0 = angleAt(hatch.y1), a1 = angleAt(hatch.y0);
  const white = std(0xf3f4f6, 0.32, 0.0), grey = std(0xbfc6cf, 0.4, 0.3), dark = std(0x20252e, 0.5, 0.2), glass = std(0x1a2533, 0.12, 0.3), lineM = std(0xa9b0ba, 0.6), rubber = std(0x1a1b1f, 0.75);
  const add = (g, m, cast = true, receive = true) => { const o = sh(new THREE.Mesh(g, m), cast, receive); group.add(o); return o; };

  // ---------- обшивка: сетка станций × углов с вырезом под люк ----------
  {
    const xs = new Set(); for (let i = 0; i <= 22; i++) xs.add(J.nose + J.noseLen * 1.05 * Math.pow(i / 22, 1.7)); for (let x = J.nose + J.noseLen * 1.05 + 1.2; x < J.tail - J.tailLen; x += 1.6) if (Math.abs(x) > hx + 0.3) xs.add(x);
    for (let i = 0; i <= 18; i++) xs.add(J.tail - J.tailLen * (1 - i / 18)); xs.add(-hx); xs.add(hx);
    const X = [...xs].sort((a, b) => a - b), as = new Set(); for (let i = 0; i <= 64; i++) { const a = (i / 64) * TAU; if (Math.abs(a - a0) > 0.04 && Math.abs(a - a1) > 0.04) as.add(a); } as.add(a0); as.add(a1);
    const A = [...as].sort((a, b) => a - b), na = A.length, pos = [], nor = [], idx = [];
    X.forEach((x, i) => A.forEach((a, j) => {
      const p = skin(x, a), e = 0.02, dr = (station(x + e).r - station(x - e).r) / (2 * e), dc = (station(x + e).cy - station(x - e).cy) / (2 * e), n = V(-clamp(dr + dc * Math.cos(a), -6, 6), Math.cos(a), Math.sin(a)).normalize();
      pos.push(p.x, p.y, p.z); nor.push(n.x, n.y, n.z);
      if (i < X.length - 1 && j < na - 1) { const inHatch = x >= -hx - 1e-6 && X[i + 1] <= hx + 1e-6 && a >= a0 - 1e-6 && A[j + 1] <= a1 + 1e-6; if (!inHatch) { const q = i * na + j, r = q + na; idx.push(q, q + 1, r, q + 1, r + 1, r); } }
    }));
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); g.setIndex(idx);
    add(g, white);
  }
  // ---------- трюм: пол с роликами, стенки, потолок со светом ----------
  const IN = -0.16, floorY = hatch.y0, yTop = hatch.y1 + 0.06, hold = new THREE.Group(); group.add(hold);
  const liner = std(0xd9d5cc, 0.7, 0, { side: THREE.DoubleSide, emissive: 0x6b5b42, emissiveIntensity: 0.35 }), ai0 = Math.acos((yTop - J.cy) / (J.R + IN)), ai1 = Math.acos((floorY - J.cy) / (J.R + IN)), zF = (J.R + IN) * Math.sin(ai1), zT = (J.R + IN) * Math.sin(ai0), L0 = -6, L1 = 8;
  const hadd = (g, m, cast = false) => { const o = sh(new THREE.Mesh(g, m), cast, true); hold.add(o); return o; };
  hadd(patch(L0, L1, TAU - ai1, TAU - ai0, IN, 14, 8, true), liner); hadd(patch(L0, -hx - 0.02, ai0, ai1, IN, 6, 8, true), liner); hadd(patch(hx + 0.02, L1, ai0, ai1, IN, 6, 8, true), liner);
  for (let x = L0 + 0.5; x < L1; x += 1.0) hadd(new RoundedBoxGeometry(0.07, yTop - floorY, 0.05, 1, 0.01), grey).position.set(x, (yTop + floorY) / 2, -(J.R + IN) * 0.9 + 0.02);
  hadd(new THREE.BoxGeometry(L1 - L0, 0.05, zF * 2), std(0x6f7782, 0.5, 0.5)).position.set((L0 + L1) / 2, floorY - 0.03, 0);
  hadd(new THREE.BoxGeometry(L1 - L0, 0.04, zT * 2), liner).position.set((L0 + L1) / 2, yTop + 0.02, 0);
  for (const x of [L0, L1]) { const w = hadd(new THREE.PlaneGeometry(zF * 2, yTop - floorY), liner); w.position.set(x, (floorY + yTop) / 2, 0); w.rotation.y = Math.PI / 2; }
  const lampMat = new THREE.MeshBasicMaterial({ color: 0xfff0d0, toneMapped: false });
  for (const x of [-2.6, 0, 2.6]) hadd(new RoundedBoxGeometry(1.5, 0.04, 0.16, 2, 0.015), lampMat).position.set(x, yTop - 0.03, -0.3);
  { const n = 44, r = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.035, 0.035, 0.5, 10).rotateZ(Math.PI / 2), std(0xc9d0d8, 0.3, 0.8), n * 2), m = new THREE.Matrix4(); for (let i = 0; i < n; i++) for (let k = 0; k < 2; k++) r.setMatrixAt(i * 2 + k, m.makeTranslation((k - 0.5) * 1.1, floorY + 0.012, lerp(-zF + 0.1, zF - 0.02, i / (n - 1)))); hold.add(r); }
  const light = new THREE.PointLight(holdLightColor, holdLight, 9, 1.4); light.position.set(0, yTop - 0.35, 0.2); hold.add(light);
  // обвязка проёма
  const frameM = std(0xc9ced6, 0.35, 0.5);
  for (const [x0, x1, b0, b1] of [[-hx, hx, a0, a0], [-hx, hx, a1, a1], [-hx, -hx, a0, a1], [hx, hx, a0, a1]]) {
    const n = 10, pos = [], idx = []; for (let i = 0; i <= n; i++) { const p = skin(lerp(x0, x1, i / n), lerp(b0, b1, i / n), 0.012), q = skin(lerp(x0, x1, i / n), lerp(b0, b1, i / n), IN - 0.02); pos.push(p.x, p.y, p.z, q.x, q.y, q.z); if (i < n) { const k = i * 2; idx.push(k, k + 1, k + 2, k + 1, k + 3, k + 2, k, k + 2, k + 1, k + 1, k + 2, k + 3); } }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); add(g, frameM, false, false);
  }
  add(seam(rectPath(-hx - 0.05, hx + 0.05, a0 - 0.018, a1 + 0.018), 0.1, 0.01), frameM, false);
  { const g = add(new THREE.BoxGeometry(hatch.w, 0.05, 0.24), std(0x8b939e, 0.4, 0.7)); const p = skin(0, a1, -0.06); g.position.set(0, floorY - 0.03, p.z); }

  // ---------- дверь люка: петля по верхней кромке ----------
  const hinge = skin(0, a0, 0.02), doorG = new THREE.Group(); doorG.position.copy(hinge); group.add(doorG);
  {
    const o = patch(-hx + 0.015, hx - 0.015, a0 + 0.004, a1 - 0.006, 0.014, 6, 10), i = patch(-hx + 0.05, hx - 0.05, a0 + 0.012, a1 - 0.014, -0.1, 6, 10, true);
    for (const [g, m] of [[o, white], [i, std(0xb7bec8, 0.5, 0.35)]]) { g.translate(-hinge.x, -hinge.y, -hinge.z); doorG.add(sh(new THREE.Mesh(g, m))); }
    const rim = (x0, x1, b0, b1) => { const n = 10, pos = [], idx = []; for (let k = 0; k <= n; k++) { const p = skin(lerp(x0, x1, k / n), lerp(b0, b1, k / n), 0.014).sub(hinge), q = skin(lerp(x0, x1, k / n) * 0.975, lerp(b0, b1, k / n), -0.1).sub(hinge); pos.push(p.x, p.y, p.z, q.x, q.y, q.z); if (k < n) { const s = k * 2; idx.push(s, s + 1, s + 2, s + 1, s + 3, s + 2, s, s + 2, s + 1, s + 1, s + 2, s + 3); } } const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); doorG.add(sh(new THREE.Mesh(g, grey))); };
    rim(-hx + 0.015, hx - 0.015, a1 - 0.006, a1 - 0.006); rim(-hx + 0.015, -hx + 0.015, a0, a1); rim(hx - 0.015, hx - 0.015, a0, a1);
    for (const x of [-hx * 0.62, 0, hx * 0.62]) { const g = patch(x - 0.045, x + 0.045, a0 + 0.03, a1 - 0.03, -0.15, 1, 8, true); g.translate(-hinge.x, -hinge.y, -hinge.z); doorG.add(new THREE.Mesh(g, grey)); }
  }
  const struts = [-1, 1].map((s) => { const a = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.028, 1, 10), std(0xdfe5ec, 0.2, 0.9)), b = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.042, 1, 10), dark); group.add(a, b); return { s, a, b }; });
  const Y = V(0, 1, 0), between = (m, p, q) => { m.position.copy(p).lerp(q, 0.5); m.scale.y = p.distanceTo(q); m.quaternion.setFromUnitVectors(Y, q.clone().sub(p).normalize()); };
  const aMid = lerp(a0, a1, 0.42), doorMid = skin(0, aMid, -0.1).sub(hinge), frameMid = skin(0, lerp(a0, a1, 0.5), -0.08);
  function door(k) {
    doorG.rotation.x = -openAngle * k; doorG.updateMatrix();
    for (const { s, a, b } of struts) { const p = frameMid.clone().setX(s * (hx - 0.05)), q = doorMid.clone().setX(s * (hx - 0.1)).applyMatrix4(doorG.matrix); a.visible = b.visible = p.distanceTo(q) > 0.25; if (a.visible) { between(a, p, q); between(b, p, p.clone().lerp(q, 0.5)); } }
  }
  const tip0 = skin(0, a1, 0).sub(hinge);
  /** Нижняя кромка двери в координатах самолёта при раскрытии k. */
  const lip = (k) => tip0.clone().applyAxisAngle(V(1, 0, 0), -openAngle * k).add(hinge);
  door(1);

  // ---------- окна, двери, швы, кабина ----------
  {
    const aW = angleAt(5.55), xsW = []; for (let x = -6.6; x < 27; x += 0.62) if (Math.abs(x + 4.6) > 0.95 && Math.abs(x - 6.2) > 0.95 && Math.abs(x - 22.4) > 0.95) xsW.push(x);
    const sg = new THREE.Shape(), rr = (s, w, h, r) => { s.moveTo(-w / 2 + r, -h / 2); s.lineTo(w / 2 - r, -h / 2); s.absarc(w / 2 - r, -h / 2 + r, r, -Math.PI / 2, 0); s.lineTo(w / 2, h / 2 - r); s.absarc(w / 2 - r, h / 2 - r, r, 0, Math.PI / 2); s.lineTo(-w / 2 + r, h / 2); s.absarc(-w / 2 + r, h / 2 - r, r, Math.PI / 2, Math.PI); s.lineTo(-w / 2, -h / 2 + r); s.absarc(-w / 2 + r, -h / 2 + r, r, Math.PI, Math.PI * 1.5); return s; };
    const im = new THREE.InstancedMesh(new THREE.ShapeGeometry(rr(sg, 0.25, 0.36, 0.11), 5), glass, xsW.length * 2), fr = new THREE.InstancedMesh(new THREE.ShapeGeometry(rr(new THREE.Shape(), 0.33, 0.44, 0.15), 5), std(0xd3d8de, 0.45), xsW.length * 2), m = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(0, 0, 0, 'YXZ'), one = V(1, 1, 1);
    xsW.forEach((x, i) => { [1, -1].forEach((s, k) => { const p = skin(x, s * aW, 0.012), pf = skin(x, s * aW, 0.006); q.setFromEuler(e.set(-(Math.PI / 2 - aW), s > 0 ? 0 : Math.PI, 0)); im.setMatrixAt(i * 2 + k, m.compose(p, q, one)); fr.setMatrixAt(i * 2 + k, m.compose(pf, q, one)); }); });
    group.add(fr, im);
    const parts = []; for (const x of [-4.6, 6.2, 22.4]) parts.push(seam(rectPath(x - 0.52, x + 0.52, angleAt(6.35), angleAt(4.35)), 0.035));
    for (const x of [-9, -2.6, 3.4, 9.5, 16, 24]) parts.push(seam(Array.from({ length: 129 }, (_, i) => [x, (i / 128) * TAU]).filter(([xx, a]) => !(Math.abs(xx) < hx + 0.1 && a > a0 && a < a1)), 0.014, 0.008));
    for (const a of [angleAt(4.62), TAU - angleAt(4.62)]) parts.push(seam(Array.from({ length: 24 }, (_, i) => [lerp(-9, -hx - 0.2, i / 23), a]), 0.014, 0.008), seam(Array.from({ length: 40 }, (_, i) => [lerp(hx + 0.2, 26, i / 39), a]), 0.014, 0.008));
    add(mergeGeometries(parts), lineM, false);
    const cock = []; for (const s of [1, -1]) for (const [x0, x1, b0, b1] of [[-11.95, -11.15, 0.1, 0.62], [-11.85, -10.95, 0.68, 1.08], [-11.0, -10.1, 0.78, 1.14]]) cock.push(s > 0 ? patch(x0, x1, b0, b1, 0.012, 4, 6) : patch(x0, x1, TAU - b1, TAU - b0, 0.012, 4, 6));
    add(mergeGeometries(cock), glass, false);
  }
  if (detail) {
    // ---------- крылья, двигатели, хвост, шасси ----------
    for (const s of [1, -1]) {
      add(wing([[2.2, 7.0, 9.2, 3.35, 0.14], [3.2, 7.9, 8.4, 3.45, 0.13], [9.5, 11.9, 5.6, 4.0, 0.115], [18, 17.2, 3.6, 4.75, 0.105], [26, 22.2, 1.9, 5.5, 0.1], [27, 23.4, 0.9, 6.3, 0.09]].map(([z, x, c, y, t]) => ({ p: V(x, y, s * z), chord: c, thick: t })), V(0, s, 0)), white);
      add(wing([[0.6, 34.6, 4.6, 6.6, 0.1], [9.2, 40.4, 1.8, 7.4, 0.09]].map(([z, x, c, y, t]) => ({ p: V(x, y, s * z), chord: c, thick: t })), V(0, s, 0)), white);
      const e = new THREE.Group(); e.position.set(5.9, 2.28, s * 8.6); group.add(e);
      const prof = [[0.0, 1.16], [0.02, 1.27], [0.16, 1.42], [0.7, 1.53], [1.8, 1.54], [3.0, 1.36], [3.9, 1.12], [3.92, 1.04]].map(([x, r]) => new THREE.Vector2(r, x)), inner = [[3.92, 1.04], [2.5, 1.14], [0.9, 1.15], [0.2, 1.1], [0.0, 1.16]].map(([x, r]) => new THREE.Vector2(r, x));
      const eadd = (g, m) => { const o = sh(new THREE.Mesh(g, m)); e.add(o); return o; };
      eadd(new THREE.LatheGeometry(prof, 48).rotateZ(-Math.PI / 2), white); eadd(new THREE.LatheGeometry(inner, 48).rotateZ(-Math.PI / 2), std(0x39414d, 0.45, 0.5, { side: THREE.DoubleSide }));
      eadd(new THREE.TorusGeometry(1.215, 0.062, 12, 56).rotateY(Math.PI / 2), std(0xdfe4ea, 0.18, 1)); eadd(new THREE.CircleGeometry(1.14, 40).rotateY(-Math.PI / 2), dark).position.x = 0.86;
      const fan = new THREE.Group(); fan.position.x = 0.74; e.add(fan); fans.push(fan); { const im = new THREE.InstancedMesh(new THREE.BoxGeometry(0.03, 0.86, 0.17), std(0x7c8794, 0.3, 0.8), 22), m = new THREE.Matrix4(), q = new THREE.Quaternion(), q2 = new THREE.Quaternion().setFromAxisAngle(V(0, 1, 0), 0.7); for (let i = 0; i < 22; i++) { const a = (i / 22) * TAU; q.setFromAxisAngle(V(1, 0, 0), a).multiply(q2); im.setMatrixAt(i, m.compose(V(0, Math.cos(a) * 0.68, Math.sin(a) * 0.68), q, V(1, 1, 1))); } fan.add(im); }
      eadd(new THREE.ConeGeometry(0.3, 0.55, 28).rotateZ(Math.PI / 2), std(0xdfe4ea, 0.3, 0.4)).position.x = 0.52; eadd(new THREE.ConeGeometry(0.62, 1.7, 28).rotateZ(-Math.PI / 2), grey).position.x = 4.2;
      const py = sh(new THREE.Mesh(new RoundedBoxGeometry(4.4, 0.9, 0.3, 3, 0.14), white)); py.position.set(8.3, 3.72, s * 8.6); py.rotation.z = 0.06; group.add(py);
      // основная стойка
      const leg = (x, z, n, r) => { const st = sh(new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.14, 2.3, 14), grey)); st.position.set(x, 1.75, z); group.add(st); for (let i = 0; i < n; i++) for (const k of [-0.34, 0.34]) { const w = sh(new THREE.Mesh(new THREE.CylinderGeometry(r, r, 0.36, 26).rotateX(Math.PI / 2), rubber)); w.position.set(x + (i - (n - 1) / 2) * 1.35, r, z + k); const h = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.5, r * 0.5, 0.38, 18).rotateX(Math.PI / 2), grey); h.position.copy(w.position); group.add(w, h); } };
      leg(14.2, s * 3.7, 2, 0.6); if (s > 0) leg(-8.6, 0, 1, 0.48);
    }
    add(wing([[7.15, 30.8, 8.2, 0.11], [8.6, 33.0, 6.4, 0.1], [14.6, 38.6, 2.9, 0.09]].map(([y, x, c, t]) => ({ p: V(x, y, 0), chord: c, thick: t })), V(0, 0, -1)), white);
    const belly = add(new THREE.CapsuleGeometry(2.0, 9, 8, 24).rotateZ(Math.PI / 2), white); belly.scale.set(1, 0.72, 1.25); belly.position.set(12.2, 3.15, 0);
  }
  return { group, door, lip, fans, lamp: light, lampMat, floorY, hatch, hx, liner };
}

// =====================================================================================
//  Перрон, небо, дальний план
// =====================================================================================
function canvasTex(w, h, draw, repeat = true) { const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; return t; }

/** Небо-купол: stops — [[0 (зенит) .. 1 (горизонт)], цвет]; glow — { dir, color, size, power } — зарево солнца. */
export function makeSky({ stops, glow = null, radius = 260 }) {
  const cols = stops.map(([k, c]) => [k, new THREE.Color(c)]), g = new THREE.SphereGeometry(radius, 48, 32), p = g.attributes.position, col = new Float32Array(p.count * 3), v = new THREE.Vector3(), c = new THREE.Color(), gc = glow ? new THREE.Color(glow.color) : null, gd = glow ? glow.dir.clone().normalize() : null;
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i).normalize(); const k = clamp(1 - v.y * 1.25); let j = 0; while (j < cols.length - 2 && k > cols[j + 1][0]) j++;
    c.copy(cols[j][1]).lerp(cols[j + 1][1], clamp((k - cols[j][0]) / (cols[j + 1][0] - cols[j][0])));
    if (glow) c.lerp(gc, glow.power * Math.pow(clamp(v.dot(gd)), glow.size));
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
  }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  return new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide, fog: false, toneMapped: false, depthWrite: false, dithering: true }));
}

/** Отражения под это небо (PMREM): небо + светлая/тёмная земля. */
export function skyEnvironment(renderer, sky, groundColor) {
  const s = new THREE.Scene(); s.add(sky.clone()); const g = new THREE.Mesh(new THREE.CircleGeometry(250, 32), new THREE.MeshBasicMaterial({ color: groundColor, toneMapped: false })); g.rotation.x = -Math.PI / 2; g.position.y = -4; s.add(g);
  return new THREE.PMREMGenerator(renderer).fromScene(s, 0.03).texture;
}

/** Бетонный перрон: плиты, швы, дорожная разметка (повтор 15 × 15 м). tint — оттенок. */
export function makeApron({ tint = 0xffffff, size = 300, roughness = 0.8 } = {}) {
  const t = canvasTex(1024, 1024, (g, W) => {
    const r = mulberry32(77); g.fillStyle = '#9c9a97'; g.fillRect(0, 0, W, W);
    for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) { const v = 148 + Math.floor(r() * 16); g.fillStyle = `rgb(${v},${v - 2},${v - 5})`; g.fillRect((i * W) / 3, (j * W) / 3, W / 3, W / 3); }
    for (let i = 0; i < 9000; i++) { g.fillStyle = r() < 0.5 ? 'rgba(255,255,255,0.05)' : 'rgba(40,38,36,0.06)'; g.fillRect(r() * W, r() * W, 1 + r() * 3, 1 + r() * 3); }
    for (let i = 0; i < 9; i++) { const x = r() * W, y = r() * W, q = 30 + r() * 90, gr = g.createRadialGradient(x, y, 0, x, y, q); gr.addColorStop(0, 'rgba(50,46,42,0.13)'); gr.addColorStop(1, 'rgba(50,46,42,0)'); g.fillStyle = gr; g.fillRect(0, 0, W, W); }
    g.fillStyle = '#6f6c69'; for (let i = 0; i < 3; i++) { g.fillRect((i * W) / 3 - 2, 0, 5, W); g.fillRect(0, (i * W) / 3 - 2, W, 5); }
  });
  t.repeat.set(size / 15, size / 15);
  const m = new THREE.Mesh(new THREE.PlaneGeometry(size, size), new THREE.MeshLambertMaterial({ map: t, color: tint, dithering: true })); m.rotation.x = -Math.PI / 2; m.receiveShadow = true;
  return m;
}
/** Полоса разметки на земле a → b шириной w. */
export function groundLine(a, b, w, color) { const d = b.clone().sub(a), m = new THREE.Mesh(new THREE.PlaneGeometry(d.length(), w), new THREE.MeshStandardMaterial({ color, roughness: 0.75, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 })); m.position.copy(a).lerp(b, 0.5); m.position.y = 0.006; m.rotation.set(-Math.PI / 2, 0, Math.atan2(-d.z, d.x)); m.receiveShadow = true; return m; }

/** Дальний план: вокзал с окнами, диспетчерская башня, хвосты других самолётов. lit — насколько горят окна. */
export function makeSkyline({ body = 0xcfd6de, glassColor = 0x86a9c9, lit = 0, litColor = 0xffc98a, seed = 5, tower = true } = {}) {
  const g = new THREE.Group(), r = mulberry32(seed), b = std(body, 0.8), roof = std(new THREE.Color(body).multiplyScalar(0.75), 0.8), win = canvasTex(512, 64, (c, W, H) => { c.fillStyle = '#' + new THREE.Color(glassColor).getHexString(); c.fillRect(0, 0, W, H); for (let i = 0; i < 32; i++) { if (r() < lit) { c.fillStyle = `#${new THREE.Color(litColor).getHexString()}`; c.globalAlpha = 0.55 + 0.45 * r(); c.fillRect(i * 16, 0, 16, H); c.globalAlpha = 1; } c.fillStyle = 'rgba(40,50,64,0.55)'; c.fillRect(i * 16, 0, 2, H); } });
  const box = (w, h, d, m, x, y, z) => { const o = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); o.position.set(x, y, z); g.add(o); return o; };
  const hall = (x, z, w, h) => { box(w, h, 14, b, x, h / 2, z); box(w + 2, 0.7, 16, roof, x, h + 0.3, z); const t = win.clone(); t.repeat.set(w / 30, 1); const p = new THREE.Mesh(new THREE.PlaneGeometry(w - 2, h * 0.5), new THREE.MeshBasicMaterial({ map: t })); p.position.set(x, h * 0.55, z + 7.1); g.add(p); };
  hall(-10, 0, 70, 9); hall(58, -6, 56, 12); hall(-74, -4, 50, 7.5);
  if (!tower) return g;
  const tw = new THREE.Mesh(new THREE.CylinderGeometry(1.7, 2.4, 24, 20), b); tw.position.set(30, 12, -4); const cab = new THREE.Mesh(new THREE.CylinderGeometry(4.4, 3.1, 3.4, 20), new THREE.MeshBasicMaterial({ color: lit > 0.2 ? litColor : glassColor })); cab.position.set(30, 25.4, -4); const cap = new THREE.Mesh(new THREE.CylinderGeometry(4.7, 4.7, 0.8, 20), roof); cap.position.set(30, 27.4, -4); g.add(tw, cab, cap);
  return g;
}
