// Мир D2: «рентгеновское» изображение томографа — полупрозрачный корпус и содержимое в условных цветах.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { clamp, lerp, smooth, ramp, wobble, mulberry32, ease, hop, TAU } from 'kit/util.js';
import { makeSuitcase } from './props.js';
import * as TX from './textures.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

// ------------------------------- параметры сцены D (томограмма) -------------------------------
export const XRAY = {
  fov: 30,
  cam: { pos: [0, 0.5, 1.62], look: [0, 0.03, 0] },
  yaw: { from: -0.62, speed: 0.2 },        // медленное вращение томограммы, рад и рад/с
  slicePeriod: 2.6,                        // сек на один проход плоскости-среза
  // условные цвета: органика — оранжевый, смешанное/пластик — зелёный, металл — синий
  colors: { shell: 0x3f8cff, organic: 0xff8a1f, mixed: 0x3ddc84, metal: 0x4aa8ff, duck: 0xffa51f },
  hops: { first: 0.44, next: 0.34, gap: 0.62, height: 0.055 },
};

/** Материал «рентген»: яркие края (френель), полоса там, где проходит плоскость-срез. */
function xrayMaterial(color, { additive = false, alpha = 0.9, base = 0.28, rim = 1.25, power = 1.6 } = {}) {
  return new THREE.ShaderMaterial({
    transparent: true, depthWrite: !additive, side: additive ? THREE.DoubleSide : THREE.FrontSide,
    blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending,
    uniforms: {
      uColor: { value: new THREE.Color(color) }, uAlpha: { value: alpha }, uBase: { value: base }, uRim: { value: rim }, uPower: { value: power },
      uSlice: { value: 0 }, uSliceOn: { value: 1 }, uBoost: { value: 0 }, uInv: { value: new THREE.Matrix4() },
    },
    vertexShader: /* glsl */ `
      uniform mat4 uInv; varying vec3 vN; varying vec3 vV; varying float vX;
      void main(){
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vX = (uInv * wp).x;
        vec4 mv = viewMatrix * wp;
        vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor; uniform float uAlpha, uBase, uRim, uPower, uSlice, uSliceOn, uBoost; varying vec3 vN; varying vec3 vV; varying float vX;
      void main(){
        float f = pow(1.0 - abs(dot(normalize(vN), normalize(vV))), uPower);
        float s = exp(-pow((vX - uSlice) / 0.011, 2.0)) * uSliceOn;
        vec3 col = uColor * (uBase + uRim * f) * (1.0 + uBoost) + vec3(0.75, 0.95, 1.0) * s * 1.4 + vec3(1.0, 0.9, 0.6) * uBoost * 0.18;
        float a = clamp(uAlpha * (0.35 + 0.65 * f) + s * 0.7 + uBoost * 0.2, 0.0, 1.0);
        gl_FragColor = vec4(col, a);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
}

/** Резиновая уточка: должна читаться силуэтом. Смотрит в +X, начало — центр дна. */
function makeDuck(matBody, matBeak, matEye) {
  const g = new THREE.Group();
  const add = (geo, m, x, y, z, sx = 1, sy = 1, sz = 1, rz = 0) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.scale.set(sx, sy, sz); o.rotation.z = rz; g.add(o); return o; };
  const sph = new THREE.SphereGeometry(1, 28, 20);
  add(sph, matBody, 0, 0.046, 0, 0.066, 0.046, 0.05);                       // тело
  add(sph, matBody, -0.012, 0.062, 0, 0.05, 0.036, 0.043);                  // спинка
  add(new THREE.ConeGeometry(0.026, 0.05, 16), matBody, -0.064, 0.078, 0, 1, 1, 0.8, 0.95);   // хвостик вверх
  add(sph, matBody, 0.036, 0.112, 0, 0.037, 0.036, 0.036);                  // голова
  add(sph, matBeak, 0.077, 0.104, 0, 0.022, 0.008, 0.019);                  // клюв (верх)
  add(sph, matBeak, 0.072, 0.096, 0, 0.016, 0.006, 0.015);                  // клюв (низ)
  for (const z of [-1, 1]) {
    add(sph, matBody, -0.006, 0.054, z * 0.046, 0.036, 0.022, 0.012, 0.25); // крылья
    add(sph, matEye, 0.058, 0.124, z * 0.024, 0.0065, 0.0065, 0.0065);      // глаза
  }
  return g;
}

export function buildWorldXray({ TL, aspect }) {
  const P = XRAY, rng = mulberry32(77);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(P.fov, aspect, 0.05, 50);
  // фон: тёмно-синий градиент на большой сфере
  const bg = new THREE.Mesh(new THREE.SphereGeometry(20, 24, 16), new THREE.MeshBasicMaterial({ map: TX.gradientTexture([[0, '#0a2038'], [0.45, '#071426'], [1, '#02060d']]), side: THREE.BackSide, dithering: true, depthWrite: false }));
  scene.add(bg);

  const holo = new THREE.Group();      // вся томограмма (вращается)
  scene.add(holo);
  const mats = [];
  const xm = (color, o) => { const m = xrayMaterial(color, o); mats.push(m); return m; };

  // корпус: тот же чемодан, но «рентгеновским» материалом
  const shellMat = xm(P.colors.shell, { additive: true, alpha: 0.42, base: 0.03, rim: 0.95, power: 2.4 });
  const trimMat = xm(P.colors.metal, { additive: true, alpha: 0.6, base: 0.12, rim: 1.0, power: 1.6 });
  const shell = makeSuitcase({ hero: true });
  const D = shell.userData.dims;
  shell.userData.tag.visible = false;
  for (const o of shell.userData.grooves) shell.remove(o);
  shell.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = false; o.receiveShadow = false;
    if (o.geometry.type === 'CircleGeometry') { o.visible = false; return; }
    o.material = o.material === shell.userData.shell ? shellMat : trimMat;
  });
  shell.position.y = -D.T / 2;
  holo.add(shell);

  // содержимое
  const inside = new THREE.Group(); inside.position.y = -D.T / 2; holo.add(inside);
  const organic = xm(P.colors.organic), mixed = xm(P.colors.mixed), metal = xm(P.colors.metal);
  const put = (o, x, y, z, ry = 0) => { o.position.set(x, y, z); o.rotation.y = ry; inside.add(o); return o; };
  // три пары свёрнутых носков
  const rollGeo = new THREE.CapsuleGeometry(0.034, 0.03, 6, 16).rotateX(Math.PI / 2), cuffGeo = new THREE.TorusGeometry(0.034, 0.008, 8, 20);
  [-0.225, -0.085, 0.055].forEach((x, i) => {
    const pair = new THREE.Group();
    for (const dx of [-0.031, 0.031]) {
      const r = new THREE.Mesh(rollGeo, organic); r.position.set(dx, 0.04, 0); r.scale.set(0.9, 1.05, 1); pair.add(r);
      const c = new THREE.Mesh(cuffGeo, organic); c.position.set(dx, 0.04, 0.02); c.scale.z = 1.6; pair.add(c);
    }
    put(pair, x, 0.025, -0.115, (i - 1) * 0.2);
  });
  // бутылка (тело вращения), лежит вдоль
  const prof = [[0, 0], [0.033, 0], [0.036, 0.006], [0.036, 0.125], [0.03, 0.15], [0.014, 0.168], [0.014, 0.185], [0.017, 0.186], [0.017, 0.2], [0, 0.2]].map(([r, y]) => new THREE.Vector2(r, y));
  const bottle = new THREE.Mesh(new THREE.LatheGeometry(prof, 24), mixed); bottle.rotation.z = -Math.PI / 2;
  const bw = new THREE.Group(); bw.add(bottle); put(bw, -0.29, 0.065, 0.055, 0.06);
  // зубная щётка
  const brush = new THREE.Group();
  const hnd = new THREE.Mesh(new RoundedBoxGeometry(0.15, 0.011, 0.013, 2, 0.005), mixed); brush.add(hnd);
  const head = new THREE.Mesh(new RoundedBoxGeometry(0.034, 0.009, 0.014, 2, 0.004), mixed); head.position.x = 0.088; brush.add(head);
  const bristles = new THREE.Mesh(new THREE.BoxGeometry(0.028, 0.011, 0.012), mixed); bristles.position.set(0.088, 0.009, 0); brush.add(bristles);
  put(brush, -0.185, 0.034, 0.152, -0.06);
  // наушники: дуга и две чашки
  const hp = new THREE.Group();
  const bandH = new THREE.Mesh(new THREE.TorusGeometry(0.08, 0.008, 8, 28, Math.PI).rotateX(-Math.PI / 2), metal); hp.add(bandH);
  for (const s of [-1, 1]) { const cup = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.038, 0.032, 24).rotateZ(Math.PI / 2), metal); cup.position.set(s * 0.078, 0, 0.012); hp.add(cup); const pad = new THREE.Mesh(new THREE.TorusGeometry(0.03, 0.01, 8, 20).rotateY(Math.PI / 2), metal); pad.position.set(s * 0.06, 0, 0.012); hp.add(pad); }
  put(hp, 0.2, 0.065, -0.07, 0.3);
  // уточка
  const duckMat = xm(P.colors.duck, { alpha: 0.95, base: 0.42, rim: 1.0, power: 1.5 }), beakMat = xm(0xff5f1f, { alpha: 0.95, base: 0.5, rim: 0.9 });
  const eyeMat = new THREE.MeshBasicMaterial({ color: 0x06121f });
  const duck = makeDuck(duckMat, beakMat, eyeMat);
  const duckPivot = new THREE.Group(); duckPivot.add(duck); duck.scale.setScalar(1.18);
  put(duckPivot, 0.1, 0.026, 0.085, 0);

  // плоскость-срез
  const slice = new THREE.Group(); slice.position.y = 0; holo.add(slice);
  const sw = D.W + 0.16, sh = D.T + 0.14;
  const sFill = new THREE.Mesh(new THREE.PlaneGeometry(sw, sh).rotateY(Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x7fe9ff, transparent: true, opacity: 0.07, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide, toneMapped: false }));
  const sEdge = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints([V(0, -sh / 2, -sw / 2), V(0, sh / 2, -sw / 2), V(0, sh / 2, sw / 2), V(0, -sh / 2, sw / 2)]), new THREE.LineBasicMaterial({ color: 0x9ff0ff, transparent: true, opacity: 0.9, toneMapped: false }));
  slice.add(sFill, sEdge);

  // «платформа» из колец и пылинки для глубины
  const disc = new THREE.Mesh(new THREE.PlaneGeometry(1.7, 1.7).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: TX.xrayGridTexture(), transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
  disc.position.y = -D.T / 2 - 0.05; scene.add(disc);
  const dust = [];
  for (let i = 0; i < 150; i++) dust.push(V(rng.range(-1.7, 1.7), rng.range(-0.5, 0.9), rng.range(-1.6, 0.9)));
  const dustPts = new THREE.Points(new THREE.BufferGeometry().setFromPoints(dust), new THREE.PointsMaterial({ color: 0x6fd8ff, size: 0.012, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false }));
  scene.add(dustPts);

  // рамка-прицел вокруг утки (спрайт, рисуется кодом)
  const rc = document.createElement('canvas'); rc.width = rc.height = 256;
  { const g = rc.getContext('2d'); g.strokeStyle = '#fff'; g.lineWidth = 12; g.lineCap = 'round'; g.lineJoin = 'round';
    for (const [sx, sy] of [[1, 1], [-1, 1], [1, -1], [-1, -1]]) { g.beginPath(); g.moveTo(128 + sx * 112, 128 + sy * 60); g.lineTo(128 + sx * 112, 128 + sy * 112); g.lineTo(128 + sx * 60, 128 + sy * 112); g.stroke(); }
    g.lineWidth = 7; for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { g.beginPath(); g.moveTo(128 + dx * 112, 128 + dy * 112); g.lineTo(128 + dx * 92, 128 + dy * 92); g.stroke(); } }
  const reticle = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(rc), color: 0xffe14a, transparent: true, depthTest: false, depthWrite: false, toneMapped: false }));
  reticle.renderOrder = 10; scene.add(reticle);

  const inv = new THREE.Matrix4(), wp = V(0, 0, 0), camPos = V(...P.cam.pos), camLook = V(...P.cam.look);
  const tRing1 = lerp(TL.ct, TL.duck, 0.43);

  function update(t) {
    const tau = t - tRing1, td = t - TL.duck, H = P.hops;
    holo.rotation.y = P.yaw.from + P.yaw.speed * tau + 0.04 * Math.sin(tau * 0.9);
    holo.rotation.x = 0.05 * Math.sin(tau * 0.6);
    holo.position.y = 0.012 * Math.sin(tau * 1.4);
    // плоскость-срез ходит туда-сюда вдоль чемодана
    const ph = (tau / P.slicePeriod) % 2, u = ph < 1 ? ph : 2 - ph;
    const sx = lerp(-D.L / 2 - 0.09, D.L / 2 + 0.16, ease.inOutSine(clamp(u)));
    slice.position.x = sx;
    // утка: в момент TL.duck — прицел и прыжок, дальше подпрыгивает, пока её «узнают»
    let y = 0, squash = 0;
    if (td > 0) {
      y = hop(td, H.first) * H.height;
      const k = Math.floor((td - H.first - 0.25) / H.gap), tk = td - H.first - 0.25 - k * H.gap;
      if (td > H.first + 0.25 && t < TL.junction - 0.15) y = hop(tk, H.next) * H.height * 0.55;
      squash = y > 0 ? 0.12 : -0.1 * Math.exp(-((td % H.gap) * 9));
    }
    duck.position.y = y / 1.0;
    duck.scale.set(1.18 * (1 - squash * 0.5), 1.18 * (1 + squash), 1.18 * (1 - squash * 0.5));
    duckPivot.rotation.y = td > 0 ? 0.5 * ease.out3(ramp(0, 0.5, td)) + 0.12 * Math.sin(td * 7) * Math.exp(-td * 0.6) : 0;
    const boost = td > 0 ? 0.55 + 0.25 * Math.sin(td * 9) : 0;
    duckMat.uniforms.uBoost.value = boost; beakMat.uniforms.uBoost.value = boost;

    holo.updateMatrixWorld(true);
    inv.copy(holo.matrixWorld).invert();
    for (const m of mats) { m.uniforms.uInv.value.copy(inv); m.uniforms.uSlice.value = sx; }

    // камера: спокойный экран томографа; на утке — резкий наезд
    const zoom = td > 0 ? ease.out5(ramp(0, 0.38, td)) : 0;
    duck.getWorldPosition(wp); wp.y += 0.075;
    camera.fov = lerp(P.fov, P.fov * 0.62, zoom) - 1.2 * smooth(0, 4, tau) * (1 - zoom);
    camera.position.copy(camPos).add(V(0.06 * wobble(tau * 0.7, 21), 0.03 * wobble(tau * 0.9, 22), 0));
    camera.up.set(0, 1, 0);
    camera.lookAt(camLook.clone().lerp(wp, zoom * 0.72));
    camera.updateProjectionMatrix();

    reticle.visible = td > -0.05;
    if (reticle.visible) {
      reticle.position.copy(wp); reticle.position.y -= 0.005;
      const lockIn = ease.outBack(ramp(0, 0.32, td), 2.2);
      const s = lerp(0.62, 0.235, lockIn) * (1 + 0.035 * Math.sin(td * 9));
      reticle.scale.set(s, s, 1);
      reticle.material.rotation = lerp(0.8, 0, ease.out3(ramp(0, 0.32, td)));
      reticle.material.opacity = clamp(td * 12 + 0.6) * (td < 0.5 ? 0.55 + 0.45 * Math.round(Math.sin(td * 38) * 0.5 + 0.5) : 1);
    }
    disc.rotation.y = -tau * 0.12;
    dustPts.rotation.y = tau * 0.03; dustPts.position.y = 0.02 * tau;
    return { vignette: 0.62 };
  }
  return { scene, camera, update, tRing1 };
}
