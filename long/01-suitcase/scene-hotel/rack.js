// Стеллаж-«гостиница»: две стены ячеек вдоль узкого прохода, рельс крана, лифт с платформой. Всё — инстансы коробок.
// Опора ячейки — три поперечные рейки; между ними проходят вилы крана, поэтому ничего ни сквозь что не проходит.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { RACK, cellX, cellY, cellZ, LENGTH, TOP, withCells } from './cells.js';
import { std, shared, makeGlow } from 'shared/props.js';
import { mulberry32, clamp } from 'kit/util.js';
import { bagLook } from './bags.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

/** Сборщик инстансов коробок одного материала: add(размеры, центр). */
export class Boxes {
  constructor(material, { cast = false, receive = true, geo = null } = {}) { this.list = []; this.material = material; this.cast = cast; this.receive = receive; this.geo = geo; }
  add(w, h, d, x, y, z) { this.list.push([w, h, d, x, y, z]); return this; }
  build(parent) {
    const im = new THREE.InstancedMesh(this.geo ?? new THREE.BoxGeometry(1, 1, 1), this.material, Math.max(1, this.list.length)), m = new THREE.Matrix4();
    this.list.forEach(([w, h, d, x, y, z], i) => { m.makeScale(w, h, d).setPosition(x, y, z); im.setMatrixAt(i, m); });
    im.count = this.list.length; im.castShadow = this.cast; im.receiveShadow = this.receive; im.frustumCulled = false;
    parent.add(im); return im;
  }
}

export const LOOKS = {
  post: 0x4a5f86, beam: 0x9aa8bd, rail: 0x6f7c91, plate: 0x6b778c, back: 0x8d94a4, steel: 0x7d8aa0,
};

/** Чем заняты ячейки: [сторона][индекс] → { look, matrix } | null. Детерминированно от seed. */
export function fillCells({ seed = 77, empty = [], rate = 0.94 } = {}) {
  const rng = mulberry32(seed), out = [[], []], q = new THREE.Quaternion(), Y = V(0, 1, 0), s = V(1, 1, 1);
  const isEmpty = (side, c, l) => empty.some((e) => e[0] === side && e[1] === c && e[2] === l);
  for (let side = 0; side < 2; side++) for (let l = 0; l < RACK.levels; l++) for (let c = 0; c < RACK.cols; c++) {
    const look = bagLook(rng), flip = rng() < 0.5, yaw = rng.range(-0.05, 0.05), dx = rng.range(-0.03, 0.03), here = rng() < rate;
    look.yaw = yaw + (flip ? Math.PI : 0);
    out[side].push(!here || isEmpty(side, c, l) ? null : { look, side, c, l, matrix: new THREE.Matrix4().compose(V(cellX(c) + dx, cellY(l), cellZ(side)), q.setFromAxisAngle(Y, look.yaw).clone(), s.clone().setScalar(look.scale)) });
  }
  return out;
}

