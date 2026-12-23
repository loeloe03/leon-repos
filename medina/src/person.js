// Een personage: skelet, huid, haar, kleding en procedurele beweging
import * as THREE from 'three';
import { parsePack } from './pack.js';
import { skinMat, dyeMat, poreScale } from './looks.js';
import { growHair, strandMat, strandDepth, hairLod } from './hair.js';
import { relight, lightUniforms } from './light.js';

const D = Math.PI / 180, RIGID = new Set(['eyes', 'teethU', 'fez', 'turban', 'kapje', 'strohoed', 'glasses', 'cap', 'nightcap']);
const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, t) => a + (b - a) * t;
// gelijkmatige periodieke kromme door steunpunten (fase, graden)
const curve = pts => { const n = pts.length; return p => { p -= Math.floor(p); let i = n - 1; while (i >= 0 && pts[i][0] > p) i--; const a = pts[(i + n) % n], b = pts[(i + 1) % n], z = pts[(i - 1 + n) % n], c = pts[(i + 2) % n]; const ax = i < 0 ? a[0] - 1 : a[0], bx = i + 1 >= n ? b[0] + 1 : b[0]; const t = (p - ax) / (bx - ax), d = bx - ax; const zx = z[0] > ax ? z[0] - 1 : z[0], cx = c[0] < bx ? c[0] + 1 : c[0]; const m0 = (b[1] - z[1]) / (bx - zx) * d, m1 = (c[1] - a[1]) / (cx - ax) * d, t2 = t * t, t3 = t2 * t; return (2 * t3 - 3 * t2 + 1) * a[1] + (t3 - 2 * t2 + t) * m0 + (3 * t2 - 2 * t3) * b[1] + (t3 - t2) * m1; }; };
const WALK = { hip: curve([[0, 27], [.12, 24], [.32, 5], [.52, -11], [.62, -5], [.74, 20], [.88, 31]]), knee: curve([[0, 5], [.13, 17], [.30, 8], [.42, 5], [.52, 14], [.62, 40], [.73, 61], [.86, 32], [.95, 6]]), ank: curve([[0, 1], [.07, -7], [.20, 3], [.44, 11], [.54, 1], [.62, -17], [.74, -4], [.86, 3]]), toe: curve([[0, 0], [.38, 0], [.52, 24], [.61, 30], [.68, 6], [.8, 0]]) };
const RUN = { hip: curve([[0, 38], [.14, 24], [.30, -8], [.40, -20], [.52, -6], [.72, 42], [.86, 52]]), knee: curve([[0, 20], [.12, 42], [.26, 28], [.38, 18], [.52, 66], [.66, 104], [.82, 72], [.94, 26]]), ank: curve([[0, 4], [.14, 20], [.30, 4], [.40, -22], [.55, -14], [.8, 2]]), toe: curve([[0, 0], [.24, 4], [.34, 26], [.42, 18], [.52, 0]]) };

