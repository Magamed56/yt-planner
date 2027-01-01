// Конвейеры: ленты с бортами и опорами вдоль произвольного пути + большой зал из десятков линий с сумками.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { sweep, straightFrames, frameAt, makeFrames } from 'kit/sweep.js';
import { mulberry32 } from 'kit/util.js';
import { shared, COLORS } from './props.js';
import { hallFloorTexture } from './textures.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

/** Набор лент, собранный в несколько мешей: полотно (бегущая текстура), сталь бортов, тёмный низ, опоры. */
export class LaneSet {
  constructor({ shadows = true } = {}) {
    const { tex, mat } = shared();
    this.shadows = shadows;
    this.parts = { belt: [], steel: [], dark: [], hazard: [] };
    this.legs = [];
    this.rollers = [];
    this.rollerTex = null;
    this.beltTex = tex.belt.clone();
    this.hazardTex = tex.hazard.clone();
    this.mats = {
      belt: new THREE.MeshStandardMaterial({ map: this.beltTex, roughness: 0.62, metalness: 0.0 }),
      steel: new THREE.MeshStandardMaterial({ color: COLORS.steel, roughness: 0.34, metalness: 0.8, side: THREE.DoubleSide }),
      dark: new THREE.MeshStandardMaterial({ color: 0x232a36, roughness: 0.7, metalness: 0.3, side: THREE.DoubleSide }),
      hazard: new THREE.MeshStandardMaterial({ map: this.hazardTex, roughness: 0.5, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2 }),
      leg: mat.steelDark,
    };
    this.group = new THREE.Group();
  }

  /**
   * Добавить ленту вдоль frames. width — ширина полотна; guard — высота борта; left/right — рисовать ли борт;
   * legs: { floorY, every } — опоры до пола; hazard: [[s0, s1], ...] — участки с жёлто-чёрной разметкой на бортах.
   */
  add(frames, { width = 1.0, guard = 0.13, lip = 0.05, skirt = 0.16, left = true, right = true, legs = null, hazard = null } = {}) {
    const w = width / 2;
    this.parts.belt.push(sweep(frames, [[-w, 0], [w, 0]]));
    if (left) this.parts.steel.push(sweep(frames, [[-w - lip, -skirt], [-w - lip, guard], [-w, guard], [-w, 0]]));
    else this.parts.steel.push(sweep(frames, [[-w - lip, -skirt], [-w - lip, 0.004], [-w, 0.004]]));
    if (right) this.parts.steel.push(sweep(frames, [[w, 0], [w, guard], [w + lip, guard], [w + lip, -skirt]]));
    else this.parts.steel.push(sweep(frames, [[w, 0.004], [w + lip, 0.004], [w + lip, -skirt]]));
    this.parts.dark.push(sweep(frames, [[w + lip, -skirt], [-w - lip, -skirt]]));
    if (hazard) for (const [s0, s1] of hazard) {
      const fr = frames.filter((f) => f.s >= s0 && f.s <= s1);
      if (fr.length < 2) continue;
      if (left) this.parts.hazard.push(sweep(fr, [[-w + 0.003, guard - 0.012], [-w + 0.003, 0.012]], { uScale: 0.4 }), sweep(fr, [[-w - lip - 0.003, 0.012], [-w - lip - 0.003, guard - 0.012]], { uScale: 0.4 }));
      if (right) this.parts.hazard.push(sweep(fr, [[w - 0.003, 0.012], [w - 0.003, guard - 0.012]], { uScale: 0.4 }), sweep(fr, [[w + lip + 0.003, guard - 0.012], [w + lip + 0.003, 0.012]], { uScale: 0.4 }));
    }
    if (legs) {
      const every = legs.every ?? 3, L = frames[frames.length - 1].s, f = {};
      for (let s = (legs.start ?? every / 2); s < L; s += every) {
        frameAt(frames, s, f);
        const top = f.p.y - skirt, h = top - legs.floorY;
        if (h < 0.15) continue;
        const side = V(f.r.x, 0, f.r.z).normalize(), yaw = Math.atan2(-f.t.z, f.t.x);
        for (const k of [-1, 1]) this.legs.push({ p: V(f.p.x, legs.floorY + h / 2, f.p.z).addScaledVector(side, k * (w + lip - 0.05)), s: V(0.08, h, 0.08), yaw });
        this.legs.push({ p: V(f.p.x, top - 0.05, f.p.z), s: V(0.07, 0.07, width + 2 * lip), yaw });
        if (h > 2.2) this.legs.push({ p: V(f.p.x, legs.floorY + h * 0.45, f.p.z), s: V(0.05, 0.05, width + 2 * lip), yaw });
      }
    }
    return this;
  }

