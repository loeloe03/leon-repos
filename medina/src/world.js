// Wereld: materialen met gebakken licht, lucht en zee
import * as THREE from 'three';
import { parsePack } from './pack.js';
import { strip } from './light.js';

// licht: rgb = wortel van (bestralingssterkte / LK); a of tweede kaart = zonzicht, lampen
export const G = { tLM: { value: null }, tSV: { value: null }, uAmb: { value: 1 }, uSunV: { value: 1 }, uLamp: { value: [new THREE.Color(0, 0, 0), new THREE.Color(0, 0, 0), new THREE.Color(0, 0, 0)] }, uTime: { value: 0 }, uGlow: { value: 1 }, uRef: { value: 1.6 }, uFlash: { value: new THREE.Vector4(0, 0, 0, 0) }, uNK: { value: 1 }, uKeyP: { value: [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()] }, uHaze: { value: new THREE.Vector4(.70, .79, .88, .0032) }, uBreath: { value: 0 } };
const LK = 6;

const KIND = {
  cobble: { map: 'cobble', nor: 'cobble_n', r: .93, ns: 1.15, vary: 1 }, plaster: { map: 'plaster', nor: 'plaster_n', r: .95, ns: .9, vary: 1, chip: 1 }, rough: { map: 'rough', nor: 'rough_n', r: .97, ns: 1, vary: 1 }, wood: { map: 'wood', nor: 'wood_n', r: .78, ns: .8, gain: 1.45 },
  zellige: { map: 'zellige', nor: 'zellige_n', r: .24, ns: .8, env: 1 }, rugs: { map: 'rugs', r: .98 }, cloth: { nor: 'cloth_n', r: .98, ns: .7, side: 2 }, doek: { nor: 'cloth_n', r: .98, ns: .5, trans: .45 }, leaves: { map: 'leaves', r: .7, alpha: 1, side: 2, trans: .8 }, leaves0: { r: .9 }, metal: { r: .34, metal: .92, env: 1.5 }, plain: { r: .85 }, clay: { r: .9, nor: 'rough_n', ns: .35 },
  glaze: { r: .2, env: 1 }, leather: { r: .5, env: .5 }, glass: { r: .07, env: 1.3 }, glow: { glow: 1, r: .5 }, screen: { glow: .25, r: .4 }, shade: { glow: .35, r: .8 }, deken: { map: 'rugs', r: .98, breath: 1, side: 2 }, laken: { nor: 'cloth_n', r: .98, ns: .5, breath: 1, side: 2 }, sign: { map: 'signs', r: .8 }, bark: { r: .95, nor: 'rough_n', ns: 1.3 }, marble: { r: .28, env: .7 }, water: { r: .04, env: 1.4, water: 1 }, mirror: { r: .03, metal: 1, env: 1.5 },
};

