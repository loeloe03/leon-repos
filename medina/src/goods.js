// Wat er te koop is en hoe je het draagt
import * as THREE from 'three';
export const GOED = [
  { id: 'jas', slot: 'top', kort: 'Eigen jas', naam: 'je eigen jas', w: 0 },
  { id: 'djel1', slot: 'top', kort: 'Djellaba, crème', naam: 'djellaba van wol', w: 360, over: 'Crèmekleurige wol met bruine strepen en een puntcapuchon.', mesh: 'djel' },
  { id: 'djel2', slot: 'top', kort: 'Djellaba, blauw', naam: 'blauwe djellaba', w: 390, over: 'Diepblauw, met goudkleurig randwerk langs de hals.', mesh: 'djel', dye: { a: '#1f4a94', b: '#e8dcc0', c: '#d9b45c', lining: '#16305f' } },
  { id: 'leer', slot: 'top', kort: 'Leren jas', naam: 'jas van echt leer', w: 880, over: 'Zacht leer uit de looierij. Ruikt nog een beetje.', mesh: 'jacket', dye: { a: '#4f2814', b: '#1c1310', c: '#a88a5a', lining: '#2a1a12', rough: .42 } },
  { id: 'djel3', slot: 'top', kort: 'Djellaba, bordeaux', naam: 'bordeauxrode djellaba', w: 370, over: 'Warm rood met zandkleurige streepjes.', mesh: 'djel', dye: { a: '#6d1f2c', b: '#c9a36a', c: '#e0c78a', lining: '#4a141d' } },
  { id: 'djel4', slot: 'top', kort: 'Djellaba, zwart', naam: 'zwarte feestdjellaba', w: 420, over: 'Zwart met gouden biezen, voor bruiloften.', mesh: 'djel', dye: { a: '#17171b', b: '#26262c', c: '#d8ae4e', lining: '#0e0e10' } },
  { id: 'shirt', slot: 'top', kort: 'Voetbalshirt', naam: 'rood voetbalshirt', w: 120, over: 'Honderd procent origineel, zegt Hassan. Knipoog.', mesh: 'tee', dye: { a: '#b3121d', b: '#0f6b3c', c: '#f3eee0' } },
  { id: 'shirt2', slot: 'top', kort: 'Uitshirt', naam: 'wit uitshirt', w: 130, over: 'Wit met groen. Volgens Hassan gedragen in de finale.', mesh: 'tee', dye: { a: '#eceae2', b: '#0f6b3c', c: '#b3121d', lining: '#cfcdc4' } },
  { id: 'sjaal1', slot: 'nek', kort: 'Sjaal, indigo', naam: 'indigo sjaal', w: 95, over: 'Zacht katoen, met indigo geverfd. Geeft soms af.', mesh: 'sjaal', dye: { a: '#23479a', b: '#1f408c', c: '#c9b27a', lining: '#1b3570' } },
  { id: 'sjaal2', slot: 'nek', kort: 'Sjaal, saffraan', naam: 'saffraangele sjaal', w: 95, over: 'De kleur van de specerijenbergen in de soek.', mesh: 'sjaal', dye: { a: '#d98a1f', b: '#cf7f18', c: '#8c2f1c', lining: '#a86512' } },
  { id: 'sjaal3', slot: 'nek', kort: 'Sjaal, geblokt', naam: 'geblokte sjaal', w: 110, over: 'Rood-wit geblokt. Houdt het zand uit je gezicht.', mesh: 'sjaal', dye: { a: '#efe9dd', b: '#a81f2a', c: '#a81f2a', lining: '#d9d0c0' } },
  { id: 'sjaal4', slot: 'nek', kort: 'Sjaal, Berber', naam: 'geweven Berbersjaal', w: 140, over: 'Groen en zand, geweven in het Atlasgebergte.', mesh: 'sjaal', dye: { a: '#2f6b4f', b: '#c9b184', c: '#e8dcc0', lining: '#234f3b' } },
  { id: 'fez', slot: 'hoofd', kort: 'Fez', naam: 'rode fez', w: 65, over: 'Rood vilt met een zwart kwastje.', mesh: 'fez' },
  { id: 'tulband', slot: 'hoofd', kort: 'Tulband', naam: 'blauwe tulband', w: 80, over: 'Vijf meter indigo katoen, zoals in de woestijn.', mesh: 'turban', dye: { a: '#24509a', b: '#24509a', c: '#24509a', lining: '#1b3866' } },
  { id: 'tulband2', slot: 'hoofd', kort: 'Tulband, oranje', naam: 'oranje tulband', w: 80, over: 'Zo vindt iedereen je terug in de duinen.', mesh: 'turban', dye: { a: '#c9641c', b: '#c9641c', c: '#c9641c', lining: '#8c4312' } },
  { id: 'tulband3', slot: 'hoofd', kort: 'Tulband, wit', naam: 'witte tulband', w: 75, over: 'Fris en licht. Na één dag stof is hij beige.', mesh: 'turban', dye: { a: '#e9e4d8', b: '#e9e4d8', c: '#e9e4d8', lining: '#bdb6a6' } },
  { id: 'kapje', slot: 'hoofd', kort: 'Gehaakt kapje', naam: 'wit gehaakt kapje', w: 35, over: 'Met de hand gehaakt door de moeder van Hassan.', mesh: 'kapje' },
  { id: 'stro', slot: 'hoofd', kort: 'Strohoed', naam: 'strohoed', w: 60, over: 'Breed genoeg voor je hele neus.', mesh: 'strohoed' },
  { id: 'babouche', slot: 'voet', kort: 'Babouches', naam: 'gele babouches', w: 110, over: 'Handgenaaide leren sloffen. De hak vouw je plat.', mesh: 'babouche' },
  { id: 'sneakers', slot: 'voet', kort: 'Eigen sneakers', naam: 'je eigen sneakers', w: 0 },
  { id: 'bril', slot: 'bril', kort: 'Zonnebril', naam: 'zonnebril', w: 45, over: 'Merk: “Ray-Bent”.', mesh: 'glasses' },
];
export const G = Object.fromEntries(GOED.map(g => [g.id, g]));
const HIDE = ['jacket', 'jeans', 'tee', 'polo', 'pyjama', 'broek', 'djel', 'sneaker', 'babouche', 'arms', 'bust', 'feet', 'fez', 'turban', 'kapje', 'strohoed', 'glasses', 'sjaal'];
// past dit bij dit personage? (Hendrik Jan houdt zijn pyjama aan)
export const kan = (p, g) => !g.mesh || !!p.meshes[g.mesh];

