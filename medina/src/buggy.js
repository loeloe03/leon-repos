// De buggy's: vier wielen aan veren, los zand en harde grond, springen en omrollen. 120 stappen per seconde.
import * as THREE from 'three';
import { worldMat } from './world.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), cl = (x, a, b) => Math.min(b, Math.max(a, x)), damp = (k, dt) => 1 - Math.exp(-k * dt);
const M = 620, IX = 520, IY = 640, IZ = 250, CM = .50, HP = .95, ST = .13, K = M * 9.81 / 4 / ST, DM = 1350;
export const WIEL = [[.80, 1.12, .36], [-.80, 1.12, .36], [.82, -1.02, .408], [-.82, -1.02, .408]], ZIT = [[.32, .50, -.30], [-.32, .50, -.30]], KLEUR = ['#d0301c', '#e2a512', '#1d5fb8', '#2f7a3d'], NAAM = ['rode', 'gele', 'blauwe', 'groene'];
const BOTS = [[0, .30, 1.62], [.5, .35, 1.0], [-.5, .35, 1.0], [.62, .34, 0], [-.62, .34, 0], [.4, .40, -1.4], [-.4, .40, -1.4], [.56, 1.66, -.1], [-.56, 1.66, -.1], [.54, 1.68, -.62], [-.54, 1.68, -.62], [.6, .9, .5], [-.6, .9, .5]];
const a = V(), b = V(), c = V(), n = V(), up = V(), fw = V(), rt = V(), F = V(), T = V(), g = V(), iq = new THREE.Quaternion(), dq = new THREE.Quaternion();

