// План «Роботы-краны ставят каждый на своё место и помнят, кто где» (robots → count − 0,9).
// Два крана едут навстречу на разной высоте: один ставит красный чемодан, другой — синий. Поставил — под ячейкой вспыхивает
// огонёк («запомнил») и остаётся гореть. Камера поднимается снизу от красного к синему и отъезжает, чтобы видны были оба.
import * as THREE from 'three';
import { makeGlow } from 'shared/props.js';
import { clamp, lerp, smooth, ramp, ease, monotone } from 'kit/util.js';
import { RACK, cellX, cellY, cellZ } from './cells.js';

/** Подъезд: план начинается на ходу, дальше ровно и плавное торможение (доли 0..1). */
export const arrive = (u, a = 0.35) => { const k = clamp(u), v = 2 / (1 + a), q = Math.max(0, k - a); return v * (k - q * q / (2 * (1 - a))); };

export const ROBOTS = {
  cells: [{ c: 32, l: 9 }, { c: 35, l: 13 }],                      // вне колонок, где работают краны общего плана
  looks: [{ kind: 'suitcase', color: 0xc8362c, scale: 1.04, yaw: 0 }, { kind: 'suitcase', color: 0x2f62c4, scale: 1.04, yaw: 0 }],
  from: [[-3.5, -1.0], [3.5, 1.3]],                                 // откуда подъезжают: сдвиг вдоль прохода и по высоте, м
  put: [[0.2, 0.42], [0.5, 0.72]],                                 // когда работают вилы (доли плана)
  mint: [0.3, 1.0, 0.68],
  back: 0.9,                                                       // за сколько секунд до count возвращаемся на общий план
};

export function makeRobots({ TL, cells, STROKE }) {
  const P = ROBOTS, T0 = TL.robots, T1 = T0 + (TL.count - T0) * Math.max(0.5, 1 - P.back / (TL.count - T0)), group = new THREE.Group();
  const at = P.cells.map(({ c, l }) => new THREE.Vector3(cellX(c), cellY(l), cellZ(0))), kOf = (t) => (t - T0) / (T1 - T0);
  const setAt = P.put.map(([a, b]) => lerp(a, b, 0.52));           // чемодан встал на рейки

  // огоньки «занято» у каждой ячейки: маленькие у всех, у наших двух — крупная вспышка
  const { cols, levels, face } = RACK, idx = []; cells[0].forEach((u, i) => { if (u) idx.push(i); });
  const dotM = new THREE.MeshBasicMaterial({ color: new THREE.Color(...P.mint).multiplyScalar(0.55), toneMapped: false }), m4 = new THREE.Matrix4();
  const dots = new THREE.InstancedMesh(new THREE.BoxGeometry(0.07, 0.018, 0.012), dotM, idx.length); idx.forEach((i, n) => dots.setMatrixAt(n, m4.makeTranslation(cellX(i % cols), cellY(Math.floor(i / cols)) - 0.09, -face + 0.002))); dots.frustumCulled = false; group.add(dots); void levels;
  const marks = at.map((p) => {
    const bar = new THREE.Mesh(new THREE.BoxGeometry(1, 0.03, 0.014), new THREE.MeshBasicMaterial({ toneMapped: false })); bar.position.set(p.x, p.y - 0.09, -face + 0.004); group.add(bar);
    const glow = makeGlow(new THREE.Color(...P.mint), 1.6, 0); glow.position.set(p.x, p.y - 0.06, -face + 0.12); group.add(glow); return { bar, glow };
  });

  /** Вспышка «запомнил»: быстро загорелся, ярко подержался, остался гореть слабее. */
  const flash = (i, t) => { const s = t - lerp(T0, T1, setAt[i]), k = kOf(t); return s < 0 ? 0 : Math.max(smooth(0, 0.09, s) * (0.3 + 0.7 * (1 - smooth(0.45, 1.05, s))), smooth(0.83, 0.86, k)); };      // в конце плана оба огонька горят вместе: «помнят, кто где»
  const placed = (i, t) => t >= lerp(T0, T1, setAt[i]);

  function craneState(i, t) {
    const k = kOf(t), [a, b] = P.put[i], p = at[i], [dx, dy] = P.from[i], q = arrive(ramp(-0.05, a, k), 0.45), u = ramp(a, b, k);
    const s = { x: lerp(p.x + dx, p.x, q), y: lerp(p.y + dy, p.y, ease.inOutSine(ramp(-0.12, a, k))), e: -smooth(0, 0.42, u) * (1 - smooth(0.6, 1, u)), h: lerp(0.035, -0.015, smooth(0.44, 0.58, u)) };
    const g = ramp(b + 0.02, b + 0.6, k), go = g * g;               // поставил — поехал за следующим
    if (i === 0) { s.x -= 7.5 * go; s.y -= 2.4 * go; } else s.y += 5.2 * go;
    return { ...s, hold: !placed(i, t), look: P.looks[i], custom: true };
  }

  // камера: снизу навстречу красному → вровень → подъём к синему → отъезд, оба в кадре
  const [A, B] = at, M = A.clone().lerp(B, 0.5), keys = [
    //  k      позиция                              взгляд                              угол
    [-0.05, M.x + 1.1, A.y - 2.6, 7.9,      M.x + 0.2, A.y + 1.05, -0.3,    54],
    [0.09, M.x + 0.75, A.y - 1.9, 6.1,      M.x - 0.1, A.y + 0.95, -0.4,    52],
    [0.22, A.x + 2.05, A.y - 0.1, 2.6,      A.x + 0.25, A.y + 0.3, -0.8,    48],
    [0.36, A.x + 1.75, A.y + 0.42, 1.85,    A.x + 0.14, A.y + 0.22, -1.0,   46],
    [0.47, M.x + 2.1, A.y + 1.2, 2.5,       B.x - 0.8, B.y - 0.6, -0.8,     48],
    [0.59, B.x + 1.95, B.y + 0.05, 2.15,    B.x + 0.1, B.y + 0.25, -0.8,    47],
    [0.74, B.x + 1.7, B.y + 0.5, 2.0,       B.x - 0.05, B.y + 0.1, -1.0,    46],
    [1.06, M.x + 2.0, M.y + 1.0, 4.9,       M.x + 0.1, M.y - 0.4, -1.0,     48],
  ];
  const ks = keys.map((q) => q[0]), ch = [1, 2, 3, 4, 5, 6, 7].map((i) => monotone(ks, keys.map((q) => q[i])));
  function camera(t, pos, look) { const k = kOf(t), v = ch.map((f) => f(k)); pos.set(v[0], v[1], v[2]); look.set(v[3], v[4], v[5]); return v[6]; }

  /** Куда светит ключевой свет: переезжает с красного на синий вместе с камерой. */
  const focus = (t, out) => { const k = smooth(0.42, 0.56, kOf(t)); return out.lerpVectors(A, B, k); };

  function update(t) {
    group.visible = t >= T0 && t < T1; if (!group.visible) return;
    marks.forEach(({ bar, glow }, i) => { const f = flash(i, t), on = placed(i, t); bar.scale.x = on ? lerp(0.07, 0.62, smooth(0.25, 1, f)) : 0.07; bar.material.color.setRGB(...P.mint).multiplyScalar(on ? 0.5 + 1.1 * f : 0.06); glow.material.opacity = 0.85 * f; });
  }
  void STROKE;
  return { T0, T1, cells: P.cells, looks: P.looks, at, flash, placed, craneState, camera, focus, update, group, setTimes: setAt.map((k) => lerp(T0, T1, k)), active: (t) => t >= T0 && t < T1 };
}
