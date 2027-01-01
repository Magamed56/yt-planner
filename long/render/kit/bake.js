// Склейка составного предмета (THREE.Group из многих мешей) в одну геометрию с цветом вершин — для инстансинга.
import * as THREE from 'three';
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';

/**
 * group → BufferGeometry (position, normal, color). tint — материал (или список), чьи детали станут белыми:
 * их цвет задаётся потом цветом экземпляра (InstancedMesh.setColorAt), остальные детали темнеют вместе с ним.
 */
export function bakeGroup(group, { tint = null } = {}) {
  group.updateMatrixWorld(true);
  const inv = group.matrixWorld.clone().invert(), m = new THREE.Matrix4(), parts = [];
  const tints = tint ? [].concat(tint) : [];
  group.traverse((o) => {
    if (!o.isMesh || !o.visible) return;
    const src = o.geometry, g = new THREE.BufferGeometry(), n = src.attributes.position.count;
    g.setAttribute('position', src.attributes.position.clone());
    g.setAttribute('normal', src.attributes.normal.clone());
    g.setIndex(src.index ? Array.from(src.index.array) : Array.from({ length: n }, (_, i) => i));
    g.applyMatrix4(m.multiplyMatrices(inv, o.matrixWorld));
    const c = tints.includes(o.material) ? new THREE.Color(1, 1, 1) : o.material.color, col = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) { col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b; }
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    parts.push(g);
  });
  return mergeVertices(mergeGeometries(parts), 1e-5);          // общие вершины — в 4–5 раз меньше работы видеокарте
}

/** Один меш вместо составного предмета. */
export function bakedMesh(group, { roughness = 0.5, metalness = 0 } = {}) {
  const mesh = new THREE.Mesh(bakeGroup(group), new THREE.MeshStandardMaterial({ vertexColors: true, roughness, metalness }));
  mesh.castShadow = mesh.receiveShadow = true;
  mesh.userData = { ...group.userData, baked: true };
  return mesh;
}

/** Сшить совпадающие вершины у всех деталей предмета (скруглённые коробки и вытяжки в three.js идут без индекса). */
export function weld(group) {
  const done = new Map();
  group.traverse((o) => {
    if (!o.isMesh || o.geometry.index && o.geometry.attributes.position.count < 2000) return;
    if (!done.has(o.geometry)) done.set(o.geometry, mergeVertices(o.geometry, 1e-5));
    o.geometry = done.get(o.geometry);
  });
  return group;
}
