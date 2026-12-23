// Botsen en rondkijken met afstandskaarten van 10 cm
export class Nav {
  constructor(pk) { const g = k => { const r = pk.data.raw[k]; return { o: r.o, st: r.st, h: r.shape[0], w: r.shape[1], d: new Uint8Array(pk.ab, pk.base + r.at[0], r.at[1]) }; }; this.walk = g('walk'); this.cam = g('cam'); this.stair = pk.data.stair; this.round = []; }
  dist(g, x, z) { const u = (x - g.o[0]) / g.st, v = (z - g.o[1]) / g.st, i = Math.floor(u), j = Math.floor(v); if (i < 0 || j < 0 || i >= g.w - 1 || j >= g.h - 1) return -1; const a = u - i, b = v - j, n = j * g.w + i, d = g.d; return ((d[n] * (1 - a) + d[n + 1] * a) * (1 - b) + (d[n + g.w] * (1 - a) + d[n + g.w + 1] * a) * b - 128) / 100; }
  grad(g, x, z) { const e = .06, a = this.dist(g, x + e, z) - this.dist(g, x - e, z), b = this.dist(g, x, z + e) - this.dist(g, x, z - e), l = Math.hypot(a, b) || 1; return [a / l, b / l]; }
  // schuift langs muren; round = lopende mensen {x, z, r}
  move(p, dx, dz, r = .27, self = null) {
    const n = Math.max(1, Math.ceil(Math.hypot(dx, dz) / .08));
    for (let s = 0; s < n; s++) {
      let x = p.x + dx / n, z = p.z + dz / n;
      for (const c of this.round) { if (c === self) continue; const ex = x - c.x, ez = z - c.z, l = Math.hypot(ex, ez), m = r + c.r; if (l < m && l > 1e-4) { x = c.x + ex / l * m; z = c.z + ez / l * m; } }
      for (let k = 0; k < 4; k++) { const d = this.dist(this.walk, x, z); if (d >= r) break; const [a, b] = this.grad(this.walk, x, z); x += a * (r - d); z += b * (r - d); }
      if (this.dist(this.walk, x, z) > r * .6) { p.x = x; p.z = z; }
    }
    return p;
  }
  gy(x, z) { const s = this.stair; return s && x > 1.15 && x < 3.65 && z < s.z0 ? Math.min(s.n, Math.max(0, Math.ceil((s.z0 - z) / s.run))) * s.rise : 0; }
  // vloeiend: helling in plaats van treden (voor camera en lopen)
  gys(x, z) { const s = this.stair; return s && x > 1.1 && x < 3.7 ? Math.min(s.n, Math.max(0, (s.z0 - z) / s.run + .5)) * s.rise : 0; }
  // hoe ver kan de camera naar achteren
  ray(x, z, dx, dz, max, r = .2) { let t = 0; while (t < max) { const d = this.dist(this.cam, x + dx * t, z + dz * t) - r; if (d < .01) return Math.max(0, t - .02); t += Math.max(d * .8, .04); } return max; }
}