  /** Рольганг на участке s0..s1 вдоль frames: ряд крутящихся роликов поперёк ленты. */
  addRollers(frames, s0, s1, { width = 1.0, step = 0.125, r = 0.034 } = {}) {
    const f = {};
    for (let s = s0; s <= s1; s += step) { frameAt(frames, s, f); this.rollers.push({ m: new THREE.Matrix4().makeBasis(f.t, f.u, f.r).setPosition(f.p.clone().addScaledVector(f.u, 0.006)).scale(V(1, 1, width - 0.03)), r }); }
    this.rollerR = r;
    return this;
  }

  build() {
    if (this.rollers.length) {
      const c = document.createElement('canvas'); c.width = 64; c.height = 8;
      const g = c.getContext('2d'); g.fillStyle = '#c3ccd8'; g.fillRect(0, 0, 64, 8); g.fillStyle = '#6c7888'; g.fillRect(0, 0, 14, 8); g.fillStyle = '#e9eff6'; g.fillRect(30, 0, 8, 8);
      this.rollerTex = new THREE.CanvasTexture(c); this.rollerTex.colorSpace = THREE.SRGBColorSpace; this.rollerTex.wrapS = this.rollerTex.wrapT = THREE.RepeatWrapping;
      const im = new THREE.InstancedMesh(new THREE.CylinderGeometry(this.rollerR, this.rollerR, 1, 12).rotateX(Math.PI / 2), new THREE.MeshStandardMaterial({ map: this.rollerTex, roughness: 0.3, metalness: 0.7 }), this.rollers.length);
      this.rollers.forEach((ro, i) => im.setMatrixAt(i, ro.m));
      im.receiveShadow = true; im.castShadow = false;
      this.group.add(im);
    }
    for (const k of ['belt', 'steel', 'dark', 'hazard']) {
      if (!this.parts[k].length) continue;
      const m = new THREE.Mesh(mergeGeometries(this.parts[k]), this.mats[k]);
      m.receiveShadow = true; m.castShadow = this.shadows && k !== 'hazard';
      this.group.add(m);
    }
    if (this.legs.length) {
      const im = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), this.mats.leg, this.legs.length);
      const q = new THREE.Quaternion(), mtx = new THREE.Matrix4(), Y = V(0, 1, 0);
      this.legs.forEach((l, i) => { q.setFromAxisAngle(Y, l.yaw); mtx.compose(l.p, q, l.s); im.setMatrixAt(i, mtx); });
      im.castShadow = this.shadows; im.receiveShadow = true;
      this.group.add(im);
    }
    return this.group;
  }

  /** Сдвинуть рисунок полотна на d метров по ходу ленты. */
  scroll(d) { this.beltTex.offset.x = -(d % 1); if (this.rollerTex) this.rollerTex.offset.x = (d / (2 * Math.PI * this.rollerR)) % 1; }
}

// =====================================================================================
//  БОЛЬШОЙ ЗАЛ: сетка линий на нескольких уровнях, наклонные переходы, колонны, лампы, сумки (инстансинг)
// =====================================================================================
/**
 * levels: [{ y (над полом), axis: 'x' | 'z', spacing, width, skip, offset }]
 * keepOut: [THREE.Box3] — зоны, куда линии и колонны не ставим.
 * Возвращает { group, update(t) }.
 */
