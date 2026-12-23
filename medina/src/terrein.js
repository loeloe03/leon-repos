// De duinen: hoogtekaart van 1 x 1 km, getekend in blokken van 64 m met vier niveaus van detail
import * as THREE from 'three';
import { G as W } from './world.js';

export const N = 1024, O = -512, C = 64;
const cl = (x, a, b) => Math.min(b, Math.max(a, x));

// ribbels in het zand: naadloos tegeltje met normaal (rg) en korrel (b)
function ribbels(S = 512) {
  const h = new Float32Array(S * S), d = new Uint8Array(S * S * 4), T = Math.PI * 2 / S; let s = 7; const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647, g = Array.from({ length: 9 }, () => [1 + (rnd() * 4 | 0), 1 + (rnd() * 4 | 0), rnd() * 6.3, .25 + rnd() * .55]);
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { let w = 0, a = 0; g.forEach(([i, j, p, k], n) => { const v = Math.sin((x * i * (n & 1 ? -1 : 1) + y * j) * T + p) * k; n < 6 ? w += v : a += v; }); const t = ((y * 23 * T + w * 1.15) / (Math.PI * 2)) % 1, f = t < 0 ? t + 1 : t, r = f < .68 ? f / .68 : (1 - f) / .32; h[y * S + x] = r * r * (3 - 2 * r) * (.75 + .25 * a); }
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { const o = y * S + x, gx = h[y * S + (x + 1) % S] - h[y * S + (x + S - 1) % S], gy = h[((y + 1) % S) * S + x] - h[((y + S - 1) % S) * S + x]; d[o * 4] = cl(128 - gx * 330, 0, 255); d[o * 4 + 1] = cl(128 - gy * 330, 0, 255); d[o * 4 + 2] = 255 * rnd(); d[o * 4 + 3] = 255 * h[o]; }
  const t = new THREE.DataTexture(d, S, S); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true; return t;
}

