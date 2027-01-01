// Общие математические помощники для детерминированной анимации «кадр = f(t)».

export const TAU = Math.PI * 2;
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, t) => a + (b - a) * t;
/** 0..1 по мере того как x проходит отрезок a..b (линейно, с отсечкой). */
export const ramp = (a, b, x) => (a === b ? (x >= b ? 1 : 0) : clamp((x - a) / (b - a)));
/** То же, но со сглаживанием (smoothstep). */
export const smooth = (a, b, x) => { const t = ramp(a, b, x); return t * t * (3 - 2 * t); };
/** Колокол: 0 → 1 → 0 на отрезке a..b с шириной фронтов w. */
export const bell = (a, b, w, x) => smooth(a, a + w, x) * (1 - smooth(b - w, b, x));

export const ease = {
  in2: (t) => t * t,
  out2: (t) => 1 - (1 - t) * (1 - t),
  inOut2: (t) => (t < 0.5 ? 2 * t * t : 1 - 2 * (1 - t) * (1 - t)),
  in3: (t) => t * t * t,
  out3: (t) => 1 - Math.pow(1 - t, 3),
  inOut3: (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
  out5: (t) => 1 - Math.pow(1 - t, 5),
  outBack: (t, k = 1.70158) => 1 + (k + 1) * Math.pow(t - 1, 3) + k * Math.pow(t - 1, 2),
  inOutSine: (t) => -(Math.cos(Math.PI * t) - 1) / 2,
};

/** Сидированный ГПСЧ (mulberry32): rng() → [0,1). */
export function mulberry32(seed) {
  let a = seed >>> 0;
  const f = () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  f.range = (lo, hi) => lo + (hi - lo) * f();
  f.pick = (arr) => arr[Math.floor(f() * arr.length)];
  f.int = (lo, hi) => lo + Math.floor(f() * (hi - lo + 1));
  return f;
}

/** Детерминированный хеш целого → [0,1). */
export function hash(n) {
  let x = Math.imul((n | 0) ^ 0x9e3779b9, 0x85ebca6b);
  x ^= x >>> 13; x = Math.imul(x, 0xc2b2ae35); x ^= x >>> 16;
  return (x >>> 0) / 4294967296;
}

/** Плавный «шум» из трёх синусов, −1..1; детерминирован, k — номер канала. */
export function wobble(t, k = 0) {
  const a = hash(k * 3 + 1) * TAU, b = hash(k * 3 + 2) * TAU, c = hash(k * 3 + 3) * TAU;
  return (Math.sin(t * 1.0 + a) + 0.6 * Math.sin(t * 2.37 + b) + 0.35 * Math.sin(t * 4.13 + c)) / 1.95;
}

/** Затухающее колебание: 1 в момент tau = 0, далее e^(−damp·tau)·cos(2π·freq·tau). */
export const dampedCos = (tau, freq, damp) => (tau < 0 ? 0 : Math.exp(-damp * tau) * Math.cos(TAU * freq * tau));

/**
 * Монотонный кубический интерполятор (Fritsch–Carlson) по точкам (xs[i], ys[i]).
 * Не даёт выбросов — годится для «пройденный путь от времени». opts.m0 / opts.m1 — наклоны на концах.
 * Возвращает f(x); f.d(x) — производная (скорость).
 */
export function monotone(xs, ys, opts = {}) {
  const n = xs.length;
  const d = [], m = new Array(n);
  for (let i = 0; i < n - 1; i++) d[i] = (ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]);
  m[0] = opts.m0 ?? d[0];
  m[n - 1] = opts.m1 ?? d[n - 2];
  for (let i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2;
  for (let i = 0; i < n - 1; i++) {
    if (d[i] === 0) { m[i] = 0; m[i + 1] = 0; continue; }
    const a = m[i] / d[i], b = m[i + 1] / d[i], s = a * a + b * b;
    if (s > 9) { const k = 3 / Math.sqrt(s); m[i] = k * a * d[i]; m[i + 1] = k * b * d[i]; }
  }
  const seg = (x) => { let i = 0; while (i < n - 2 && x > xs[i + 1]) i++; return i; };
  const f = (x) => {
    if (x <= xs[0]) return ys[0] + (opts.extrapolate ? m[0] * (x - xs[0]) : 0);
    if (x >= xs[n - 1]) return ys[n - 1] + (opts.extrapolate ? m[n - 1] * (x - xs[n - 1]) : 0);
    const i = seg(x), h = xs[i + 1] - xs[i], t = (x - xs[i]) / h, t2 = t * t, t3 = t2 * t;
    return (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h * m[i] + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h * m[i + 1];
  };
  f.d = (x) => {
    if (x <= xs[0]) return opts.extrapolate ? m[0] : 0;
    if (x >= xs[n - 1]) return opts.extrapolate ? m[n - 1] : 0;
    const i = seg(x), h = xs[i + 1] - xs[i], t = (x - xs[i]) / h, t2 = t * t;
    return ((6 * t2 - 6 * t) * ys[i] + (3 * t2 - 4 * t + 1) * h * m[i] + (-6 * t2 + 6 * t) * ys[i + 1] + (3 * t2 - 2 * t) * h * m[i + 1]) / h;
  };
  return f;
}

/** Решить fn(x) = target для монотонно возрастающей fn на [lo, hi] (бисекция). */
export function solve(fn, target, lo, hi, iters = 40) {
  if (fn(lo) >= target) return lo;
  if (fn(hi) <= target) return hi;
  for (let i = 0; i < iters; i++) { const mid = (lo + hi) / 2; if (fn(mid) < target) lo = mid; else hi = mid; }
  return (lo + hi) / 2;
}

/** Прыжок: дуга высотой 1 на tau ∈ [0, dur], иначе 0. */
export const hop = (tau, dur) => (tau <= 0 || tau >= dur ? 0 : 4 * (tau / dur) * (1 - tau / dur));
