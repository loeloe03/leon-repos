// Licht op personages: omgevingskubus (6 richtingen, onder- en bovenlijf) en zonzicht uit een 3D-raster,
// allebei uit dezelfde raytrace als de muren. Zo wordt Marco blauw aangestraald in de blauwe steeg.
import * as THREE from 'three';

export const LK = 6;
export const CG = { tSun: { value: null }, uSunO: { value: new THREE.Vector4(0, 0, 1, 1) }, uSunOn: { value: 1 }, uSpRef: { value: 1.6 }, uFl: { value: new THREE.Vector4(0, 0, 0, 0) } };

const PARS = `uniform vec3 uPr[12]; uniform sampler3D tSun; uniform vec4 uSunO; uniform float uSunOn, uGy, uEk, uSpRef; uniform vec4 uFl;
vec3 cubeE( const in vec3 n, const in float h ) { vec3 s = n * n; int a = n.x < 0. ? 1 : 0, b = n.y < 0. ? 3 : 2, c = n.z < 0. ? 5 : 4; return mix( s.x * uPr[a] + s.y * uPr[b] + s.z * uPr[c], s.x * uPr[a + 6] + s.y * uPr[b + 6] + s.z * uPr[c + 6], h ); }`;
export const strip = s => { const o = s.replace(/irradiance \+= getIBLIrradiance[^;]*;/g, ''); if (o === s) throw Error('three.js-chunk gewijzigd'); return o; };

// maakt een bestaand personage-materiaal gevoelig voor het gebakken licht
export function relight(m, U, ek = 1) {
  const old = m.onBeforeCompile, key = m.customProgramCacheKey ? m.customProgramCacheKey() : '', e = { value: ek }; m.userData.uEk = e;
  m.onBeforeCompile = (s, r) => {
    old?.call(m, s, r); Object.assign(s.uniforms, CG, U, { uEk: e });
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\n' + PARS)
      .replace('#include <lights_fragment_begin>', `vec3 wP = cameraPosition - ( vec4( vViewPosition, 0. ) * viewMatrix ).xyz, wN = inverseTransformDirection( normal, viewMatrix ); float wH = wP.y - uGy;
        vec3 sP = wP + wN * .06; float sunV = uSunOn * ( uSunOn > 0. ? texture( tSun, vec3( ( sP.xz - uSunO.xy ) * uSunO.zw, ( ( wH - .06 ) / .4725 + .5 ) * .2 ) ).r : 0. );
        ` + THREE.ShaderChunk.lights_fragment_begin.replace('getDirectionalLightInfo( directionalLight, directLight );', 'getDirectionalLightInfo( directionalLight, directLight ); directLight.color *= sunV;')
        + `\n { vec3 pE = cubeE( wN, smoothstep( .25, 1.55, wH ) ); irradiance += pE * uEk; if ( uFl.w > 0. ) { vec3 fd = uFl.xyz - wP; float f2 = dot( fd, fd ); irradiance += uFl.w * vec3( 1., .93, .8 ) * max( dot( wN, fd ) / sqrt( f2 ) * .8 + .2, 0. ) / ( 1. + f2 * .5 ); } }`)
      .replace('#include <lights_fragment_maps>', strip(THREE.ShaderChunk.lights_fragment_maps) + '\n #if defined( RE_IndirectSpecular )\n radiance *= clamp( dot( irradiance, vec3( .333 ) ) / uSpRef, .02, 1.7 );\n #endif');
  };
  m.customProgramCacheKey = () => 'L' + key; return m;
}