// de bruine vlek van een paar centimeter op de rechtermouw van Marco's eigen jas
function vlek(p) {
  if (p._vlek) return p._vlek; const m = p.meshes.jacket, sk = m.skeleton, at = n => new THREE.Vector3().setFromMatrixPosition(sk.boneInverses[sk.bones.indexOf(p.B[n])].clone().invert()), a = at('uparmR'), b = at('loarmR'), f = b.clone().sub(a).normalize(), o = new THREE.Vector3(Math.sign(a.x) * .85, .1, .75); o.addScaledVector(f, -o.dot(f)).normalize(); const c = a.lerp(b, .62).addScaledVector(o, .09), P = m.geometry.attributes.position, q = new THREE.Vector3(); let best = 9; const r = new THREE.Vector3(); for (let i = 0; i < P.count; i++) { q.fromBufferAttribute(P, i); const d = q.distanceToSquared(c); if (d < best) { best = d; r.copy(q); } } return p._vlek = new THREE.Vector4(r.x, r.y, r.z, .021);
}

// verf een kledingstuk; zonder eigen kleur terug naar hoe het gemaakt is
function verf(p, g) { const m = p.mats[g.mesh]; if (!m?.userData.dye) return; const d = p.data.mats[g.mesh]; m.userData.dye({ a: d.a, b: d.b, c: d.c, lining: d.lining, ...(d.rough !== undefined ? { rough: d.rough } : {}), ...g.dye }); }

export function dress(p, w) {
  const s = [], has = id => { const g = G[id]; return g?.mesh && p.meshes[g.mesh] ? g : null; }, top = has(w.top) || null, eigen = p.data.eigen || ['jacket', 'jeans'];
  if (p.meshes.jacket) { if (!top || top.mesh === 'jacket') verf(p, { mesh: 'jacket', dye: top?.dye }); const vk = p.mats.jacket.userData.u?.uVk; if (vk && !p.data.wie) { vk.value.copy(vlek(p)); if (top) vk.value.w = 0; } }      // de vlek zit alleen op Marco's eigen jas
  if (!top) s.push(...eigen); else { verf(p, top); s.push(top.mesh, 'jeans'); if (top.mesh === 'jacket') s.push(...eigen); if (top.mesh === 'tee') s.push('arms', 'bust'); if (top.mesh === 'djel') s.push('bust'); }
  if (p.mats.jeans) p.mats.jeans.userData.u.uIn.value = top?.mesh === 'tee' ? .028 : 0;
  const sloffen = p.meshes.babouche && w.voet === 'babouche'; if (sloffen) s.push('babouche', 'feet'); else s.push(p.meshes.sneaker ? 'sneaker' : 'feet'); p.lift = sloffen ? .008 : p.meshes.sneaker ? .022 : .004;
  const hoed = has(w.hoofd); if (hoed) { verf(p, hoed); s.push(hoed.mesh); } if (w.bril) s.push('glasses'); const nek = has(w.nek); if (nek) { verf(p, nek); s.push('sjaal'); }
  p.wear({ hideable: HIDE, show: s }); const H = p.data.hat || {}; p.hat(hoed ? H[hoed.mesh] : null); p.robe = top?.mesh === 'djel';
}
