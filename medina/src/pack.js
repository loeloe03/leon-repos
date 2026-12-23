// Leest het compacte meshformaat van tools/pack.py
import * as THREE from 'three';

export function parsePack(ab) {
  const dv = new DataView(ab), hl = dv.getUint32(4, true);
  const h = JSON.parse(new TextDecoder().decode(new Uint8Array(ab, 8, hl))), base = 8 + hl;
  const deq = (q, C, n) => {
    const a = new Uint16Array(ab, base + q.at[0], q.at[1]), o = new Float32Array(a.length);
    for (let i = 0; i < a.length; i++) { const k = i % n; o[i] = q.lo[k] + a[i] / 65535 * q.s[k]; }
    return new THREE.BufferAttribute(o, n);
  };
  const geos = {};
  for (const [name, m] of Object.entries(h.meshes)) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', deq(m.p, null, 3));
    g.setAttribute('normal', new THREE.BufferAttribute(new Int8Array(ab, base + m.n[0], m.n[1]), 4, true));
    if (m.uv) g.setAttribute('uv', deq(m.uv, null, 2));
    if (m.uv2) g.setAttribute('uv1', deq(m.uv2, null, 2));
    if (m.c) g.setAttribute('color', new THREE.BufferAttribute(new Uint8Array(ab, base + m.c[0], m.c[1]), 4, true));
    if (m.l) g.setAttribute('aL', new THREE.BufferAttribute(new Uint8Array(ab, base + m.l[0], m.l[1]), 4, true));
    if (m.l2) g.setAttribute('aM', new THREE.BufferAttribute(new Uint8Array(ab, base + m.l2[0], m.l2[1]), 4, true));
    if (m.t) g.setAttribute('aT', new THREE.BufferAttribute(new Int8Array(ab, base + m.t[0], m.t[1]), 4, true));
    if (m.si) {
      g.setAttribute('skinIndex', new THREE.BufferAttribute(new Uint8Array(ab, base + m.si[0], m.si[1]), 4));
      g.setAttribute('skinWeight', new THREE.BufferAttribute(new Uint8Array(ab, base + m.sw[0], m.sw[1]), 4, true));
    }
    if (m.morphs) {
      g.morphAttributes.position = []; g.morphTargetsRelative = true; g.userData.morphs = [];
      for (const [k, d] of Object.entries(m.morphs)) {
        const a = new Int16Array(ab, base + d.at[0], d.at[1]), o = new Float32Array(a.length);
        for (let i = 0; i < a.length; i++) o[i] = a[i] / 32767 * d.s;
        g.morphAttributes.position.push(new THREE.BufferAttribute(o, 3)); g.userData.morphs.push(k);
        if (d.n) (g.morphAttributes.normal ??= []).push(new THREE.BufferAttribute(new Int8Array(ab, base + d.n[0], d.n[1]), 4, true));
      }
    }
    g.setIndex(new THREE.BufferAttribute(m.i32 ? new Uint32Array(ab, base + m.i[0], m.i[1]) : new Uint16Array(ab, base + m.i[0], m.i[1]), 1));
    g.userData.mat = m.mat; Object.assign(g.userData, m.x || {}); g.computeBoundingSphere();
    geos[name] = g;
  }
  return { geos, data: h.data, ab, base };
}