export class Person {
  constructor(pk, tex, env, o = {}) {
    const { geos, data, ab, base } = pk; this.data = data; this.root = new THREE.Group(); this.meshes = {}; this.mats = {}; this.height = data.height; this.env = env; this.quality = o.quality ?? 1; this.U = lightUniforms(); this.world = !!o.world;
    this.B = {}; const bones = data.bones.map(b => { const n = new THREE.Bone(); n.name = b.n; this.B[b.n] = n; return n; });
    data.bones.forEach((b, i) => { const p = b.p < 0 ? [0, 0, 0] : data.bones[b.p].at; bones[i].position.set(b.at[0] - p[0], b.at[1] - p[1], b.at[2] - p[2]); if (b.p < 0) this.root.add(bones[i]); else bones[b.p].add(bones[i]); });
    this.at = Object.fromEntries(data.bones.map(b => [b.n, new THREE.Vector3(...b.at)])); this.hipY = this.at.hips.y; this.root.updateMatrixWorld(true); this.skel = new THREE.Skeleton(bones);
    const mat = (k, g) => this.mats[k] ||= this.material(data.mats[k], tex, g);
    for (const [n, g] of Object.entries(geos)) {
      const m = mat(g.userData.mat, g), rigid = RIGID.has(n), s = rigid ? new THREE.Mesh(g, m) : new THREE.SkinnedMesh(g, m); s.name = n; s.castShadow = !['eyes', 'teethU', 'teethL', 'mouth', 'beard'].includes(n); s.receiveShadow = true; s.frustumCulled = false;
      if (rigid) { s.position.copy(this.at.head).negate(); this.B.head.add(s); } else { this.root.add(s); s.bind(this.skel, new THREE.Matrix4()); }
      if (s.customDepthMaterial === undefined && m.userData.u?.uW) s.customDepthMaterial = strandDepth(m); this.meshes[n] = s;
    }
    this.hair = []; for (const [n, g] of Object.entries(data.guides || {})) {
      const q = this.quality, G = growHair(ab, base, g, q < 1 ? { per: Math.max(6, Math.round((g.per ?? 14) * q)), segs: Math.max(3, Math.round((g.segs ?? 6) * (.55 + .45 * q))) } : {}); if (q < 1) G.userData.width /= Math.pow(q, .8);
      const m = strandMat({ width: G.userData.width, gain: G.userData.gain, px: .0003 }); this.lit(m, .55); const h = new THREE.Mesh(G, m); h.customDepthMaterial = strandDepth(m); h.castShadow = h.receiveShadow = true; h.frustumCulled = false; h.name = 'hair_' + n; h.position.copy(this.at.head).negate(); this.B.head.add(h); this.hair.push(h); this.mats['hair_' + n] = m;
    }
    this.q = {}; for (const b of data.bones) this.q[b.n] = [0, 0, 0]; this.phase = Math.random(); this.t = Math.random() * 100; this.w = 0; this.run = 0; this.soft = (this.meshes.head?.geometry.userData.morphs || []).includes('soft'); this.face = { smile: 0, open: 0, brows: 0, frown: 0, blink: 0 }; this.want = { smile: .15, open: 0, brows: 0, frown: 0 }; this.nextBlink = 1; this.talk = 0; this.pose = null; this.poseW = 0; this.lift = 0; this.look = [0, 0]; this.lookW = [0, 0];
  }
  lit(m, k = 1) { m.envMap = this.env; m.envMapIntensity = k; m.userData.ek = k; if (this.world) relight(m, this.U, Math.max(k, .62)); return m; }
  // licht op de plek waar hij staat
  light(pr, gy = 0, k = 1, lamps = null) { const p = this.root.position; pr.sample(p.x, p.z, this.U.uPr.value, k, lamps); this.U.uGy.value = gy; }
  material(d, tex, g) {
    if (d.kind === 'skin') return this.lit(skinMat(tex(d.map), d.normal ? tex(d.normal, 0) : null, {}, d.normal && this.quality > .5 ? poreScale(g) : null));
    if (d.kind === 'fiber') return this.lit(strandMat({ width: .0010, gain: 3, px: .0001, spec: .5 }), .5);
    if (d.kind === 'dye') return this.lit(dyeMat(tex(d.map, 0), tex(d.map + '_n', 0), d));
    if (d.kind === 'shoe') return this.lit(new THREE.MeshStandardMaterial({ map: tex(d.map), normalMap: tex(d.map + '_n', 0), roughness: d.rough, vertexColors: true, side: THREE.DoubleSide }));
    if (d.kind === 'eye') { const m = this.lit(new THREE.MeshStandardMaterial({ map: tex(d.map), roughness: .14, vertexColors: true }), .5); return m; }
    const m = this.lit(new THREE.MeshStandardMaterial({ color: d.color ?? '#fff', roughness: d.rough ?? .8, metalness: d.metal ?? 0, vertexColors: !d.flat, side: THREE.DoubleSide }), d.env ?? 1); if (d.dim && m.userData.uEk) m.userData.uEk.value = d.dim; return m;
  }
  ambient(k) { for (const m of Object.values(this.mats)) m.envMapIntensity = m.userData.ek * k; }
  // welke stukken zichtbaar zijn
  wear(o) { this.outfit = o; for (const [n, m] of Object.entries(this.meshes)) if (o.show) m.visible = !o.hideable.includes(n) || o.show.includes(n); }
  lod(f) { for (const h of this.hair) hairLod(h, f); }
  hat(plane) { for (const h of this.hair) h.material.userData.u.uHat.value.set(...(plane || [0, 1, 0, 99])); }
  morph(k, v) { for (const m of [this.meshes.head, this.meshes.beard, this.meshes.mouth, this.meshes.teethL]) { if (!m) continue; const i = (m.geometry.userData.morphs || []).indexOf(k); if (i >= 0) m.morphTargetInfluences[i] = v; } }