export class Terrein {
  constructor(pk, A, level) {
    const R = pk.data.raw, u8 = k => new Uint8Array(pk.ab, pk.base + R[k].at[0], R[k].at[1]), a = u8('hlaag'), b = u8('hhoog'), H = this.H = new Float32Array(N * N), I = new Int32Array(N * N); this.schans = pk.data.schans; this.z4 = u8('zon4');
    for (let j = 0, o = 0; j < N; j++) for (let i = 0; i < N; i++, o++) { const u = a[o] | b[o] << 8, r = u & 1 ? -(u + 1) / 2 : u / 2; I[o] = r + (j && i ? I[o - 1] + I[o - N] - I[o - N - 1] : i ? I[o - 1] : j ? I[o - N] : 0); H[o] = I[o] / 100; }
    const nd = new Uint8Array(N * N * 4); for (let j = 0, o = 0; j < N; j++) for (let i = 0; i < N; i++, o++) { const x = (H[j * N + Math.min(N - 1, i + 1)] - H[j * N + Math.max(0, i - 1)]) / 2, z = (H[Math.min(N - 1, j + 1) * N + i] - H[Math.max(0, j - 1) * N + i]) / 2, l = 1 / Math.hypot(x, 1, z); nd[o * 4] = 127.5 - x * l * 127; nd[o * 4 + 1] = 127.5 - z * l * 127; nd[o * 4 + 2] = 127.5 + l * 127; nd[o * 4 + 3] = 255; }
    const tH = new THREE.DataTexture(H, N, N, THREE.RedFormat, THREE.FloatType); tH.internalFormat = 'R32F'; tH.needsUpdate = true; const tN = new THREE.DataTexture(nd, N, N); tN.minFilter = THREE.LinearMipmapLinearFilter; tN.magFilter = THREE.LinearFilter; tN.generateMipmaps = true; tN.anisotropy = 4; tN.needsUpdate = true;
    this.U = { tH: { value: tH }, tN: { value: tN }, tZ: { value: A.tex('woestijn/zand', 0) }, tG: { value: A.tex('woestijn/grond', 0) }, tR: { value: ribbels() } }; for (const k of ['tZ', 'tG']) { this.U[k].value.flipY = false; this.U[k].value.needsUpdate = true; }
    const m = this.mat = new THREE.MeshStandardMaterial({ roughness: .96, metalness: 0 });
    m.onBeforeCompile = s => {
      Object.assign(s.uniforms, W, this.U);
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform highp sampler2D tH; varying vec3 vW;').replace('#include <begin_vertex>', `vec2 gp = modelMatrix[3].xz + position.xz + 512.; ivec2 ip = ivec2( gp + .5 ); ip = abs( ip ); ip = min( ip, 2046 - ip ); vec3 transformed = vec3( position.x, texelFetch( tH, ip, 0 ).r + position.y, position.z ); vW = ( modelMatrix * vec4( transformed, 1. ) ).xyz;`);
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
        uniform sampler2D tN, tZ, tG, tR; uniform vec4 uHaze; uniform float uTime; varying vec3 vW; vec3 wN; vec4 zd; float hrd;`)
        .replace('#include <color_fragment>', `vec2 q = ( vW.xz + 512. ) / 1024.; float ds = length( vViewPosition ); zd = texture2D( tZ, q + .5 / 2048. ); vec3 gr = texture2D( tG, q + .5 / 1024. ).rgb; hrd = smoothstep( .2, .8, zd.b ); wN = normalize( texture2D( tN, q + .5 / 1024. ).xzy * 2. - 1. );
          vec4 r1 = texture2D( tR, vW.xz * .42 ), r2 = texture2D( tR, mat2( .83, .55, -.55, .83 ) * vW.xz * .113 + .3 ); float fd = exp( - ds * .045 ), f2 = exp( - ds * .012 ), vl = 1. - hrd * .8;
          wN = normalize( wN + vec3( r1.x - .5, 0., r1.y - .5 ) * fd * vl * .62 + vec3( r2.x - .5, 0., r2.y - .5 ) * f2 * vl * .34 );
          float gk = texture2D( tR, vW.xz * 1.9 ).b, mv = texture2D( tR, vW.xz * .0131 ).a * .6 + texture2D( tR, vW.zx * .031 + .4 ).a * .4;
          vec3 zand = mix( vec3( .52, .275, .125 ), vec3( .64, .385, .205 ), mv ) * ( .93 + .14 * mix( .5, gk, fd ) ) * ( .90 + .16 * mix( .5, r1.a, fd * vl ) ), hard = mix( vec3( .47, .29, .165 ), vec3( .56, .37, .225 ), r2.a ), zout = vec3( .74, .69, .60 ) * ( .86 + .2 * texture2D( tR, vW.xz * .21 ).a );
          zand = mix( zand, hard, hrd * .75 ); zand = mix( zand, zout, smoothstep( .3, .8, gr.r ) ); zand = mix( zand, vec3( .20, .19, .085 ) * ( .7 + .6 * gk ), smoothstep( .45, .95, gr.g ) * smoothstep( .35, .65, r2.a * .6 + mv * .5 ) * .75 );
          float nat = smoothstep( 1.95, 1.60, vW.y ) * step( .2, gr.g ) + smoothstep( .55, .0, vW.y ) * step( 420., vW.z ); zand *= 1. - .5 * clamp( nat, 0., 1. ); diffuseColor.rgb = zand;`)
        .replace('#include <normal_fragment_maps>', 'normal = normalize( ( viewMatrix * vec4( wN, 0. ) ).xyz );')
        .replace('#include <lights_fragment_begin>', 'float sv = zd.r;\n' + THREE.ShaderChunk.lights_fragment_begin.replace('getDirectionalLightInfo( directionalLight, directLight );', 'getDirectionalLightInfo( directionalLight, directLight ); directLight.color *= sv;') + '\n irradiance += mix( vec3( 1.02, .66, .38 ), vec3( 1.02, 1.36, 2.10 ), wN.y * .5 + .5 ) * ( .30 + .70 * zd.g );')
        .replace('#include <opaque_fragment>', '{ float hz = 1. - exp( - ds * uHaze.w ); outgoingLight = mix( outgoingLight, uHaze.rgb, hz ); }\n#include <opaque_fragment>');
    };
    this.root = new THREE.Group(); this.lod = [64, 32, 16, 8].map(n => this.rooster(n)); this.d = [[70, 150, 300], [95, 200, 400], [130, 270, 520]][level]; this.ch = [];
    for (let j = -3; j < 16; j++) for (let i = -3; i < 19; i++) { const me = new THREE.Mesh(this.lod[3], m); me.position.set(O + i * C, 0, O + j * C); me.receiveShadow = true; me.matrixAutoUpdate = false; me.updateMatrix(); this.root.add(me); this.ch.push(me); }
  }
  rooster(n) {      // n x n vakken plus een neerhangende rand tegen kieren
    const s = C / n, w = n + 3, p = new Float32Array(w * w * 3), ix = []; for (let j = 0, o = 0; j < w; j++) for (let i = 0; i < w; i++) { const a = cl(i - 1, 0, n), b = cl(j - 1, 0, n), r = i === 0 || j === 0 || i === w - 1 || j === w - 1; p[o++] = a * s; p[o++] = r ? -1.2 * s : 0; p[o++] = b * s; }
    for (let j = 0; j < w - 1; j++) for (let i = 0; i < w - 1; i++) { const a = j * w + i; ix.push(a, a + w, a + 1, a + 1, a + w, a + w + 1); } const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(p.length).map((_, i) => i % 3 === 1 ? 1 : 0), 3)); g.setIndex(ix); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(C / 2, 18, C / 2), 56); return g;
  }
  update(c) { for (const m of this.ch) { const p = m.position, d = Math.hypot(Math.max(p.x - c.x, 0, c.x - p.x - C), Math.max(p.z - c.z, 0, c.z - p.z - C)); m.geometry = this.lod[d < 1 || d < this.d[0] ? 0 : d < this.d[1] ? 1 : d < this.d[2] ? 2 : 3]; } }
  // hoogte van het zand, en van zand of schans
  h(x, z) { const u = cl(x - O, 0, N - 1.001), v = cl(z - O, 0, N - 1.001), i = u | 0, j = v | 0, a = u - i, b = v - j, o = j * N + i, H = this.H; return (H[o] * (1 - a) + H[o + 1] * a) * (1 - b) + (H[o + N] * (1 - a) + H[o + N + 1] * a) * b; }
  y(x, z) { let y = this.h(x, z); for (const [sx, sz, a, w, l, hh, y0] of this.schans) { const dx = x - sx, dz = z - sz; if (dx * dx + dz * dz > 40) continue; const s = Math.sin(a), c = Math.cos(a), lx = dx * c - dz * s, lz = dx * s + dz * c; if (Math.abs(lx) < w / 2 && Math.abs(lz) < l / 2) y = Math.max(y, y0 + hh * Math.pow(lz / l + .5, 1.45)); } return y; }
  normaal(x, z, o, e = .35) { return o.set(this.y(x - e, z) - this.y(x + e, z), 2 * e, this.y(x, z - e) - this.y(x, z + e)).normalize(); }
  zon(x, z) { const i = cl((x - O) / 4 | 0, 0, 255), j = cl((z - O) / 4 | 0, 0, 255); return this.z4[j * 256 + i] / 255; }
}

// licht op personages: hemel van boven, gloed van het zand van onderen
export class DuinLicht {
  constructor(t) { this.t = t; const d = new THREE.Data3DTexture(t.z4, 256, 256, 1); d.format = THREE.RedFormat; d.minFilter = d.magFilter = THREE.LinearFilter; d.unpackAlignment = 1; d.needsUpdate = true; this.tex = d; this.o = new THREE.Vector4(O, O, 1 / N, 1 / N); }
  bind(CG) { CG.tSun.value = this.tex; CG.uSunO.value.copy(this.o); CG.uSunOn.value = 1; }
  sample(x, z, out, k = 1) { const s = .35 + .65 * this.t.zon(x, z), g = [1.55 * s + .12, .86 * s + .12, .42 * s + .14], h = [1.15, 1.5, 2.3]; for (let i = 0; i < 12; i++) { const q = i % 6, a = q === 2 ? 1 : q === 3 ? 0 : i < 6 ? .42 : .52; out[i].setRGB((h[0] * a + g[0] * (1 - a)) * k, (h[1] * a + g[1] * (1 - a)) * k, (h[2] * a + g[2] * (1 - a)) * k); } }
}