export class Probes {
  constructor(pk) {
    const R = pk.data.raw, g = k => { const r = R[k]; return { ...r, d: new Uint8Array(pk.ab, pk.base + r.at[0], r.at[1]) }; }; this.p = g('probe'); this.stair = pk.data.stair; this.l = R.probel ? g('probel') : null; this.nk = this.l ? .25 : 1;
    if (R.sun) { const s = g('sun'), [d, h, w] = s.shape, t = new THREE.Data3DTexture(s.d, w, h, d); t.format = THREE.RedFormat; t.type = THREE.UnsignedByteType; t.minFilter = t.magFilter = THREE.LinearFilter; t.unpackAlignment = 1; t.needsUpdate = true; this.tSun = t; this.sunO = new THREE.Vector4(s.o[0] - s.st / 2, s.o[1] - s.st / 2, 1 / (w * s.st), 1 / (h * s.st)); this.s = s; }
  }
  bind() { CG.tSun.value = this.tSun || null; if (this.sunO) CG.uSunO.value.copy(this.sunO); CG.uSunOn.value = this.tSun ? 1 : 0; }
  // 12 kleuren op (x, z): bilineair tussen de peilpunten
  sample(x, z, out, k = 1, lamps = null) {
    const { shape: [H, nz, nx], d, o, st } = this.p, fx = Math.min(nx - 1.001, Math.max(0, (x - o[0]) / st)), fz = Math.min(nz - 1.001, Math.max(0, (z - o[1]) / st)), i = fx | 0, j = fz | 0, a = fx - i, b = fz - j, w = [(1 - a) * (1 - b), a * (1 - b), (1 - a) * b, a * b];
    for (let h = 0; h < 2; h++) for (let q = 0; q < 6; q++) { let r = 0, g = 0, l = 0; for (let e = 0; e < 4; e++) { const n = (((Math.min(h, H - 1) * nz + j + (e >> 1)) * nx + i + (e & 1)) * 6 + q) * 3, x0 = d[n] / 255, y0 = d[n + 1] / 255, z0 = d[n + 2] / 255; r += w[e] * x0 * x0; g += w[e] * y0 * y0; l += w[e] * z0 * z0; } const e6 = LK * k * this.nk, c = out[h * 6 + q].setRGB(r * e6, g * e6, l * e6); if (this.l && lamps) for (let i3 = 0; i3 < 3; i3++) { let s = 0; for (let e = 0; e < 4; e++) { const v = this.l.d[(((Math.min(h, H - 1) * nz + j + (e >> 1)) * nx + i + (e & 1)) * 6 + q) * 3 + i3] / 255; s += w[e] * v * v; } const L = lamps[i3]; c.r += s * L.r * k; c.g += s * L.g * k; c.b += s * L.b * k; } }
  }
  sunAt(x, y, z) { const s = this.s; if (!s) return 0; const [D, h, w] = s.shape, i = Math.round((x - s.o[0]) / s.st), j = Math.round((z - s.o[1]) / s.st), k = Math.max(0, Math.min(D - 1, Math.round((y - .06) / .4725))); return i < 0 || j < 0 || i >= w || j >= h ? 1 : s.d[(k * h + j) * w + i] / 255; }
}

export const lightUniforms = () => ({ uPr: { value: Array.from({ length: 12 }, () => new THREE.Color(1, 1, 1)) }, uGy: { value: 0 } });

// zachte contactschaduw onder voeten en lijf
export class Contact {
  constructor(n) {
    const m = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, vertexShader: 'attribute float aK; varying vec2 p; varying float k; void main() { p = position.xz * 2.; k = aK; gl_Position = projectionMatrix * viewMatrix * instanceMatrix * vec4( position, 1. ); }', fragmentShader: 'varying vec2 p; varying float k; void main() { float r = 1. - min( dot( p, p ), 1. ); gl_FragColor = vec4( .02, .015, .01, r * r * k ); }' });
    const g = new THREE.PlaneGeometry(1, 1); g.rotateX(-Math.PI / 2); this.k = new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 1); g.setAttribute('aK', this.k); this.mesh = new THREE.InstancedMesh(g, m, n * 3); this.mesh.frustumCulled = false; this.mesh.renderOrder = 2; this.M = new THREE.Matrix4(); this.Q = new THREE.Quaternion(); this.v = new THREE.Vector3(); this.s = new THREE.Vector3(); this.n = n; this.up = new THREE.Vector3(0, 1, 0);
  }
  update(ps, gy) {
    let i = 0; const put = (x, z, y, a, sx, sz, k) => { this.M.compose(this.v.set(x, y + .012, z), this.Q.setFromAxisAngle(this.up, a), this.s.set(sx, 1, sz)); this.mesh.setMatrixAt(i, this.M); this.k.array[i++] = k; };
    for (const p of ps.slice(0, this.n)) { const o = p.root, on = o.visible && !p.noGround, a = o.rotation.y; put(o.position.x, o.position.z, gy(o.position.x, o.position.z), a, 1.15, .95, on ? .34 : 0); for (const s of 'LR') { const b = p.B['toe' + s].matrixWorld.elements, f = p.B['foot' + s].matrixWorld.elements, x = (b[12] + f[12]) / 2, z = (b[14] + f[14]) / 2, y = gy(x, z), h = Math.max(0, Math.min(b[13], f[13]) - y - .06); put(x, z, y, a, .24, .42, on ? .62 * Math.exp(-h * 9) : 0); } }
    this.mesh.count = i; this.mesh.instanceMatrix.needsUpdate = true; this.k.needsUpdate = true;
  }
}
