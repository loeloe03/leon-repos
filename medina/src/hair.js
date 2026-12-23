// Haar van losse strengen: groeit bij het laden uit een paar honderd gidslokken.
// Iedere streng is een lint dat in de vertexshader naar de camera draait (dus nooit op zijn kant staat)
// en belicht wordt met een Kajiya-Kay-achtig model: langgerekte glans dwars op het haar + gouden tegenlicht.
import * as THREE from 'three';

const rnd = seed => { let s = seed >>> 0 || 1; return () => ((s = Math.imul(s ^ s >>> 15, 1 | s) + 0x6D2B79F5 | 0, ((s ^ s >>> 14) >>> 0) / 4294967296)); };

export function growHair(ab, base, g, o = {}) {
  const { n, m } = g, per = o.per ?? g.per ?? 14, rad = g.rad ?? .012, clump = g.clump ?? .3, segs = o.segs ?? g.segs ?? 6, frizz = g.frizz ?? .0012;
  const q = new Uint16Array(ab, base + g.p.at[0], g.p.at[1]), nn = new Int8Array(ab, base + g.nn[0], g.nn[1]);
  const P = new Float32Array(n * m * 3); for (let i = 0; i < P.length; i++) P[i] = g.p.lo[i % 3] + q[i] / 65535 * g.p.s[i % 3];
  const R = rnd(g.seed ?? 7), tot = n * per, nv = segs * 2 + 1, pos = new Float32Array(tot * nv * 3), nor = new Int8Array(tot * nv * 4), tan = new Int8Array(tot * nv * 4), col = new Uint8Array(tot * nv * 4), idx = new Uint32Array(tot * (segs * 2 - 1) * 3);
  // willekeurige volgorde: een deel tekenen geeft dan overal evenveel haar (LOD)
  const ord = new Uint32Array(tot); for (let i = 0; i < tot; i++) ord[i] = i; for (let i = tot - 1; i > 0; i--) { const j = R() * (i + 1) | 0, t = ord[i]; ord[i] = ord[j]; ord[j] = t; }
  const v = (i, k, c) => P[(i * m + k) * 3 + c], cols = g.cols, A = [0, 0, 0], B = [0, 0, 0], cur = new Float32Array((segs + 1) * 3), nrm = new Float32Array((segs + 1) * 3);
  let ip = 0, ii = 0;
  for (let s = 0; s < tot; s++) {
    const i = ord[s] / per | 0; let nx = nn[i * m * 4] / 127, ny = nn[i * m * 4 + 1] / 127, nz = nn[i * m * 4 + 2] / 127;
    let dx = v(i, m - 1, 0) - v(i, 0, 0), dy = v(i, m - 1, 1) - v(i, 0, 1), dz = v(i, m - 1, 2) - v(i, 0, 2);
    // raakvlak van de schedel
    let ax = dy * nz - dz * ny, ay = dz * nx - dx * nz, az = dx * ny - dy * nx, l = Math.hypot(ax, ay, az) || 1; ax /= l; ay /= l; az /= l;
    const bx = ny * az - nz * ay, by = nz * ax - nx * az, bz = nx * ay - ny * ax;
    const ed = nn[i * m * 4 + 3] / 127, r = Math.sqrt(R()) * rad * (1 + .5 * ed), a = R() * 6.283, ca = Math.cos(a) * r, sa = Math.sin(a) * r, lf = .72 + .28 * Math.sqrt(R()), stray = R() < (g.stray ?? .05) ? 2.6 : 1;
    const f1 = R() * 6.283, f2 = R() * 6.283, w1 = 3 + R() * 5, w2 = 3 + R() * 5, len = Math.hypot(dx, dy, dz);
    for (let k = 0; k <= segs; k++) {
      const t = k / segs * lf, u = t * (m - 1), j = Math.min(m - 2, u | 0), f = u - j, c = (1 + (clump * stray - 1) * Math.pow(t, .75)), fr = frizz * stray * t;
      // Catmull-Rom over de gids
      for (let e = 0; e < 3; e++) {
        const p0 = v(i, Math.max(0, j - 1), e), p1 = v(i, j, e), p2 = v(i, j + 1, e), p3 = v(i, Math.min(m - 1, j + 2), e);
        cur[k * 3 + e] = p1 + .5 * f * (p2 - p0 + f * (2 * p0 - 5 * p1 + 4 * p2 - p3 + f * (3 * (p1 - p2) + p3 - p0)));
        nrm[k * 3 + e] = nn[(i * m + j) * 4 + e] / 127;
      }
      const s1 = ca * c + Math.sin(f1 + t * w1) * fr, s2 = sa * c + Math.sin(f2 + t * w2) * fr;
      cur[k * 3] += ax * s1 + bx * s2; cur[k * 3 + 1] += ay * s1 + by * s2; cur[k * 3 + 2] += az * s1 + bz * s2;
      // schuine doorsnede van de lok: normaal waaiert mee met de plek in de lok
      const h = .55 / rad; nrm[k * 3] += (ax * s1 + bx * s2) * h; nrm[k * 3 + 1] += (ay * s1 + by * s2) * h; nrm[k * 3 + 2] += (az * s1 + bz * s2) * h;
    }
    const cc = cols[R() * cols.length | 0], br = .72 + R() * .56, depth = .55 + .45 * Math.min(1, r / rad);
    const w = (.75 + R() * .5) * (1 - .35 * ed), root = (g.root ?? .38) * (1 - ed) + .9 * ed;
    for (let k = 0; k <= segs; k++) {
      const k0 = Math.max(0, k - 1), k1 = Math.min(segs, k + 1); let tx = cur[k1 * 3] - cur[k0 * 3], ty = cur[k1 * 3 + 1] - cur[k0 * 3 + 1], tz = cur[k1 * 3 + 2] - cur[k0 * 3 + 2]; l = Math.hypot(tx, ty, tz) || 1; tx /= l; ty /= l; tz /= l;
      let x = nrm[k * 3], y = nrm[k * 3 + 1], z = nrm[k * 3 + 2]; l = Math.hypot(x, y, z) || 1; x /= l; y /= l; z /= l;
      const t = k / segs, wd = w * (1 - Math.pow(t, 2.2)) * .8 * (k ? 1 : 1 - .7 * ed), sh = br * (root + (1 - root) * Math.min(1, t * 1.5) * depth), last = k === segs;
      for (let side = last ? 0 : -1; side <= (last ? 0 : 1); side += 2) {
        const q3 = ip * 3, q4 = ip * 4; pos[q3] = cur[k * 3]; pos[q3 + 1] = cur[k * 3 + 1]; pos[q3 + 2] = cur[k * 3 + 2];
        nor[q4] = x * 127; nor[q4 + 1] = y * 127; nor[q4 + 2] = z * 127; tan[q4] = tx * 127; tan[q4 + 1] = ty * 127; tan[q4 + 2] = tz * 127; tan[q4 + 3] = side * wd * 120;
        for (let e = 0; e < 3; e++) col[q4 + e] = Math.min(255, Math.pow(cc[e], 2.2) * sh * 255 * (g.gain ?? 3)); col[q4 + 3] = 255; ip++;
      }
    }
    const o0 = ip - nv; for (let k = 0; k < segs - 1; k++) { const a0 = o0 + k * 2; idx.set([a0, a0 + 1, a0 + 2, a0 + 2, a0 + 1, a0 + 3], ii); ii += 6; } idx.set([o0 + nv - 3, o0 + nv - 2, o0 + nv - 1], ii); ii += 3;
  }
  const G = new THREE.BufferGeometry(); G.setAttribute('position', new THREE.BufferAttribute(pos, 3)); G.setAttribute('normal', new THREE.BufferAttribute(nor, 4, true)); G.setAttribute('aT', new THREE.BufferAttribute(tan, 4, true)); G.setAttribute('color', new THREE.BufferAttribute(col, 4, true));
  G.setIndex(new THREE.BufferAttribute(idx, 1)); G.userData = { strands: tot, per: (segs * 2 - 1) * 3, width: g.width ?? .0009, gain: g.gain ?? 3 }; G.computeBoundingSphere(); return G;
}