export function worldMat(name, mode, tex, env, night = false, own = false, hemi = 0) {
  const d = KIND[name] || KIND.plain, m = new THREE.MeshStandardMaterial({ roughness: d.r, metalness: d.metal || 0, vertexColors: true, side: d.side ? THREE.DoubleSide : THREE.FrontSide });
  if (d.map) m.map = tex(d.map); if (d.nor) { m.normalMap = tex(d.nor, 0); m.normalScale.setScalar(d.ns ?? 1); } if (d.env && env) { m.envMap = env; m.envMapIntensity = d.env; }
  if (d.alpha) { m.alphaTest = .42; m.alphaToCoverage = true; }
  if (own) m.userData.glow = { value: 1 };
  const k = mode === 'k', bk = mode !== 'n';
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, G); if (own) s.uniforms.uGlow = m.userData.glow; const f = s.fragmentShader, uvm = d.map || d.nor;
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>\n${bk ? k ? 'attribute vec2 uv1; varying vec2 vLm;' : `attribute vec4 aL; varying vec4 vL; ${night ? 'attribute vec4 aM; varying vec3 vM;' : ''}` : ''}\nvarying vec3 vW; ${d.breath ? 'uniform float uBreath;' : ''}`).replace('#include <begin_vertex>', '#include <begin_vertex>' + (d.breath ? '\n { vec2 q = ( position.xz - vec2( 0., .98 ) ) * vec2( 2.6, 2.4 ); transformed.y += uBreath * exp( - dot( q, q ) ); }' : '')).replace('#include <project_vertex>', `#include <project_vertex>\n vW = ( modelMatrix * vec4( transformed, 1. ) ).xyz;\n${bk ? k ? 'vLm = uv1;' : 'vL = aL;' + (night ? ' vM = aM.rgb;' : '') : ''}`);
    s.fragmentShader = f.replace('#include <common>', `#include <common>\nuniform sampler2D tLM, tSV; uniform float uAmb, uSunV, uTime, uGlow, uRef; uniform vec3 uLamp[3]; uniform vec4 uFlash, uHaze; uniform float uNK; uniform vec3 uKeyP[4]; varying vec3 vW; ${bk ? k ? 'varying vec2 vLm;' : 'varying vec4 vL;' + (night ? ' varying vec3 vM;' : '') : ''}`)
      .replace('#include <color_fragment>', (d.chip ? 'float chp = smoothstep( .05, .17, diffuseColor.r - diffuseColor.b ); vec3 raw = diffuseColor.rgb; ' : '') + 'diffuseColor.rgb *= vColor.rgb * vColor.rgb;' + (d.chip ? ' diffuseColor.rgb = mix( diffuseColor.rgb, raw * vec3( .98, .93, .84 ), chp * .8 );' : '') + (d.gain ? ` diffuseColor.rgb *= ${d.gain.toFixed(2)};` : '') + (d.vary ? ' { vec3 q = texture2D( map, vMapUv * .173 + vec2( .31, .17 ) ).rgb; diffuseColor.rgb *= .55 + .75 * dot( q, vec3( .4 ) ) / ' + ({ cobble: '.32', plaster: '.92', rough: '.66' })[name] + ' * .62; }' : ''))
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>' + (d.water ? '\n { vec2 p = vW.xz * 7.; vec2 g = vec2( cos( p.x + p.y * .7 + uTime * 2.3 ) + .6 * cos( p.x * 2.3 - p.y * 1.9 + uTime * 3.7 ), cos( p.y * 1.3 - p.x * .5 + uTime * 1.9 ) + .6 * sin( p.y * 2.7 + p.x * 1.4 - uTime * 3.1 ) ) * .05; normal = normalize( ( viewMatrix * vec4( normalize( vec3( g.x, 1., g.y ) ), 0. ) ).xyz ); }' : ''))
      .replace('#include <lights_fragment_begin>', `
        ${bk ? k ? 'vec4 l1 = texture2D( tLM, vLm ), l2 = texture2D( tSV, vLm ); vec3 lmE = l1.rgb * l1.rgb * ' + LK.toFixed(1) + '; float sv = l2.r; vec3 lampE = l2.rgb;' : 'vec3 lmE = vL.rgb * vL.rgb * ' + LK.toFixed(1) + '; float sv = vL.a; vec3 lampE = ' + (night ? 'vM' : 'vec3( 0. )') + ';' : `vec3 lmE = ${hemi ? 'mix( vec3( 1.45, .82, .42 ), vec3( 1.15, 1.5, 2.3 ), inverseTransformDirection( normal, viewMatrix ).y * .5 + .5 )' : 'vec3( 1.2 )'}, lampE = vec3( 0. ); float sv = 1.;`}
        lmE *= uAmb; sv *= uSunV;
        #include <lights_fragment_begin>
        ${night ? `vec3 kE[4]; kE[0] = lampE.r * lampE.r * uLamp[0]; kE[1] = lampE.g * lampE.g * uLamp[1]; kE[2] = lampE.b * lampE.b * uLamp[2]; kE[3] = lmE * uNK;
        vec3 gN = normalize( vNormal ) * faceDirection; for ( int i = 0; i < 4; i ++ ) { vec3 kL = normalize( ( viewMatrix * vec4( uKeyP[i], 1. ) ).xyz + vViewPosition ); float kd = max( dot( normal, kL ), 0. );
          irradiance += kE[i] * min( ( kd + .16 ) / ( max( dot( gN, kL ), 0. ) + .16 ), 2.2 ); if ( kd > 0. ) reflectedLight.directSpecular += kE[i] * BRDF_GGX( kL, geometryViewDir, normal, material ) * smoothstep( 0., .15, kd ); }` : 'irradiance += lmE + lampE.r * lampE.r * uLamp[0] + lampE.g * lampE.g * uLamp[1] + lampE.b * lampE.b * uLamp[2];'}
        ${d.trans ? `#if NUM_DIR_LIGHTS > 0\n irradiance += directionalLights[0].color * sv * max( - dot( geometryNormal, directionalLights[0].direction ), 0. ) * ${d.trans.toFixed(2)};\n#endif` : ''}
        if ( uFlash.w > 0. ) { vec3 fd = uFlash.xyz - vW; float f2 = dot( fd, fd ); irradiance += uFlash.w * vec3( 1., .93, .8 ) / ( 1. + f2 * .5 ); }`)
      .replace('#include <lights_fragment_maps>', '#include <lights_fragment_maps>' + (d.env ? '\n radiance *= clamp( dot( irradiance, vec3( .333 ) ) / uRef, .04, 1.6 );' : ''))
      .replace('#include <emissivemap_fragment>', d.glow ? `totalEmissiveRadiance = vColor.rgb * vColor.rgb * uGlow * ${(d.glow * 7).toFixed(2)};` : '')
      .replace('#include <opaque_fragment>', '{ float hz = 1. - exp( - length( vViewPosition ) * uHaze.w ); outgoingLight = mix( outgoingLight, uHaze.rgb, hz ); }\n#include <opaque_fragment>');
    s.fragmentShader = s.fragmentShader.replace('#include <lights_fragment_begin>', THREE.ShaderChunk.lights_fragment_begin.replace('getDirectionalLightInfo( directionalLight, directLight );', 'getDirectionalLightInfo( directionalLight, directLight ); directLight.color *= sv;'));
    // omgevingslicht komt uit de lichtkaart, de env-map geeft alleen spiegeling
    s.fragmentShader = s.fragmentShader.replace('#include <lights_fragment_maps>', strip(THREE.ShaderChunk.lights_fragment_maps));
  };
  m.customProgramCacheKey = () => 'w' + name + mode + (night ? 'N' : '') + (hemi ? 'H' : ''); return m;
}

export function buildWorld(ab, tex, env, o = {}) {
  const pk = parsePack(ab), root = new THREE.Group(), parts = {}, mats = {};
  for (const [n, g] of Object.entries(pk.geos)) {
    const [ch, mt, md] = n.split('|'), mode = o.unlit ? 'n' : g.attributes.aL ? 'v' : g.attributes.uv1 ? 'k' : 'n', own = o.own?.includes(ch) && (mt === 'glow' || mt === 'shade') ? ch : '', m = mats[mt + mode + own] ||= worldMat(mt, mode, tex, env, o.night, !!own, o.hemi), me = new THREE.Mesh(g, m); me.name = n; me.receiveShadow = true; me.castShadow = !!o.cast; me.matrixAutoUpdate = false; (parts[ch] ||= new THREE.Group()).add(me); if (!parts[ch].parent) { parts[ch].name = ch; root.add(parts[ch]); }
  }
  return { root, parts, mats, data: pk.data };
}

const NOISE = `float h2( vec2 p ) { p = fract( p * vec2( 123.34, 456.21 ) ); p += dot( p, p + 45.32 ); return fract( p.x * p.y ); }
float n2( vec2 p ) { vec2 i = floor( p ), f = fract( p ); f = f * f * ( 3. - 2. * f ); return mix( mix( h2( i ), h2( i + vec2( 1, 0 ) ), f.x ), mix( h2( i + vec2( 0, 1 ) ), h2( i + vec2( 1, 1 ) ), f.x ), f.y ); }
float fb( vec2 p ) { float a = .5, s = 0.; for ( int i = 0; i < 5; i ++ ) { s += a * n2( p ); p = mat2( 1.6, 1.2, -1.2, 1.6 ) * p; a *= .5; } return s; }`;

export function skyDome(sun, night = 0) {
  const m = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false, uniforms: { sun: { value: sun.clone().normalize() }, uTime: G.uTime, nt: { value: night } }, vertexShader: 'varying vec3 d; void main() { d = position; vec4 p = projectionMatrix * mat4( mat3( modelViewMatrix ) ) * vec4( position, 1. ); gl_Position = p.xyww; }',
    fragmentShader: NOISE + `uniform vec3 sun; uniform float uTime, nt; varying vec3 d;
    void main() { vec3 r = normalize( d ); float y = max( r.y, 0. ), s = max( dot( r, sun ), 0. );
      vec3 c = mix( vec3( .60, .74, .86 ), vec3( .075, .235, .60 ), pow( y, .48 ) ); c = mix( c, vec3( 1.05, .86, .62 ), pow( s, 5. ) * .42 * ( 1. - y * .6 ) ); c += vec3( 1., .82, .5 ) * ( pow( s, 900. ) * 14. + pow( s, 60. ) * .35 );
      vec2 p = r.xz / ( r.y + .16 ) * 1.25 + uTime * .0022; float a = fb( p * vec2( .9, 1.9 ) + 3. ), b = fb( p * vec2( 2.1, 4.2 ) + a * 1.4 ); float cl = smoothstep( .50, .74, a * .68 + b * .42 ) * smoothstep( .0, .14, r.y );
      vec3 cc = mix( vec3( .56, .60, .69 ), vec3( 1.08, .99, .90 ), smoothstep( .35, .75, b ) * .75 + .25 * s ); c = mix( c, cc, cl * .82 );
      vec3 n = mix( vec3( .016, .023, .050 ), vec3( .0028, .0050, .0160 ), pow( y, .45 ) ) * ( r.y < 0. ? exp( r.y * 14. ) * .9 + .1 : 1. );
      vec2 q = r.xz / ( r.y + .4 ) * 58., g = floor( q ); vec2 sp = vec2( h2( g ), h2( g + 3.7 ) ) * .7 + .15; float br = h2( g + 7. ), sd = length( fract( q ) - sp ); n += step( .86, h2( g + 1.3 ) ) * smoothstep( .10 + br * .05, 0., sd ) * br * br * br * ( .55 + .25 * sin( uTime * ( 1. + br * 3. ) + br * 40. ) ) * smoothstep( .02, .22, r.y ) * mix( vec3( .8, .88, 1. ), vec3( 1., .9, .75 ), h2( g + 9. ) );
      n += vec3( .030, .036, .055 ) * smoothstep( .45, .80, fb( vec2( r.x * 2.2 + r.z * 1.4, r.y * 3.4 - r.x ) * 1.7 ) ) * smoothstep( .05, .5, r.y ) * .35; vec3 md = normalize( vec3( .86, .40, -.30 ) ); float m = dot( r, md ); n += vec3( .80, .86, 1. ) * ( smoothstep( .99915, .99935, m ) * ( .75 + .25 * n2( r.yz * 90. ) ) + pow( max( m, 0. ), 900. ) * .06 + pow( max( m, 0. ), 60. ) * .018 );
      gl_FragColor = vec4( mix( c, n, nt ), 1. );
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }` });
  const o = new THREE.Mesh(new THREE.SphereGeometry(1, 40, 24), m); o.scale.setScalar(200); o.frustumCulled = false; o.renderOrder = -10; return o;
}

export function ocean(sun, dz = 0) {
  const m = new THREE.ShaderMaterial({ uniforms: { uTime: G.uTime, sun: { value: sun.clone().normalize() } }, vertexShader: 'varying vec3 w; void main() { w = ( modelMatrix * vec4( position, 1. ) ).xyz; gl_Position = projectionMatrix * viewMatrix * vec4( w, 1. ); }',
    fragmentShader: NOISE + `uniform float uTime; uniform vec3 sun; varying vec3 w;
    vec2 wv( vec2 p ) { float t = uTime; vec2 g = vec2( 0. ); float a = .20, f = .55; for ( int i = 0; i < 6; i ++ ) { float an = float( i ) * 2.4 + .6; vec2 d = vec2( cos( an ) * .55, -1. ); d = normalize( d ); float ph = dot( d, p ) * f + t * ( .9 + f * .35 ) + n2( p * f * .4 ) * 3.; g += d * cos( ph ) * a; f *= 1.72; a *= .80; } return g; }
    void main() { vec3 v = cameraPosition - w; float di = length( v ); v /= di; float fl = 1. / ( 1. + di * .018 ); vec2 g = wv( w.xz ) * fl + ( vec2( n2( w.xz * 3.1 + uTime ), n2( w.xz * 3.3 - uTime ) ) - .5 ) * .5 * fl; vec3 n = normalize( vec3( -g.x * .55, 1., -g.y * .55 ) );
      float fr = .02 + .98 * pow( 1. - max( dot( n, v ), 0. ), 5. ); vec3 r = reflect( -v, n ); r.y = abs( r.y ); vec3 sky = mix( vec3( .62, .75, .86 ), vec3( .10, .28, .62 ), pow( r.y, .5 ) );
      float sh = smoothstep( 36., 27., w.z ), swell = .5 + .5 * sin( w.z * .55 + uTime * .9 + n2( w.xz * .2 ) * 5. ); vec3 deep = mix( vec3( .012, .085, .165 ), vec3( .055, .24, .28 ), sh * .75 + .12 * swell );
      vec3 c = mix( deep, sky, fr ); c += vec3( 1., .85, .6 ) * pow( max( dot( r, sun ), 0. ), 260. ) * 5.; 
      float fo = smoothstep( .80, .97, sin( w.z * .42 + uTime * .55 + fb( w.xz * vec2( .10, .3 ) ) * 7. ) * .5 + .5 ) * smoothstep( .42, .72, fb( w.xz * vec2( .35, .9 ) + uTime * .06 ) ) * ( .25 + .75 * smoothstep( 75., 30., w.z ) );
      float ed = smoothstep( 1.6, 0., w.z - 26.4 - .8 * n2( vec2( w.x * .8, uTime * .35 ) ) - .7 * sin( uTime * .7 + w.x * .2 ) ) * smoothstep( .3, .6, fb( w.xz * 2.2 + uTime * .2 ) + .2 ); c = mix( c, vec3( .93, .96, .97 ), clamp( fo + ed, 0., 1. ) * .85 );
      c = mix( c, vec3( .60, .73, .84 ), 1. - exp( - di * .0032 ) ); gl_FragColor = vec4( c, 1. );
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }` });
  if (dz) m.fragmentShader = m.fragmentShader.replace(/w\.z(?! -)/g, `( w.z - ${dz.toFixed(1)} )`).replace('w.z - 26.4', `w.z - ${(26.4 + dz).toFixed(1)}`);
  const g = new THREE.PlaneGeometry(dz ? 2400 : 600, dz ? 900 : 300, 1, 1); g.rotateX(-Math.PI / 2); const o = new THREE.Mesh(g, m); o.position.set(0, dz ? -.3 : -1.35, 25.4 + dz + (dz ? 450 : 150)); return o;
}
