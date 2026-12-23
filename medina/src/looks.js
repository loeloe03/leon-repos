// Materialen voor personages + hemelverlichting
import * as THREE from 'three';

// Poriën en fijne groefjes: herhalend plaatje van 2 x 2 cm huid, eenmalig berekend (rg = helling, b = diepte)
let PORE; export function poreTex(n = 256) {
  if (PORE) return PORE; let sd = 91; const R = () => ((sd = Math.imul(sd ^ sd >>> 15, 1 | sd) + 0x6D2B79F5 | 0, ((sd ^ sd >>> 14) >>> 0) / 4294967296)), h = new Float32Array(n * n), g = 21, c = n / g;
  const dab = (x, y, rx, ry, a, k) => { const ca = Math.cos(a), sa = Math.sin(a), r = Math.ceil(Math.max(rx, ry) * 2.4); for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) { const u = (i * ca + j * sa) / rx, v = (j * ca - i * sa) / ry, q = Math.exp(-u * u - v * v) * k; h[((Math.round(y) + j + n * 4) % n) * n + (Math.round(x) + i + n * 4) % n] -= q; } };
  for (let j = 0; j < g; j++) for (let i = 0; i < g; i++) { const x = (i + .5 * (j & 1) + .15 + R() * .7) * c, y = (j + .15 + R() * .7) * c, k = .45 + .55 * R(); dab(x, y, 1.5 + R() * .9, 1.3 + R() * .5, R() * 3.1, k); for (let e = 0; e < 3; e++) dab(x + (R() - .5) * c * 1.3, y + (R() - .5) * c * 1.3, 4 + R() * 4, .8, R() * 3.1, .20 * R()); }
  const o = new Uint8Array(n * n * 4), at = (x, y) => h[((y + n) % n) * n + (x + n) % n];
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const i = (y * n + x) * 4, dx = at(x + 1, y) - at(x - 1, y), dy = at(x, y + 1) - at(x, y - 1); o[i] = 127.5 - Math.max(-1, Math.min(1, dx)) * 127; o[i + 1] = 127.5 - Math.max(-1, Math.min(1, dy)) * 127; o[i + 2] = 255 * Math.max(0, 1 + at(x, y) * .85); o[i + 3] = 255; }
  const t = PORE = new THREE.DataTexture(o, n, n); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true; return t;
}
// hoe vaak past 2 cm huid in de uv-ruimte van dit stuk
export function poreScale(g, tile = .020) {
  const p = g.attributes.position, u = g.attributes.uv, ix = g.index; if (!u) return [0, 0]; let su = 0, sv = 0, w = 0; const P = (i, k) => p.array[i * 3 + k];
  for (let t = 0; t + 2 < ix.count; t += 3 * Math.max(1, ix.count / 9000 | 0)) { const [a, b, c] = [ix.getX(t), ix.getX(t + 1), ix.getX(t + 2)], x1 = u.getX(b) - u.getX(a), y1 = u.getY(b) - u.getY(a), x2 = u.getX(c) - u.getX(a), y2 = u.getY(c) - u.getY(a), d = x1 * y2 - x2 * y1; if (Math.abs(d) < 1e-9) continue; let lu = 0, lv = 0; for (let k = 0; k < 3; k++) { const e = P(b, k) - P(a, k), f = P(c, k) - P(a, k); lu += ((e * y2 - f * y1) / d) ** 2; lv += ((f * x1 - e * x2) / d) ** 2; } const q = Math.abs(d); su += Math.sqrt(lu) * q; sv += Math.sqrt(lv) * q; w += q; }
  return w ? [Math.round(su / w / tile), Math.round(sv / w / tile)] : [0, 0];
}