  // speed in m/s; alles in graden, daarna in een keer naar de botten
  update(dt, speed = 0) {
    this.t += dt; const t = this.t, w1 = cl(speed / .55), r1 = cl((speed - 2.1) / 1.1); this.w += (w1 - this.w) * (1 - Math.exp(-dt * 9)); this.run += (r1 - this.run) * (1 - Math.exp(-dt * 7)); const w = this.w, r = this.run, S = this.height / 1.81;
    const stride = lerp(lerp(.95, 1.5, cl(speed / 1.6)), 2.5, r) * S, amp = lerp(cl(.55 + speed / 1.6 * .45), 1, r); if (speed > .05) this.phase = (this.phase + dt * speed / stride) % 1; const p = this.phase, Q = this.q; for (const k in Q) { Q[k][0] = Q[k][1] = Q[k][2] = 0; }
    const g = (k, ph) => lerp(WALK[k](ph) * amp, RUN[k](ph), r), br = Math.sin(t * 1.55), sway = Math.sin(t * .47) * (1 - w), s2 = Math.sin(p * 4 * Math.PI), s1 = Math.sin(p * 2 * Math.PI), c1 = Math.cos(p * 2 * Math.PI);
    for (const [s, sg, ph] of [['L', 1, p], ['R', -1, p + .5]]) {
      Q['thigh' + s][0] = -g('hip', ph) * w + (1 - w) * (sg * sway * 1.2 - 1.5); Q['shin' + s][0] = g('knee', ph) * w + (1 - w) * (3 + Math.max(0, -sg * sway) * 5); Q['foot' + s][0] = -g('ank', ph) * w - (1 - w) * (1.5 + Math.max(0, -sg * sway) * 3); Q['toe' + s][0] = -g('toe', ph) * w;
      Q['thigh' + s][2] = -sg * lerp(0, 1.5, w) + sway * 1.6; Q['foot' + s][2] = -sway * 1.4;
      const sw = Math.cos((ph + .5) * 2 * Math.PI - .25), el = lerp(9 + 9 * Math.max(0, sw), 78 + 14 * sw, r);
      Q['uparm' + s][0] = -(sw * lerp(17, 34, r) * amp - lerp(-1, 8, r)) * w + (1 - w) * (br * .5 + 1); Q['uparm' + s][2] = -sg * (w * lerp(1, -7, r) - (1 - w) * .8 * br * .4); Q['loarm' + s][0] = -el * w - (1 - w) * (3 + br * .6); Q['loarm' + s][1] = -sg * 14 * r; Q['hand' + s][0] = -4 * w; Q['fing' + s][0] = 0; Q['clav' + s][2] = sg * br * .5; Q['fing' + s][2] = -sg * lerp(3, 34, r); Q['thumb' + s][2] = -sg * 10 * r;
    }
    Q.hips[1] = -c1 * lerp(5, 8, r) * w; Q.hips[2] = s1 * lerp(2.4, 3.2, r) * w + sway * 1.4; Q.hips[0] = lerp(1.5, 7, r) * w; Q.spine[1] = c1 * lerp(4, 7, r) * w; Q.spine[2] = -s1 * 1.6 * w - sway * 1.3; Q.spine[0] = lerp(.5, 4, r) * w + br * .35; Q.chest[1] = c1 * lerp(5, 9, r) * w; Q.chest[2] = -s1 * .8 * w; Q.chest[0] = br * .6 - .5; Q.neck[1] = -c1 * lerp(2, 4, r) * w; Q.neck[0] = -lerp(1, 5, r) * w; Q.head[1] = -c1 * lerp(2, 4, r) * w; Q.head[0] = -lerp(.5, 6, r) * w - br * .4 + s2 * .5 * w;
    this.look[0] += (this.lookW[0] - this.look[0]) * (1 - Math.exp(-dt * 5)); this.look[1] += (this.lookW[1] - this.look[1]) * (1 - Math.exp(-dt * 5)); const idle = (1 - w) * (Math.sin(t * .31) * Math.sin(t * .173 + 1) * 9);
    Q.neck[1] += this.look[0] * .4 + idle * .4; Q.head[1] += this.look[0] * .6 + idle * .6; Q.neck[0] += this.look[1] * .35; Q.head[0] += this.look[1] * .65;
    // gebaren: pose = functie(tijd) -> {bot: [x,y,z], ...}
    const pw = this.pose ? 1 : 0; this.poseW += (pw - this.poseW) * (1 - Math.exp(-dt * 7)); if (this.pose) this._pose = this.pose; if (this._pose && this.poseW > .002) { const P = this._pose(t, this); for (const k in P) if (Q[k]) for (let i = 0; i < 3; i++) if (P[k][i] !== undefined && P[k][i] !== null) Q[k][i] = lerp(Q[k][i], P[k][i], this.poseW); }
    if (this.talk > 0) { const a = Math.max(0, Math.sin(t * 13) * .5 + Math.sin(t * 7.7 + 1) * .35 + .25); this.want.open = a * .42 * this.talk; Q.head[0] += Math.sin(t * 5.1) * 1.6 * this.talk; Q.head[2] += Math.sin(t * 2.3) * 2 * this.talk; } else this.want.open = this.mouth ?? 0;
    const E = Person._e, B = this.B; for (const k in Q) { E.set(Q[k][0] * D, Q[k][1] * D, Q[k][2] * D, 'YXZ'); B[k].quaternion.setFromEuler(E); }
    this.ground();
    // gezicht
    this.nextBlink -= dt; if (this.nextBlink < 0) { this.nextBlink = 1.8 + Math.random() * 4; this.bl = 0; } if (this.bl !== undefined) { this.bl += dt / .17; this.face.blink = this.bl < 1 ? Math.sin(this.bl * Math.PI) : 0; if (this.bl >= 1) this.bl = undefined; }
    for (const k of ['smile', 'open', 'brows', 'frown']) { this.face[k] += (this.want[k] - this.face[k]) * (1 - Math.exp(-dt * (k === 'open' ? 26 : 8))); if (k !== 'smile') this.morph(k, this.face[k]); }
    { const s = cl(this.face.smile), h = this.soft; this.morph('soft', h ? 1 - Math.abs(s * 2 - 1) : 0); this.morph('smile', h ? cl(s * 2 - 1) : s); }      // eerst glimlachen met gesloten lippen, dan pas de tanden bloot
    this.morph('blink', Math.max(this.face.blink, this.eyesShut ?? 0));
  }
  // laagste voetpunt op de grond: geeft vanzelf de op-en-neergaande beweging van het lopen
  ground() {
    if (this.noGround) return; const B = this.B, v = Person._v; B.hips.position.y = this.hipY; B.hips.updateMatrixWorld(true); const inv = Person._m.copy(this.root.matrixWorld).invert(); let lo = 9;
    for (const s of ['L', 'R']) { const f = this.at['foot' + s], tt = this.at['toe' + s]; for (const [b, x, y, z] of [['foot', 0, -f.y, -.045], ['toe', 0, -tt.y, 0], ['toe', 0, -tt.y, .055]]) { v.set(x, y, z).applyMatrix4(B[b + s].matrixWorld).applyMatrix4(inv); lo = Math.min(lo, v.y); } }
    const h = this.hipY - lo * lerp(1, .82, this.run) + this.lift; B.hips.position.y = h;
  }
}
Person._e = new THREE.Euler(); Person._v = new THREE.Vector3(); Person._m = new THREE.Matrix4();