const VPARS = `attribute vec4 aT; uniform float uW; uniform float uPx; uniform vec4 uHat; varying vec3 vT;`;
// haar onder een hoofddeksel wordt platgedrukt op het vlak uHat
const HAT = `#include <begin_vertex>\n transformed -= uHat.xyz * max( dot( uHat.xyz, transformed ) - uHat.w, 0. );`;
const expand = ortho => `#include <project_vertex>
  { vec3 tt = aT.xyz;
  #ifdef USE_SKINNING
    tt = ( bindMatrixInverse * ( boneMatX * skinWeight.x + boneMatY * skinWeight.y + boneMatZ * skinWeight.z + boneMatW * skinWeight.w ) * bindMatrix * vec4( tt, 0. ) ).xyz;
  #endif
  vT = normalize( ( modelViewMatrix * vec4( tt, 0. ) ).xyz );
  vec3 toV = ${ortho ? 'vec3( 0., 0., 1. )' : 'normalize( - mvPosition.xyz )'}; vec3 sd = cross( vT, toV ); sd /= max( length( sd ), .05 );
  float hw = uW * .5 * aT.w${ortho ? ' * 2.2' : ''}; ${ortho ? '' : 'float mn = - mvPosition.z * uPx * aT.w; if ( abs( mn ) > abs( hw ) ) hw = mn;'}
  mvPosition.xyz += sd * hw; gl_Position = projectionMatrix * mvPosition; }`;