// Huid: zachte lichtval met roodachtige overgang (goedkope benadering van subsurface scattering)
export function skinMat(map, normalMap, o = {}, pore = null) {
  const m = new THREE.MeshStandardMaterial({ map, normalMap, roughness: .55, vertexColors: true, ...o }); if (normalMap) m.normalScale.setScalar(.6);
  const pk = normalMap && pore?.[0] > 0, pu = { tPore: { value: pk ? poreTex() : null }, uPore: { value: new THREE.Vector3(...(pk ? pore : [1, 1]), .5) } }; m.userData.pore = pu.uPore;
  m.onBeforeCompile = s => {
    if (pk) { Object.assign(s.uniforms, pu); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D tPore; uniform vec3 uPore;').replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
      vec3 po = texture2D( tPore, vNormalMapUv * uPore.xy ).xyz; float pw = uPore.z * vColor.a; vec2 pn = ( po.xy * 2. - 1. ) * pw; normal = normalize( normal + tbn[0] * pn.x + tbn[1] * pn.y );
      diffuseColor.rgb *= 1. - ( 1. - po.z ) * vec3( .22, .34, .38 ) * pw; roughnessFactor = clamp( roughnessFactor + ( .72 - po.z ) * .34 * pw * 2., .32, 1. );`); }
    s.fragmentShader = s.fragmentShader.replace('#include <lights_physical_pars_fragment>', `#include <lights_physical_pars_fragment>
      void RE_Direct_Skin( const in IncidentLight L, const in vec3 P, const in vec3 N, const in vec3 V, const in vec3 cN, const in PhysicalMaterial mat, inout ReflectedLight r ) {
        RE_Direct_Physical( L, P, N, V, cN, mat, r );
        float d = dot( N, L.direction );
        vec3 w = vec3( .34, .13, .08 );
        vec3 wrap = max( ( vec3( d ) + w ) / ( ( 1. + w ) * ( 1. + w ) ), 0. ) - vec3( max( d, 0. ) );
        r.directDiffuse += max( wrap, vec3( -.12 ) ) * L.color * BRDF_Lambert( mat.diffuseColor );
      }`).replace('#include <lights_fragment_begin>', '#undef RE_Direct\n#define RE_Direct RE_Direct_Skin\n#include <lights_fragment_begin>')
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n material.specularColor *= vColor.a; material.specularF90 *= vColor.a;')
      .replace('#include <opaque_fragment>', 'diffuseColor.a = 1.;\n#include <opaque_fragment>');
  };
  m.customProgramCacheKey = () => pk ? 'skinP' : 'skin';
  return m;
}

// Stof: het texture-masker bevat helderheid (r), tweede kleur (g) en accentkleur (b); zo is ieder kledingstuk te verven
export function dyeMat(map, normalMap, o = {}) {
  const u = { uA: { value: new THREE.Color(o.a ?? '#c9b39a') }, uB: { value: new THREE.Color(o.b ?? '#17171a') }, uC: { value: new THREE.Color(o.c ?? '#b9b4aa') }, uL: { value: new THREE.Color(o.lining ?? '#2a2b30') }, uIn: { value: 0 }, uVk: { value: new THREE.Vector4(0, 0, 0, 0) } };      // uIn: zoveel meter naar binnen onder een los shirt
  const m = new THREE.MeshStandardMaterial({ map, normalMap, roughness: o.rough ?? .8, vertexColors: true, side: THREE.DoubleSide }); m.normalScale.setScalar(o.ns ?? 1);
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform float uIn; varying vec3 vBp;').replace('#include <begin_vertex>', '#include <begin_vertex>\n vBp = position; transformed.xz -= normalize( position.xz ) * uIn * smoothstep( .80, .93, position.y );');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec3 uA, uB, uC, uL; uniform vec4 uVk; varying vec3 vBp;')
      .replace('#include <map_fragment>', `vec3 mk = texture2D( map, vMapUv ).rgb; vec3 dye = mix( mix( uA, uB, smoothstep( .15, .85, mk.g ) ), uC, smoothstep( .2, .85, mk.b ) );
        float bk = gl_FrontFacing ? 0. : smoothstep( .12, .38, - dot( normalize( vNormal ), normalize( vViewPosition ) ) );
        if ( uVk.w > 0. ) { vec3 q = ( vBp - uVk.xyz ) / uVk.w; float r = length( q * vec3( 1., .82, 1. ) ) + .09 * sin( q.y * 4.1 + q.z * 2.3 ) + .06 * sin( q.z * 7.3 - q.y * 5.7 + 1.3 ), v = smoothstep( 1.06, .90, r ); dye = mix( dye, vec3( .135, .058, .022 ) * ( 1. - .28 * smoothstep( .62, .96, r ) ), v * .90 ); }      // bruine vlek
        diffuseColor.rgb = mix( dye * pow( mk.r * 1.25, 2.2 ), uL, bk );`)
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n material.specularF90 = .35; material.specularColor *= .6;');
  };
  m.customProgramCacheKey = () => 'dye'; m.userData.u = u;
  m.userData.dye = d => { for (const [k, q] of [['a', 'uA'], ['b', 'uB'], ['c', 'uC'], ['lining', 'uL']]) if (d[k]) u[q].value.set(d[k]); m.roughness = d.rough ?? o.rough ?? .8; };
  return m;
}

export function skyEnv(renderer, { zenith = 0x3f7fd0, horizon = 0xcfe0ee, ground = 0x9a8163, sun = null, sunCol = 0xffe2b0, power = 1 } = {}) {
  const sc = new THREE.Scene(), g = new THREE.SphereGeometry(10, 32, 24), c = new Float32Array(g.attributes.position.count * 3), p = g.attributes.position;
  const z = new THREE.Color(zenith), h = new THREE.Color(horizon), gr = new THREE.Color(ground), t = new THREE.Color();
  for (let i = 0; i < p.count; i++) { const y = p.getY(i) / 10; if (y > 0) t.copy(h).lerp(z, Math.pow(y, .55)); else t.copy(h).lerp(gr, Math.min(1, -y * 6)); t.multiplyScalar(power); t.toArray(c, i * 3); }
  g.setAttribute('color', new THREE.BufferAttribute(c, 3));
  sc.add(new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide })));
  if (sun) { const m = new THREE.Mesh(new THREE.SphereGeometry(1.1, 16, 12), new THREE.MeshBasicMaterial({ color: new THREE.Color(sunCol).multiplyScalar(6 * power) })); m.position.copy(sun).normalize().multiplyScalar(8.5); sc.add(m); }
  const pm = new THREE.PMREMGenerator(renderer), rt = pm.fromScene(sc, .02); pm.dispose(); return rt.texture;
}