const SLAAP = { hips: [0, 0, 0], thighL: [3, 6, 4], thighR: [3, -6, -4], shinL: [1, 0, 0], shinR: [1, 0, 0], footL: [26, 0, 0], footR: [24, 0, 0], spine: [4, 0, 0], chest: [8, 0, 0], neck: [12, 0, 0], head: [4, 14, 3], uparmL: [14, 0, -6], uparmR: [14, 0, 6], loarmL: [-8, 0, 0], loarmR: [-8, 0, 0], handL: [10, 0, 0], handR: [10, 0, 0], fingL: [6, 0, -18], fingR: [6, 0, 18], clavL: [0, 0, 5], clavR: [0, 0, -5] };
export const POSES = {
  zakken: t => ({ uparmL: [12, 0, 7], uparmR: [12, 0, -7], loarmL: [-50, -40, 0], loarmR: [-50, 40, 0], handL: [14, 0, 0], handR: [14, 0, 0], clavL: [0, 0, 4], clavR: [0, 0, -4] }),
  denk: t => ({ uparmR: [-38, 14, 6], loarmR: [-112, 28, 0], handR: [-10, 0, 0], fingR: [0, 0, 40], uparmL: [-20, -10, -4], loarmL: [-82, -48, 0], head: [6, -6, -4] }),
  zwaai: t => ({ uparmR: [-30, 0, -108], loarmR: [-20, 0, -52 + Math.sin(t * 9) * 20], handR: [0, 0, Math.sin(t * 9 - .6) * 12] }),
  praat: t => ({ uparmR: [-26 + Math.sin(t * 2.1) * 9, 0, -7], loarmR: [-62 + Math.sin(t * 3.3) * 16, 10, 0], handR: [0, 24, 0], uparmL: [-20 + Math.sin(t * 1.7 + 2) * 8, 0, 6], loarmL: [-55 + Math.sin(t * 2.9 + 1) * 15, -10, 0], handL: [0, -24, 0] }),
  schouders: t => ({ clavL: [0, 0, 9], clavR: [0, 0, -9], uparmL: [-16, 0, 16], uparmR: [-16, 0, -16], loarmL: [-72, 34, 0], loarmR: [-72, -34, 0], handL: [0, 0, 26], handR: [0, 0, -26], head: [0, 0, 7] }),
  geef: t => ({ uparmR: [-46, 6, -4], loarmR: [-42, 0, 0], handR: [0, 40, 0] }),
  hart: t => ({ uparmR: [-34, 30, 8], loarmR: [-98, 44, 0], head: [12, 0, 0], spine: [6, 0, 0] }),
  armen: t => ({ uparmL: [-30, -28, 4], uparmR: [-26, 28, -4], loarmL: [-88, -62, 0], loarmR: [-84, 60, 0] }),
  slaap: t => ({ ...SLAAP, head: [4, 14 + Math.sin(t * .2) * 4, 3] }),
  duim: t => ({ ...SLAAP, neck: [22, 0, 0], head: [16, 8, 0], uparmR: [-46, 0, -3], loarmR: [-20, 0, 0], handR: [0, -60, 0], fingR: [0, 0, 118], thumbR: [-12, 0, 0] }),
  boe: t => ({ spine: [12, 0, 0], head: [-8, Math.sin(t * 34) * 3, Math.sin(t * 27) * 4], uparmL: [-78, 0, 34], uparmR: [-78, 0, -34], loarmL: [-58, 0, 0], loarmR: [-58, 0, 0], handL: [-30, 0, 0], handR: [-30, 0, 0] }),
  blad: t => ({ uparmL: [-18, 0, 4], uparmR: [-18, 0, -4], loarmL: [-74, -24, 0], loarmR: [-74, 24, 0], handL: [0, 40, 0], handR: [0, -40, 0], spine: [6, 0, 0] }),
  sluip: t => ({ spine: [16, 0, 0], chest: [10, 0, 0], head: [-20, 0, 0], uparmL: [-52, 0, 8], uparmR: [-52, 0, -8], loarmL: [-62 + Math.sin(t * 6) * 5, 0, 0], loarmR: [-62 - Math.sin(t * 6) * 5, 0, 0], handL: [38, 0, 0], handR: [38, 0, 0], fingL: [18, 0, 10], fingR: [18, 0, -10] }),
};