export function strandMat(o = {}) {
  const u = { uW: { value: o.width ?? .0009 }, uPx: { value: o.px ?? .0004 }, uSpec: { value: o.spec ?? 1 }, uGain: { value: 1 / (o.gain ?? 1) }, uHat: { value: new THREE.Vector4(0, 1, 0, 99) } }, back = new THREE.Color(o.back ?? 0xa98a66);
  const m = new THREE.MeshStandardMaterial({ roughness: .8, side: THREE.DoubleSide, vertexColors: true });
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u, { uBack: { value: back } });
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + VPARS).replace('#include <begin_vertex>', HAT).replace('#include <project_vertex>', expand(false));
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vT; uniform float uSpec; uniform float uGain; uniform vec3 uBack;')
      .replace('#include <color_fragment>', '#include <color_fragment>\n diffuseColor.rgb *= uGain;')
      .replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\n normal = normalize( vNormal );')
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n material.specularF90 = .0; material.specularColor *= .15;')
      .replace('#include <lights_physical_pars_fragment>', `#include <lights_physical_pars_fragment>
      void RE_Direct_Strand( const in IncidentLight L, const in vec3 P, const in vec3 N, const in vec3 V, const in vec3 cN, const in PhysicalMaterial mat, inout ReflectedLight r ) {
        vec3 T = normalize( vT ); float d = dot( N, L.direction ), tl = dot( T, L.direction );
        float w = clamp( ( d + .40 ) / 1.40, 0., 1. ); r.directDiffuse += L.color * w * mix( 1., sqrt( max( 0., 1. - tl * tl ) ), .55 ) * mat.diffuseColor * RECIPROCAL_PI * 1.15;
        vec3 H = normalize( L.direction + V ); float a = dot( normalize( T + N * .10 ), H ), b = dot( normalize( T - N * .16 ), H ), f = smoothstep( -.25, .35, d );
        float s1 = pow( sqrt( max( 0., 1. - a * a ) ), 110. ), s2 = pow( sqrt( max( 0., 1. - b * b ) ), 26. );
        r.directSpecular += L.color * f * uSpec * ( vec3( .022 ) * s1 + mat.diffuseColor * .42 * s2 );
        float k = pow( clamp( dot( - V, L.direction ), 0., 1. ), 5. ); r.directSpecular += L.color * uSpec * k * .16 * uBack * ( .35 + .65 * clamp( 1. - abs( dot( N, V ) ), 0., 1. ) );
      }`).replace('#include <lights_fragment_begin>', '#undef RE_Direct\n#define RE_Direct RE_Direct_Strand\n#include <lights_fragment_begin>');
  };
  m.customProgramCacheKey = () => 'strand'; m.userData.u = u; return m;
}
// dieptemateriaal met dezelfde verbreding, zodat haar ook schaduw werpt
export function strandDepth(mat) {
  const m = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side: THREE.DoubleSide });
  m.onBeforeCompile = s => { Object.assign(s.uniforms, mat.userData.u); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + VPARS).replace('#include <begin_vertex>', HAT).replace('#include <project_vertex>', expand(true)); };
  m.customProgramCacheKey = () => 'strandDepth'; return m;
}
// n strengen tekenen, breder naarmate het er minder zijn
export function hairLod(mesh, frac) { const d = mesh.geometry.userData; if (!d.strands) return; mesh.geometry.setDrawRange(0, Math.ceil(d.strands * frac) * d.per); mesh.material.userData.u.uW.value = d.width / Math.pow(frac, .8); }
