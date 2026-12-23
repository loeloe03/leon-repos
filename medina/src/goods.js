// Wat er te koop is en hoe Marco het draagt
import * as THREE from 'three';
export const GOED = [
  { id: 'jas', slot: 'top', kort: 'Eigen jas', naam: 'je eigen jas', w: 0 },
  { id: 'djel1', slot: 'top', kort: 'Djellaba, crème', naam: 'djellaba van wol', w: 360, over: 'Crèmekleurige wol met bruine strepen en een puntcapuchon.', mesh: 'djel' },
  { id: 'djel2', slot: 'top', kort: 'Djellaba, blauw', naam: 'blauwe djellaba', w: 390, over: 'Diepblauw, met goudkleurig randwerk langs de hals.', mesh: 'djel', dye: { a: '#1f4a94', b: '#e8dcc0', c: '#d9b45c', lining: '#16305f' } },
  { id: 'leer', slot: 'top', kort: 'Leren jas', naam: 'jas van echt leer', w: 880, over: 'Zacht leer uit de looierij. Ruikt nog een beetje.', mesh: 'jacket', dye: { a: '#4f2814', b: '#1c1310', c: '#a88a5a', lining: '#2a1a12', rough: .42 } },
  { id: 'shirt', slot: 'top', kort: 'Voetbalshirt', naam: 'rood voetbalshirt', w: 120, over: 'Honderd procent origineel, zegt Hassan. Knipoog.', mesh: 'tee', dye: { a: '#b3121d', b: '#0f6b3c', c: '#f3eee0' } },
  { id: 'fez', slot: 'hoofd', kort: 'Fez', naam: 'rode fez', w: 65, over: 'Rood vilt met een zwart kwastje.', mesh: 'fez' },
  { id: 'tulband', slot: 'hoofd', kort: 'Tulband', naam: 'blauwe tulband', w: 80, over: 'Vijf meter indigo katoen, zoals in de woestijn.', mesh: 'turban' },
  { id: 'babouche', slot: 'voet', kort: 'Babouches', naam: 'gele babouches', w: 110, over: 'Handgenaaide leren sloffen. De hak vouw je plat.', mesh: 'babouche' },
  { id: 'sneakers', slot: 'voet', kort: 'Eigen sneakers', naam: 'je eigen sneakers', w: 0 },
  { id: 'bril', slot: 'bril', kort: 'Zonnebril', naam: 'zonnebril', w: 45, over: 'Merk: “Ray-Bent”.', mesh: 'glasses' },
];
export const G = Object.fromEntries(GOED.map(g => [g.id, g]));
const HIDE = ['jacket', 'jeans', 'tee', 'djel', 'sneaker', 'babouche', 'arms', 'bust', 'feet', 'fez', 'turban', 'glasses'];

// de bruine vlek van een paar centimeter op de rechtermouw van Marco's eigen jas
function vlek(p) {
  if (p._vlek) return p._vlek; const m = p.meshes.jacket, sk = m.skeleton, at = n => new THREE.Vector3().setFromMatrixPosition(sk.boneInverses[sk.bones.indexOf(p.B[n])].clone().invert()), a = at('uparmR'), b = at('loarmR'), f = b.clone().sub(a).normalize(), o = new THREE.Vector3(Math.sign(a.x) * .85, .1, .75); o.addScaledVector(f, -o.dot(f)).normalize(); const c = a.lerp(b, .62).addScaledVector(o, .09), P = m.geometry.attributes.position, q = new THREE.Vector3(); let best = 9; const r = new THREE.Vector3(); for (let i = 0; i < P.count; i++) { q.fromBufferAttribute(P, i); const d = q.distanceToSquared(c); if (d < best) { best = d; r.copy(q); } } return p._vlek = new THREE.Vector4(r.x, r.y, r.z, .021);
}

export function dress(p, w) {
  const s = [], top = w.top || 'jas', d0 = k => p.data.mats[k];
  if (top === 'jas' || top === 'leer') { s.push('jacket', 'jeans'); p.mats.jacket.userData.dye(top === 'leer' ? G.leer.dye : { a: d0('jacket').a, b: d0('jacket').b, c: d0('jacket').c, lining: d0('jacket').lining, rough: d0('jacket').rough }); }
  p.mats.jacket.userData.u.uVk.value.copy(vlek(p)); if (top !== 'jas') p.mats.jacket.userData.u.uVk.value.w = 0;
  p.mats.jeans.userData.u.uIn.value = top === 'shirt' ? .028 : 0;
  if (top === 'shirt') { s.push('tee', 'jeans', 'arms', 'bust'); p.mats.tee.userData.dye(G.shirt.dye); }
  if (top.startsWith('djel')) { s.push('djel', 'bust', 'jeans'); p.mats.djel.userData.dye(top === 'djel2' ? G.djel2.dye : { a: d0('djel').a, b: d0('djel').b, c: d0('djel').c, lining: d0('djel').lining }); }
  if (w.voet === 'babouche') s.push('babouche', 'feet'); else s.push('sneaker'); p.lift = w.voet === 'babouche' ? .008 : .022;
  if (w.hoofd === 'fez') s.push('fez'); if (w.hoofd === 'tulband') s.push('turban'); if (w.bril) s.push('glasses');
  p.wear({ hideable: HIDE, show: s }); const H = p.data.hat || {}; p.hat(w.hoofd === 'fez' ? H.fez : w.hoofd === 'tulband' ? H.turban : null); p.robe = top.startsWith('djel');
}