export function buildRack(U) {
  const group = new THREE.Group(), sides = [new THREE.Group(), new THREE.Group()];
  group.add(...sides);
  const matte = (c) => withCells(new THREE.MeshLambertMaterial({ color: new THREE.Color(c).multiplyScalar(1.12) }), U);
  const M = {
    post: withCells(std(LOOKS.post, 0.5, 0.0), U), beam: withCells(std(LOOKS.beam, 0.45, 0.0), U), rail: matte(LOOKS.rail), plate: matte(LOOKS.plate), back: matte(LOOKS.back),      // матовые — дешёвый материал без отражений
    steel: withCells(std(LOOKS.steel, 0.4, 0.2), U),
  };
  const { cols, levels, cw, ch, face, depth } = RACK, lampMeshes = [];
  for (let side = 0; side < 2; side++) {
    const sg = side ? 1 : -1, g = sides[side], zF = sg * face, zB = sg * (face + depth), zC = sg * (face + depth / 2);
    const post = new Boxes(M.post), beam = new Boxes(M.beam), rail = new Boxes(M.rail), plate = new Boxes(M.plate), back = new Boxes(M.back);
    for (let c = 0; c <= cols; c++) { post.add(0.055, TOP + 0.1, 0.07, c * cw, (TOP + 0.1) / 2, zF + sg * 0.035); post.add(0.055, TOP, 0.05, c * cw, TOP / 2, zB); }
    // боковые стенки между ячейками — по столбцам, сплошные (иначе соседний свет просвечивал бы насквозь)
    for (let c = 0; c <= cols; c++) plate.add(0.012, TOP - 0.3, depth - 0.08, c * cw, (TOP - 0.3) / 2 + 0.3, zC + sg * 0.02);
    for (let l = 0; l <= levels; l++) {
      const y = cellY(l);
      beam.add(LENGTH + 0.04, 0.062, 0.05, LENGTH / 2, y - 0.09, zF + sg * 0.03);
      plate.add(LENGTH, 0.01, depth, LENGTH / 2, y - 0.056, zC);
      if (l < levels) for (let c = 0; c < cols; c++) for (const dx of [-0.3, 0, 0.3]) rail.add(0.07, 0.05, depth - 0.06, cellX(c) + dx, y - 0.0255, zC);
    }
    back.add(LENGTH, TOP - 0.3, 0.02, LENGTH / 2, (TOP - 0.3) / 2 + 0.3, zB + sg * 0.03);
    [beam, post, rail, plate, back].forEach((b, i) => { b.build(g).renderOrder = i < 2 ? -4 : i; });      // порядок от ближнего к дальнему — экономит пиксели
    // лампочки ячеек: маленькая полоска под потолком; её цвет = свет ячейки
    const lamps = new THREE.InstancedMesh(new THREE.BoxGeometry(0.2, 0.014, 0.035), new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false }), cols * levels);
    const m = new THREE.Matrix4(), white = new THREE.Color(1, 1, 1);
    for (let l = 0; l < levels; l++) for (let c = 0; c < cols; c++) { lamps.setMatrixAt(l * cols + c, m.makeTranslation(cellX(c), cellY(l) + ch - 0.145, sg * (face + 0.13))); lamps.setColorAt(l * cols + c, white); }
    lamps.frustumCulled = false; g.add(lamps); lampMeshes.push(lamps);
  }
  // рельс крана на полу и направляющая наверху
  const steel = new Boxes(M.steel, { cast: false });
  steel.add(LENGTH + 9, 0.08, 0.09, LENGTH / 2 - 1.5, 0.04, 0); steel.add(LENGTH + 9, 0.02, 0.3, LENGTH / 2 - 1.5, 0.01, 0);
  steel.add(LENGTH + 9, 0.1, 0.12, LENGTH / 2 - 1.5, TOP + 0.55, 0);
  for (let c = 0; c <= cols; c += 5) steel.add(0.08, 0.08, face + depth + 0.06, c * cw, TOP + 0.66, -(face + depth) / 2 + 0.03);
  steel.build(group);
  // мягкие ореолы у лампочек дальней стены — от них стеллаж издали похож на ночной фасад с окнами
  const hp = new Float32Array(cols * levels * 3); for (let l = 0; l < levels; l++) for (let c = 0; c < cols; c++) hp.set([cellX(c), cellY(l) + ch - 0.16, -face + 0.06], (l * cols + c) * 3);
  const hg = new THREE.BufferGeometry(); hg.setAttribute('position', new THREE.BufferAttribute(hp, 3)); hg.setAttribute('color', new THREE.BufferAttribute(new Float32Array(cols * levels * 3), 3));
  const halo = new THREE.Points(hg, new THREE.PointsMaterial({ map: shared().tex.glow, size: 1.15, sizeAttenuation: true, vertexColors: true, transparent: true, opacity: 0.2, blending: THREE.AdditiveBlending, depthWrite: false })); halo.frustumCulled = false; group.add(halo);
  return { group, sides, lampMeshes, mats: M, halo };
}

/** Лифт: шахта из стоек и платформа с роликами (между роликами проходят вилы крана). */
export function buildLift(U) {
  const g = new THREE.Group(), { mat } = shared(), x = RACK.lift.x, z = cellZ(0), top = TOP + 0.4;
  const frame = withCells(std(0x42557a, 0.5, 0.1), U), beam = withCells(std(0x8fa0ba, 0.45), U);
  const post = new Boxes(frame), br = new Boxes(beam);
  const hx = 0.6, hz = RACK.depth / 2 + 0.02;
  // мачта лифта — только сзади: спереди чемодан ничто не заслоняет, а перекладины показывают скорость подъёма
  for (const sx of [-1, 1]) post.add(0.09, top, 0.11, x + sx * hx * 0.82, top / 2, z - hz - 0.06);
  for (let y = 1.3; y < top; y += 0.64) br.add(0.92, 0.045, 0.05, x, y, z - hz - 0.06);
  post.build(g); br.build(g);
  const platform = new THREE.Group(); platform.position.set(x, 0, z); g.add(platform);
  const deck = withCells(std(0x2c3a54, 0.5, 0.2), U), rollM = withCells(std(0xc3ccd8, 0.35, 0.3), U), teal = withCells(std(0x1c8fa8, 0.45), U);
  const addBox = (w, h, d, m, px, py, pz, r = 0.012) => { const b = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 2, r), m); b.position.set(px, py, pz); b.castShadow = b.receiveShadow = true; platform.add(b); return b; };
  addBox(1.03, 0.07, 0.68, deck, 0, -0.1, 0);
  addBox(0.03, 0.13, 0.62, teal, -0.525, -0.11, 0); addBox(0.03, 0.13, 0.62, teal, 0.525, -0.11, 0);
  addBox(0.9, 0.16, 0.03, teal, 0, 0.0, -0.345);                       // задний бортик
  for (const sx of [-1, 1]) addBox(0.13, 0.5, 0.1, teal, sx * hx * 0.82, 0.06, -hz - 0.02);      // ползуны на мачте
  const rollers = [];
  for (const rx of [-0.45, -0.3, 0, 0.3, 0.45]) { const r = new THREE.Mesh(new THREE.CylinderGeometry(0.026, 0.026, 0.6, 14).rotateX(Math.PI / 2), rollM); r.position.set(rx, -0.026, 0); r.castShadow = r.receiveShadow = true; platform.add(r); rollers.push(r); }
  const glow = makeGlow(0xffdca0, 0.9, 0.35); glow.position.set(0, -0.3, 0.1); platform.add(glow);
  const strip = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.016, 0.02), new THREE.MeshBasicMaterial({ color: 0xffe9bd, toneMapped: false })); strip.position.set(0, -0.145, 0.33); platform.add(strip);
  void mat; void clamp;
  return { group: g, platform, rollers };
}