export function buildHall({ seed = 1, floorY = 0, cx = 0, cz = 0, sizeX = 100, sizeZ = 100, levels, keepOut = [], speed = 1.6, bagEvery = 5.5, lampY = 9, columnH = 12, ramps = 14, legEvery = 3.2, columns = true, lamps: withLamps = true, spirals = [] } = {}) {
  const rng = mulberry32(seed);
  const group = new THREE.Group();
  const lanes = new LaneSet({ shadows: true });
  const laneList = [];          // { a, b, len, dir, width }
  const blocked = (p, pad = 0.9) => keepOut.some((b) => p.x > b.min.x - pad && p.x < b.max.x + pad && p.y > b.min.y - 0.6 && p.y < b.max.y + 0.6 && p.z > b.min.z - pad && p.z < b.max.z + pad);
  const addLane = (a, b, width, legs = true) => {
    lanes.add(straightFrames(a, b), { width, legs: legs ? { floorY, every: legEvery } : null });
    laneList.push({ a: a.clone(), b: b.clone(), len: a.distanceTo(b), dir: b.clone().sub(a).normalize(), width });
  };
  // линии по уровням: длинные прямые, режем на куски там, где мешают keepOut
  for (const lv of levels) {
    const alongX = lv.axis === 'x';
    const span = alongX ? sizeX : sizeZ, cross = alongX ? sizeZ : sizeX;
    const n = Math.floor(cross / lv.spacing);
    for (let i = 0; i <= n; i++) {
      if (rng() < (lv.skip ?? 0.12)) continue;
      const off = -cross / 2 + i * lv.spacing + rng.range(-0.4, 0.4) + (lv.offset ?? 0);
      const y = floorY + lv.y, flip = rng() < 0.5;
      const at = (u) => (alongX ? V(cx + u, y, cz + off) : V(cx + off, y, cz + u));
      const u0 = -span / 2 + rng.range(0, 6), u1 = span / 2 - rng.range(0, 6);
      let start = null;
      for (let u = u0; u <= u1 + 0.01; u += 1) {       // разбиваем вокруг запретных зон
        const free = !blocked(at(u), lv.width / 2 + 0.6);
        if (free && start === null) start = u;
        if ((!free || u + 1 > u1) && start !== null) {
          const end = free ? u : u - 1;
          if (end - start > 4) { const A = at(start), B = at(end); if (flip) addLane(B, A, lv.width); else addLane(A, B, lv.width); }
          start = null;
        }
      }
    }
  }
  // наклонные переходы между уровнями
  for (let i = 0; i < ramps && levels.length > 1; i++) {
    const k = Math.floor(rng() * (levels.length - 1)), lo = levels[k], hi = levels[k + 1];
    const x = cx + rng.range(-sizeX * 0.42, sizeX * 0.42), z = cz + rng.range(-sizeZ * 0.42, sizeZ * 0.42);
    const run = (hi.y - lo.y) / Math.tan(0.3), ang = Math.floor(rng() * 4) * (Math.PI / 2), up = rng() < 0.5;
    const a = V(x, floorY + lo.y + 0.02, z), b = V(x + Math.cos(ang) * run, floorY + hi.y + 0.02, z + Math.sin(ang) * run);
    if (blocked(a, 1.5) || blocked(b, 1.5) || blocked(a.clone().lerp(b, 0.5), 1.5)) continue;
    if (up) addLane(a, b, 0.9, false); else addLane(b, a, 0.9, false);
  }
  // спиральные спуски: { x, z, r, turns, top, bottom } (высоты над полом)
  const spiralMat = new THREE.MeshStandardMaterial({ color: 0x33415a, roughness: 0.6 });
  for (const sp of spirals) {
    const pts = [], n = Math.round(sp.turns * 40);
    for (let i = 0; i <= n; i++) { const a = (i / n) * sp.turns * Math.PI * 2; pts.push(V(sp.x + sp.r * Math.cos(a), floorY + sp.top + (sp.bottom - sp.top) * (i / n), sp.z + sp.r * Math.sin(a))); }
    const frames = makeFrames(pts);
    lanes.add(frames, { width: 0.95, guard: 0.22 });
    laneList.push({ frames, len: frames[frames.length - 1].s, width: 0.95 });
    const col = new THREE.Mesh(new THREE.CylinderGeometry(0.35, 0.35, sp.top + 0.6, 16), spiralMat); col.position.set(sp.x, floorY + (sp.top + 0.6) / 2, sp.z); col.castShadow = true; group.add(col);
  }
  group.add(lanes.build());

  // пол
  const ftex = hallFloorTexture();
  ftex.repeat.set((sizeX + 80) / 12, (sizeZ + 80) / 12);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(sizeX + 80, sizeZ + 80), new THREE.MeshStandardMaterial({ map: ftex, roughness: 0.55, metalness: 0.1, dithering: true }));
  floor.rotation.x = -Math.PI / 2; floor.position.set(Math.round(cx / 12) * 12, floorY, Math.round(cz / 12) * 12); floor.receiveShadow = true;
  group.add(floor);

  // колонны и лампы по сетке (лампы — над пятнами света на полу: шаг 6 м)
  const cols = [], lamps = [];
  const fx = Math.round(cx / 12) * 12, fz = Math.round(cz / 12) * 12;
  if (columns) for (let x = -sizeX / 2; x <= sizeX / 2; x += 12) for (let z = -sizeZ / 2; z <= sizeZ / 2; z += 12) {
    const p = V(fx + x + 6, floorY + columnH / 2, fz + z + 6);
    if (!keepOut.some((b) => p.x > b.min.x - 1.2 && p.x < b.max.x + 1.2 && p.z > b.min.z - 1.2 && p.z < b.max.z + 1.2)) cols.push(p);
  }
  if (withLamps) for (let x = -sizeX / 2; x <= sizeX / 2; x += 6) for (let z = -sizeZ / 2; z <= sizeZ / 2; z += 6) lamps.push(V(fx + x + 3, floorY + lampY, fz + z + 3));
  const m4 = new THREE.Matrix4();
  const colMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(0.5, columnH, 0.5), new THREE.MeshStandardMaterial({ color: 0x3a4557, roughness: 0.7 }), Math.max(1, cols.length));
  colMesh.count = cols.length;
  cols.forEach((p, i) => colMesh.setMatrixAt(i, m4.makeTranslation(p.x, p.y, p.z)));
  colMesh.castShadow = true; colMesh.receiveShadow = true;
  group.add(colMesh);
  const lampMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1.8, 0.07, 0.16), new THREE.MeshBasicMaterial({ color: 0xfff1d0, toneMapped: false }), Math.max(1, lamps.length));
  lampMesh.count = lamps.length;
  lamps.forEach((p, i) => lampMesh.setMatrixAt(i, m4.makeTranslation(p.x, p.y, p.z)));
  group.add(lampMesh);
  const glows = new THREE.Points(new THREE.BufferGeometry().setFromPoints(lamps), new THREE.PointsMaterial({ map: shared().tex.glow, color: 0xffd9a0, size: 3.2, sizeAttenuation: true, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false }));
  group.add(glows);

  // сумки на линиях
  const bags = [];
  for (const [li, ln] of laneList.entries()) {
    const n = Math.max(1, Math.round((ln.len / bagEvery) * rng.range(0.6, 1.3)));
    for (let k = 0; k < n; k++) {
      bags.push({ li, s0: ((k + rng.range(0.1, 0.9)) / n) * ln.len, caps: rng() < 0.28, L: rng.range(0.5, 0.78), T: rng.range(0.2, 0.36), W: rng.range(0.34, 0.5), yaw: rng.range(-0.25, 0.25) + (rng() < 0.2 ? Math.PI / 2 : 0), color: rng.pick(COLORS.bags) });
    }
  }
  const bagMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.55 });
  const boxes = bags.filter((b) => !b.caps), caps = bags.filter((b) => b.caps);
  const boxMesh = new THREE.InstancedMesh(new RoundedBoxGeometry(1, 1, 1, 3, 0.2), bagMat, Math.max(1, boxes.length));
  const capMesh = new THREE.InstancedMesh(new THREE.CapsuleGeometry(0.5, 0.9, 5, 12).rotateZ(Math.PI / 2), bagMat, Math.max(1, caps.length));
  const col = new THREE.Color();
  boxes.forEach((b, i) => boxMesh.setColorAt(i, col.set(b.color).multiplyScalar(0.8)));
  caps.forEach((b, i) => capMesh.setColorAt(i, col.set(b.color).multiplyScalar(0.8)));
  for (const m of [boxMesh, capMesh]) { m.castShadow = true; m.receiveShadow = true; m.frustumCulled = false; group.add(m); }
  const Y = V(0, 1, 0);
  const laneQ = laneList.map((ln) => { if (ln.frames) return null; const r = ln.dir.clone().cross(Y).normalize(), u = r.clone().cross(ln.dir).normalize(); return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(ln.dir, u, r)); });
  const fr = {}, mb = new THREE.Matrix4();
  const q = new THREE.Quaternion(), qy = new THREE.Quaternion(), p = V(0, 0, 0), sc = V(1, 1, 1);
  const place = (list, mesh, t) => {
    list.forEach((b, i) => {
      const ln = laneList[b.li], s = (b.s0 + speed * t) % ln.len;
      const lift = b.caps ? b.T * 0.55 : b.T / 2;
      if (ln.frames) { frameAt(ln.frames, s, fr); p.copy(fr.p).addScaledVector(fr.u, lift); q.setFromRotationMatrix(mb.makeBasis(fr.t, fr.u, fr.r)).multiply(qy.setFromAxisAngle(Y, b.yaw)); }
      else { p.copy(ln.a).addScaledVector(ln.dir, s); p.y += lift; q.copy(laneQ[b.li]).multiply(qy.setFromAxisAngle(Y, b.yaw)); }
      if (b.caps) sc.set(b.L * 0.55, b.T * 1.1, b.W * 0.9); else sc.set(b.L, b.T, b.W);
      mesh.setMatrixAt(i, m4.compose(p, q, sc));
    });
    mesh.instanceMatrix.needsUpdate = true;
  };
  const update = (t) => { place(boxes, boxMesh, t); place(caps, capMesh, t); lanes.scroll(speed * t); };
  update(0);
  return { group, update, lanes, laneList, counts: { lanes: laneList.length, bags: bags.length } };
}