export class Buggy {
  constructor(i, parts, tex, env, W) {
    this.i = i; this.W = W; this.root = new THREE.Group(); this.p = V(); this.q = new THREE.Quaternion(); this.v = V(); this.w = V(); this.st = 0; this.sp = 0; this.wielen = WIEL.map(() => ({ c: 0, t: HP, op: false, rot: 0, slip: 0 })); this.zit = [null, null]; this.gas = 0; this.lucht = 0; this.om = 0; this.stil = 0; this.slaap = false; this.klap = 0; this.toer = 0;
    const lak = worldMat('glaze', 'n', tex, env, false, false, 1); lak.color.set(KLEUR[i]); lak.roughness = .34; lak.side = THREE.DoubleSide; const doe = (deel, naar) => { for (const m of parts[deel].children) { const x = new THREE.Mesh(m.geometry, deel === 'lak' ? lak : m.material); x.castShadow = x.receiveShadow = true; naar.add(x); } return naar; };
    this.kast = new THREE.Group(); for (const d of ['frame', 'lak', 'stoel']) doe(d, this.kast); this.root.add(this.kast); this.wm = WIEL.map(([x, z, r]) => { const s = new THREE.Group(), w = doe('wiel', new THREE.Group()); w.scale.set(x > 0 ? 1 : -1, 1, 1).multiplyScalar(r / .4); if (x < 0) w.scale.set(-r / .4, r / .4, -r / .4); s.add(w); s.position.set(x, r, z); this.root.add(s); return [s, w]; }); this.stuur = doe('stuur', new THREE.Group()); this.stuur.position.set(.32, .93, .16); this.stuur.rotation.order = 'XYZ'; this.root.add(this.stuur);
  }
  zet(x, z, yaw) { this.p.set(x, this.W.t.y(x, z) + CM + .03, z); this.W.t.normaal(x, z, n, 1); this.q.setFromAxisAngle(a.set(0, 1, 0), yaw); dq.setFromUnitVectors(a.set(0, 1, 0), n); this.q.premultiply(dq); this.v.set(0, 0, 0); this.w.set(0, 0, 0); this.slaap = false; this.stil = 0; this.om = 0; this.doel = null; this.beeld(0); }
  get yaw() { fw.set(0, 0, 1).applyQuaternion(this.q); return Math.atan2(fw.x, fw.z); }
  // plek op de buggy (lokaal, y vanaf de grond) naar de wereld
  punt(x, y, z, o) { return o.set(x, y - CM, z).applyQuaternion(this.q).add(this.p); }
  duw(k, f) { F.add(f); T.add(c.copy(k).sub(this.p).cross(f)); }
  stap(dt, inp) {
    const t = this.W.t, q = this.q, v = this.v, w = this.w, bestuurd = !!inp; if (bestuurd) this.slaap = false; if (this.slaap) return; up.set(0, 1, 0).applyQuaternion(q); fw.set(0, 0, 1).applyQuaternion(q); rt.set(1, 0, 0).applyQuaternion(q); F.set(0, -9.81 * M, 0); T.set(0, 0, 0);
    const vf = this.sp = v.dot(fw), sn = v.length(), gas = inp ? inp.gas : 0, rem = inp ? inp.rem : .25, hand = inp ? inp.hand : 0, sm = .56 / (1 + Math.pow(Math.abs(vf) / 13, 1.5)); this.st += (cl(inp ? -inp.stuur : 0, -1, 1) * sm - this.st) * damp(9, dt); this.gas = gas; let op = 0, slip = 0;
    for (let i = 0; i < 4; i++) {
      const [wx, wz] = WIEL[i], s = this.wielen[i]; this.punt(wx, HP, wz, a); let L = HP; if (up.y > .15) { for (let k = 0; k < 3; k++) L = (a.y - t.y(a.x - up.x * L, a.z - up.z * L)) / up.y; L = cl(L, .2, 9); } else L = 9; let k = HP + ST - L; if (k <= 0) { s.c = 0; s.op = false; s.slip *= .9; s.t = HP + ST; continue; }
      k = Math.min(k, .42); op++; s.op = true; s.c = k; s.t = HP + ST - k; b.copy(a).addScaledVector(up, -L); const hrd = this.W.hard(b.x, b.z); t.normaal(b.x, b.z, n); c.copy(b).sub(this.p); g.copy(w).cross(c).add(v);      // snelheid van het raakpunt
      const vn = g.dot(n), N = cl(K * k - DM * vn + (k > .29 ? 52000 * (k - .29) : 0), 0, 15000); this.duw(b, a.copy(n).multiplyScalar(N)); if (N > 9000) this.klap = Math.max(this.klap, (N - 9000) / 6000);
      const sa = i < 2 ? this.st : 0, f = a.copy(fw).multiplyScalar(Math.cos(sa)).addScaledVector(rt, Math.sin(sa)); f.addScaledVector(n, -f.dot(n)).normalize(); const z = V3.copy(n).cross(f), vl = g.dot(z), vv = g.dot(f), mu = (i < 2 ? .92 : .84) * (1 + .28 * hrd) * (hand && i > 1 ? .42 : 1), max = mu * N;
      let lat = -vl * M / 4 * 15, lon = 0; const kracht = gas * (vv < -1 ? 5200 : 5600 * cl(1 - vf / (24 + 5 * hrd), 0, 1)) * (i < 2 ? .42 : .58) / 2, terug = rem && vf < 1.2 && bestuurd && !gas ? -rem * 2300 * cl(1 + vf / 7, 0, 1) / 2 * (i > 1 ? 1 : .4) : 0; lon = kracht + terug; if (rem && !terug) lon -= Math.sign(vv) * Math.min(Math.abs(vv) * M / 4 * 20, rem * 2600); if (hand && i > 1) lon -= Math.sign(vv) * Math.min(Math.abs(vv) * 900, 1500); lon -= vv * (20 - 11 * hrd); if (!gas && !rem) lon -= vv * 14;
      const tot = Math.hypot(lat, lon); s.slip += (cl(Math.abs(vl) / 4 + (tot > max ? (tot - max) / max * .5 : 0) + (gas ? .12 : 0), 0, 1) - s.slip) * .1; slip += s.slip; if (tot > max) { lat *= max / tot; lon *= max / tot; } b.addScaledVector(up, .27); this.duw(b, a.copy(f).multiplyScalar(lon).addScaledVector(z, lat)); s.rot += (i > 1 && gas && s.slip > .5 ? Math.max(vv, vf + 5) : vv) * dt / WIEL[i][2];
    }
    // kooirol en bodem tegen het zand
    for (const [x, y, z] of BOTS) { this.punt(x, y, z, a); const d = t.y(a.x, a.z) - a.y; if (d <= 0) continue; t.normaal(a.x, a.z, n); c.copy(a).sub(this.p); g.copy(w).cross(c).add(v); const vn = g.dot(n), N = Math.max(0, 42000 * Math.min(d, .25) - 1700 * vn); g.addScaledVector(n, -vn); const l = g.length(); b.copy(n).multiplyScalar(N); if (l > .02) b.addScaledVector(g, -Math.min(.55 * N, l * 500) / l); this.duw(a, b); if (vn < -4) this.klap = Math.max(this.klap, -vn / 9); }
    F.addScaledVector(v, -.95 * sn); if (!op) { T.addScaledVector(w, -260); if (inp) { T.addScaledVector(rt, (inp.gas - inp.rem) * -190); T.addScaledVector(fw, inp.stuur * 300); } this.lucht += dt; } else { T.addScaledVector(up, -w.dot(up) * 240); T.addScaledVector(fw, -w.dot(fw) * 260); }
    if (up.y > .35 && op) T.addScaledVector(c.copy(up).cross(a.set(0, 1, 0)), op < 3 ? 900 : 300); v.addScaledVector(F, dt / M); iq.copy(q).invert(); T.applyQuaternion(iq); T.x /= IX; T.y /= IY; T.z /= IZ; T.applyQuaternion(q); w.addScaledVector(T, dt); const wl = w.length(); if (wl > 9) w.multiplyScalar(9 / wl); this.p.addScaledVector(v, dt); dq.set(w.x * dt / 2, w.y * dt / 2, w.z * dt / 2, 0).multiply(q); q.x += dq.x; q.y += dq.y; q.z += dq.z; q.w += dq.w; q.normalize(); this.op = op; this.slip = slip / 4;
    this.botsen(); { const y = t.y(this.p.x, this.p.z) + .12; if (this.p.y < y) { this.p.y = y; if (v.y < 0) v.y = 0; } } if (up.y < .3 && sn < 2.2) this.om += dt; else this.om = Math.max(0, this.om - dt); if (!bestuurd && sn < .12 && op > 2) { this.stil += dt; if (this.stil > .8) { this.slaap = true; v.set(0, 0, 0); w.set(0, 0, 0); } } else this.stil = 0;
  }
  // palmen, muren, rotsen en elkaar
  botsen() {
    for (const z of [.95, -.85]) { this.punt(0, .7, z, a); const y0 = a.y - .5;
      for (const [x0, z0, x1, z1, r, h] of this.W.dichtbij(this.p.x, this.p.z)) { if (y0 > h) continue; const dx = x1 - x0, dz = z1 - z0, l2 = dx * dx + dz * dz, k = l2 ? cl(((a.x - x0) * dx + (a.z - z0) * dz) / l2, 0, 1) : 0, ex = a.x - x0 - dx * k, ez = a.z - z0 - dz * k, d = Math.hypot(ex, ez), m = r + .80; if (d < m && d > 1e-4) this.stoot(ex / d, ez / d, m - d, z); }
      for (const o of this.W.buggies) { if (o === this) continue; for (const zz of [.95, -.85]) { o.punt(0, .7, zz, b); const ex = a.x - b.x, ez = a.z - b.z, d = Math.hypot(ex, ez); if (d < 1.62 && d > 1e-4 && Math.abs(a.y - b.y) < 1.6) { const s = this.stoot(ex / d, ez / d, (1.62 - d) * .6, z, o.v); if (s > .3 && !o.doel) { o.slaap = false; o.v.x -= ex / d * s * .7; o.v.z -= ez / d * s * .7; } this.W.tik?.(this, o, s); } } } }
  }
  stoot(nx, nz, d, z, ov) { const v = this.v; this.p.x += nx * d; this.p.z += nz * d; const vn = (v.x - (ov ? ov.x : 0)) * nx + (v.z - (ov ? ov.z : 0)) * nz; if (vn < 0) { const j = vn * (ov ? .7 : 1.25); v.x -= nx * j; v.z -= nz * j; fw.set(0, 0, 1).applyQuaternion(this.q); this.w.y += (nx * fw.z - nz * fw.x) * -j * .35 * Math.sign(z) * -1; this.klap = Math.max(this.klap, -vn / 9); } return Math.max(0, -vn); }
  // buggy van een ander: vloeiend naar de laatst ontvangen stand
  volg(dt) { const d = this.doel; if (!d) return; d.t += dt; const e = Math.min(d.t, .35); a.copy(d.p).addScaledVector(d.v, e); const f = a.distanceTo(this.p) > 6 ? 1 : damp(11, dt); this.p.lerp(a, f); this.q.slerp(d.q, f); this.v.copy(d.v); this.st += (d.s - this.st) * f; fw.set(0, 0, 1).applyQuaternion(this.q); up.set(0, 1, 0).applyQuaternion(this.q); this.sp = this.v.dot(fw); this.gas = d.g; this.op = 0; for (let i = 0; i < 4; i++) { const s = this.wielen[i], [wx, wz, r] = WIEL[i]; this.punt(wx, HP, wz, a); const L = up.y > .15 ? (a.y - this.W.t.y(a.x, a.z)) / up.y : 9; s.op = L < HP + ST; s.t = cl(L, HP - .28, HP + ST); s.rot += this.sp * dt / r; s.slip = s.op ? cl(this.v.length() / 30 + this.gas * .2, 0, 1) : 0; if (s.op) this.op++; } this.slip = .2; }
  beeld(dt) {
    this.root.position.copy(this.p).addScaledVector(up.set(0, 1, 0).applyQuaternion(this.q), -CM); this.root.quaternion.copy(this.q); const t = performance.now() / 1000; this.kast.position.y = this.zit[0] ? Math.sin(t * 70) * .0015 : 0;
    this.wm.forEach(([s, w], i) => { const d = this.wielen[i], [x, , r] = WIEL[i]; s.position.y += ((HP - d.t) + r - s.position.y) * (dt ? damp(30, dt) : 1); s.rotation.y = i < 2 ? this.st : 0; w.rotation.x = x > 0 ? d.rot : -d.rot; }); this.stuur.rotation.set(.5, 0, 0); this.stuur.rotateZ(-this.st * 3.2);
  }
}
const V3 = V();
