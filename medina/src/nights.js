// Five Nights with Marco: Hendrik Jan ligt in bed in de riad, Marco wil hem wakker maken voor muntthee
import * as THREE from 'three';
import { parsePack } from './pack.js';
import { buildWorld, skyDome, G as W } from './world.js';
import { Person, POSES } from './person.js';
import { Probes, Contact, CG } from './light.js';
import { el, knop, ico } from './ui.js';
import { Night, KAMERS } from './night.js';
import { kleed } from './samen.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z), cl = (x, a, b) => Math.min(b, Math.max(a, x)), damp = (k, dt) => 1 - Math.exp(-k * dt), H = Math.PI / 2;
const UREN = ['12', '1', '2', '3', '4', '5', '6'];
// camera's: standpunt, kijkpunt, zichtbare delen, sleutellicht, lampen, plekken voor Marco [x, y, z, draaiing]
const CAM = {
  patio: { p: [60, 3.1, 3.4], q: [60, .7, -1], d: ['patio', 'skyline'], k: [60, 2.55, -4.4], m: [[60.95, 0, -2.6, -.1], [59.1, 0, -2.7, .2], [60.1, 0, -3.5, .02]] },
  keuken: { p: [76, 2.5, 1.7], q: [73.4, .8, -1], d: ['keuken'], k: [74.2, 2.05, .4], m: [[73.6, 0, -.35, .9], [74.7, 0, -.9, .5]] },
  salon: { p: [88.4, 2.7, 2], q: [85.2, .7, -.6], d: ['salon'], k: [86, 2.15, 0], m: [[84.9, 0, -.9, .7], [86.1, 0, 1.0, 1.1]] },
  trap: { p: [98.6, 2.3, 2.75], q: [97.9, 1.6, -2], d: ['trap'], k: [98, 3.9, -1.4], m: [[98, .85, -1.24, .12], [97.9, 1.53, -2.28, .1], [98.1, 0, .35, 2.9]] },
  galerij: { p: [-3.9, 2.5, 1.9], q: [-3.6, .8, -5], d: ['galerij', 'lamp2', 'kamer', 'lamp1', 'deur'], k: [-3.7, 2.4, -6.6], l: 1, m: [[-3.7, 0, -5.6, 0], [-3.7, 0, -3.6, .05], [-3.45, 0, -2.3, .1]] },
  terras: { p: [7.1, 2.6, 1.9], q: [4.2, .6, -3], d: ['terras', 'lamp3', 'skyline', 'kamer', 'luik'], k: [7, 1.35, -5.2], l: 2, m: [[4.3, 0, -2.4, .55], [3.6, 0, -1.6, .8], [5.9, 0, -4.3, .3]] },
  kamer: { p: [-1.7, 2.5, -1.7], q: [.2, .6, 1.2], d: ['kamer', 'lamp1', 'bed', 'deur', 'luik', 'galerij', 'terras', 'skyline'], k: [.35, 2.28, -.85], l: 0, m: [[1.2, 0, -.8, .4]] },
};
const BED = { d: ['kamer', 'lamp1', 'lamp2', 'lamp3', 'deur', 'luik', 'bed', 'galerij', 'terras', 'skyline'], k: [0, 1.4, 1.2] };
// als je zelf Marco bent: van achter je schouder naar de deur of het raam
const SL = {
  deur: { p: [-4.35, 2.05, .95], q: [-2.5, 1.15, -.85], d: ['galerij', 'lamp2', 'kamer', 'lamp1', 'deur', 'bed'], k: [-3.7, 2.4, -6.6] },
  raam: { p: [4.7, 2.0, .75], q: [2.5, 1.25, -.8], d: ['terras', 'lamp3', 'kamer', 'lamp1', 'luik', 'bed', 'skyline'], k: [7, 1.35, -5.2] },
};
const JAS = w => ({ ...w, top: 'jas' });      // in de riad altijd zijn beige jas
const POST = { deur: [-3.12, 0, -.75, H], raam: [3.15, 0, -.75, -H] };
const OP = { patio: [98, 162], keuken: [34, 120], salon: [162, 120], trap: [98, 82], galerij: [34, 48], terras: [162, 48], kamer: [98, 22] };
const BELT = [0,
  ['Welkom in de riad! Slaap lekker, Hendrik Jan. O ja: je vriend Marco is al wakker. Hij wil je hoe dan ook meenemen voor muntthee. Midden in de nacht!', 'Luister naar voetstappen. Hoor je hem links, schijn bij en doe de deur dicht. Rechts? Dan het luik. Maar niet te lang: alles kost lampolie. Hou het vol tot zes uur!'],
  ['Eén nacht zonder thee, knap hoor. Marco heeft nu gympen aan, dus hij is stiller en sneller.', 'Op de camera’s kun je zien waar hij is. Kijk je naar hem, dan blijft hij liever stilstaan.'],
  ['Ik heb belletjes opgehangen in de kamers. Bel er een in een kamer naast hem, dan gaat hij daar kijken.', 'Een belletje kost wel een beetje olie.'],
  ['Marco heeft de theepot al opgezet. Hij ruikt naar munt en hij is vastberaden.', 'Hij klopt maar één keer. Daarna loopt hij weer naar beneden, dus zet de deur dan snel open.'],
  ['Laatste nacht. Marco heeft drie glaasjes suiker in zijn thee gedaan.', 'Succes, Hendrik Jan. Inshallah tot zes uur!'],
  ['Nachtmerrie. Marco heeft een hele theepot leeggedronken.', 'Ik durf zelf niet te kijken.']];
const ROEP = ['Hendrik Jan? Ben je wakker?', 'Hendrik Jan… thee?', 'Klop klop. Muntthee!', 'Hé, slaapkop!', 'De thee wordt koud, man.'];

export class Nights {
  constructor(app) { this.app = app; this.cam = new THREE.PerspectiveCamera(55, 1, .05, 420); this.t = 0; this.yaw = 0; this.pitch = 0; this.wy = 0; this.wp = 0; this.fi = 1; this.lu = 1; this.on = [1, 0, 0]; this.want = [1, 0, 0]; this.mode = 'titel'; this.v = V(0, 0, 0); this.st = 0; this.gasten = new Set(); this.host = 0; }
  async build() {
    const { A, r, S } = this.app, buf = A.buf('riad/pack.bin'), pk = parsePack(buf), md = this.app.medina, sc = this.scene = new THREE.Scene(); this.lm = A.tex('riad/lm', 0); this.sv = A.tex('riad/sv', 0); this.world = buildWorld(buf, A.from('tex'), md.env, { night: true, own: ['lamp1', 'lamp2', 'lamp3'] }); this.data = pk.data; sc.add(this.world.root); this.parts = this.world.parts; this.probes = new Probes(pk);
    this.sky = skyDome(V(.86, .4, -.3), 1); sc.add(this.sky); this.marco = md.echt; const h = this.hj = new Person(parsePack(A.buf('hendrik/pack.bin')), A.from('hendrik'), md.env, { quality: [.45, .7, 1][this.app.level], world: true }); h.name = 'hendrik'; sc.add(h.root); h.noGround = true; h.root.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(V(-1, 0, 0), V(0, 0, 1), V(0, 1, 0))); h.root.position.set(0, .662, .15); h.pose = POSES.slaap; h.poseW = 1; h.eyesShut = 1; h.want.smile = .3; h.wear({ hideable: ['arms', 'feet', 'bust', 'broek'], show: ['bust'] });
    this.contact = new Contact(1); sc.add(this.contact.mesh); for (const g of Object.values(this.parts)) for (const m of g.children) m.updateMatrix(); this.hud(); this.enter(); this.show(BED); this.pose(0); this.cam.position.set(0, 1.12, 1.72); this.cam.lookAt(0, 1, -2); this.cam.updateMatrixWorld(); for (const g of Object.values(this.parts)) g.visible = true; try { await r.compileAsync(sc, this.cam); } catch { } r.initTexture(this.lm); r.initTexture(this.sv);
  }
  enter() {
    kleed(this.marco, JAS(this.app.S.wear)); this.app.input.key = c => this.key(c);
    W.tLM.value = this.lm; W.tSV.value = this.sv; W.uNK.value = .25; W.uAmb.value = 1; W.uSunV.value = 0; W.uGlow.value = 1; W.uRef.value = 1.2; W.uHaze.value.set(.004, .006, .012, .004); W.uKeyP.value[0].set(.35, 2.28, -.85); W.uKeyP.value[1].set(-3.7, 2.45, -.75); W.uKeyP.value[2].set(3.07, 2.32, -.75); W.uFlash.value.w = CG.uFl.value.w = 0; this.probes.bind(); this.scene.add(this.marco.root); this.marco.hold = 1; const a = this.app.audio; a.wind(.12); a.drone(.02);
  }
  leave() { const a = this.app.audio; a.wind(0); a.drone(0); a.hum(0); a.static(0); this.app.ui.close(); this.box.classList.add('weg'); this.scr?.remove(); this.scr = null; const m = this.marco; m.pose = null; m.root.position.y = 0; m.root.visible = true; m.want.smile = .15; m.want.brows = 0; this.tray(0); if (this.app.medina.marco === m) this.app.medina.scene.add(m.root); else m.root.removeFromParent(); kleed(m, this.app.S.wear); this.host = 0; this.sam = 0; this.gasten.clear(); clearTimeout(this.wt); W.uFlash.value.w = CG.uFl.value.w = 0; W.uBreath.value = 0; }
  resize(w, h) { this.cam.aspect = w / h; this.cam.updateProjectionMatrix(); }

  // ------------------------------------------------ scherm
  hud() {
    const { ui } = this.app, b = this.box = ui.add(el('div', 'hud nacht weg')); this.kl = el('div', 'klok'); this.ol = el('div', 'olie', '<span></span><div class="vat"><b></b></div><div class="gebruik">' + '<i></i>'.repeat(5) + '</div>'); this.ond = el('div', 'onder');
    const zij = (s, d, l, dn) => { const k = el('div', 'kant ' + s), li = el('button', 'licht', ico('licht') + 'Licht'), de = el('button', '', ico('deur') + dn), side = s === 'l' ? -1 : 1; li.addEventListener('pointerdown', () => { this.toggle(l, 1, side); }); for (const e of ['pointerup', 'pointercancel', 'pointerleave']) li.addEventListener(e, () => this.toggle(l, 0, side)); li.addEventListener('contextmenu', e => e.preventDefault()); de.addEventListener('pointerdown', () => this.toggle(d, !this.g?.[d], side)); k.append(li, de); this['b_' + d] = de; this['b_' + l] = li; return k; };
    this.kl_ = zij('l', 'deur', 'lampL', 'Deur'); this.kr_ = zij('r', 'luik', 'lampR', 'Luik'); this.bt = knop('Camera’s', 'cams', () => this.tablet(!this.g?.tab), 'camera'); this.sch = el('div', 'scherm weg', '<div class="cn"></div>'); this.cn = this.sch.firstChild; this.nz = document.createElement('canvas'); this.nz.className = 'ruis weg'; this.nz.width = 96; this.nz.height = 128; this.nx = this.nz.getContext('2d');
    const m = this.map = el('div', 'kaart weg', '<svg viewBox="0 0 196 190"><path d="M98 162L34 120M98 162L162 120M34 120L162 120M34 120L98 82M162 120L98 82M98 82L34 48M98 82L162 48M34 48L98 22M162 48L98 22"/></svg>'); this.mb = {}; for (const [k, [x, y]] of Object.entries(OP)) { const e = this.mb[k] = el('button', '', KAMERS[k].nr + '<br>' + KAMERS[k].naam.replace('Binnenplaats', 'Patio').replace('Slaapkamer', 'Kamer').replace('Dakterras', 'Terras'), () => this.host ? this.ga(k) : this.room(k)); e.style.left = x + 'px'; e.style.top = y + 'px'; m.append(e); } this.bel = knop('Bel', 'bel weg', () => { if (this.g?.klingel(this.g.cam)) { this.bel.classList.add('uit'); } }, 'bel'); this.stop = knop('Stoppen', 'stoppen', () => this.pauze(), 'weg');
    this.sl = el('div', 'sluip weg', '<b></b><span></span>'); this.pk = knop('Naar binnen!', 'hoofd pakknop weg', () => this.app.samen.net.stuur({ k: 'r', s: 'in' }, this.host), 'deur'); b.append(this.sl, this.pk);
    b.append(this.nz, this.sch, this.kl, this.ol, this.ond, this.kl_, this.kr_, this.map, this.bel, this.bt, this.stop);
  }
  key(c) { if (this.mode !== 'spel') return; const g = this.g; if (c === 'KeyA') this.toggle('deur', !g.deur, -1); if (c === 'KeyD') this.toggle('luik', !g.luik, 1); if (c === 'KeyQ') this.toggle('lampL', !g.lampL, -1); if (c === 'KeyE') this.toggle('lampR', !g.lampR, 1); if (c === 'Space') this.tablet(!g.tab); if (/^Digit[1-7]$/.test(c) && g.tab) this.room(Object.keys(KAMERS)[+c[5] - 1]); if (c === 'KeyB' && g.tab) this.bel.click(); }
  toggle(k, v, side) { const g = this.g; if (this.mode !== 'spel' || !g || g.tab || !!g[k] === !!v) return; if (!g.zet(k, v)) { if (v) this.app.audio.no(); return; } const a = this.app.audio; if (k === 'deur' || k === 'luik') { a.thump(.8, side * .6); this.wy = side * .74; } else { if (v) { a.tik(); this.wy = side * .74; } } this.knoppen(); }
  knoppen() { const g = this.g; for (const k of ['deur', 'luik', 'lampL', 'lampR']) this['b_' + k].classList.toggle('aan', !!g[k]); }
  tablet(v) { const g = this.g; if (this.mode !== 'spel' || !g || g.donker && v) return; if (v) { g.zet('lampL', 0); g.zet('lampR', 0); } if (!g.zet('tab', v) && v) return; if (!v) g.tab = 0; this.app.audio.blip(); this.knoppen(); this.view(); }
  view() { const t = !!this.g?.tab; for (const e of [this.sch, this.nz, this.map]) e.classList.toggle('weg', !t); this.bel.classList.toggle('weg', !t || this.g.n < 3); for (const e of [this.kl_, this.kr_]) e.classList.toggle('weg', t); this.ond.classList.toggle('hoog', t); this.bt.lastChild.textContent = t ? 'Sluiten' : 'Camera’s'; this.app.audio.static(t ? .012 : 0); this.app.audio.hum(t ? .02 : 0); if (t) this.room(this.g.cam); else this.show(BED); }
  room(k) { const g = this.g; g.cam = k; for (const n in this.mb) this.mb[n].classList.toggle('aan', n === k); this.cn.innerHTML = `${KAMERS[k].naam}<div class="rec">● OPNAME ${KAMERS[k].nr}</div>`; this.st = 1; this.app.audio.blip(); this.show(CAM[k]); }
  show(c) { this.c = c; for (const [n, g] of Object.entries(this.parts)) g.visible = c.d.includes(n); W.uKeyP.value[3].set(...c.k); }
  say(t, ms = 3400) { const e = this.ond; e.textContent = t; e.style.opacity = 1; clearTimeout(this._o); this._o = setTimeout(() => e.style.opacity = 0, ms); }

  // ------------------------------------------------ titel, begin en einde
  screen(html, ...btn) { this.scr?.remove(); const s = this.scr = this.app.ui.add(el('div', 'midden nachtkaart', html)); const r = el('div', 'rij'); r.append(...btn); s.append(r); return s; }
  title() {
    const S = this.app.S; this.mode = 'titel'; this.g = null; this.sam = 0; this.box.classList.add('weg'); this.app.input.on = false; this.hj.pose = POSES.slaap; this.hj.eyesShut = 1; this.hj.want.smile = .3; W.uAmb.value = 1.3; this.want = [1, 1, 0]; this.tray(0); this.show(CAM.kamer); W.uKeyP.value[3].set(...BED.k); const n = Math.min(6, S.night || 1);
    this.screen(`<div class="fn">Five Nights<em>with Marco</em></div><p>Hendrik Jan wil slapen.<br>Marco wil muntthee. Nu.</p>`, knop(n === 6 ? 'Nachtmerrie' : `Nacht ${n}`, 'hoofd', () => this.begin(n), 'ster'), ...(this.app.samen.er ? [knop('Samen', 'goud', () => this.vraag(n), 'praat')] : []), ...(n > 1 ? [knop('Nacht 1', '', () => this.begin(1))] : []), knop('Terug naar buiten', '', () => this.uit(), 'weg'));
  }
  uit() { this.tok = null; if (this.host) this.app.samen.net.stuur({ k: 'r', s: 'stop' }, this.host); this.eind('gestopt'); this.scr?.remove(); this.scr = null; this.app.back(); }
  pauze() { if (this.host) { this.uit(); return; } if (this.mode !== 'spel') return; this.mode = 'pauze'; this.screen('<h1>Pauze</h1><p>Marco wacht beleefd.</p>', knop('Verder', 'hoofd', () => { this.scr.remove(); this.scr = null; this.mode = 'spel'; }), knop('Stoppen', '', () => { this.eind('gestopt'); this.title(); })); }
  async begin(n) {
    this.scr?.remove(); this.scr = null; this.mode = 'bel'; this.app.audio.bell(); const tok = this.tok = {}; for (const t of this.sam ? [] : BELT[n]) { await this.app.ui.say('Omar aan de telefoon', t, ['Oké']); if (this.tok !== tok || this.app.mode !== this) return; }
    this.g = new Night(n); this.g.mens = this.sam && this.gasten.size > 0; this.g.adem = 3; this.solo(1); this.mode = 'spel'; this.app.input.on = false; this.yaw = this.wy = 0; this.pitch = this.wp = 0; this.want = [1, 0, 0]; W.uAmb.value = 1; this.box.classList.remove('weg'); this.bel.classList.remove('uit'); this.knoppen(); this.view(); this.klok(); this.app.ui.place(`Nacht ${n}`, '12 uur · hou vol tot 6 uur'); if (n === 1) setTimeout(() => this.g?.n === 1 && this.say(this.app.mobile ? 'Hou Licht ingedrukt om te kijken. Sleep om rond te kijken.' : 'Q/E = licht · A/D = deur en luik · spatie = camera’s', 6000), 2600);
  }
  klok() { this.kl.innerHTML = `${UREN[this.g.uur]} uur<small>Nacht ${this.g.n}</small>`; }
  gehaald() {
    this.eind('gehaald'); const { S, audio } = this.app, n = this.g.n, geld = 150 + 60 * n; this.mode = 'einde'; this.box.classList.add('weg'); audio.static(0); audio.hum(0); audio.dawn(); this.want = [1, 1, 1]; W.uAmb.value = 3; this.hj.pose = POSES.duim; this.hj.eyesShut = 0; this.hj.want.smile = .52; this.show(CAM.kamer); W.uKeyP.value[3].set(...BED.k); S.night = Math.max(S.night || 1, Math.min(6, n + 1)); S.best = Math.max(S.best || 0, n); S.bank += geld; S.done.nacht = 1; this.app.save();
    this.screen(`<h1>6 uur</h1><p>${n >= 5 ? 'Vijf nachten! Hendrik Jan is uitgerust.<br>Vooruit dan, Marco: nu wél muntthee.' : 'Hendrik Jan heeft heerlijk geslapen.'}<br><b>+${geld} DH</b> vakantiegeld op de rekening</p>`, knop(n < 6 ? (n === 5 ? 'Nachtmerrie' : `Nacht ${n + 1}`) : 'Nog een keer', 'hoofd', () => this.weer(Math.min(6, n + 1)), 'ster'), knop('Naar de medina', '', () => this.uit(), 'weg'));
  }
  wakker() {
    this.eind('wakker'); const { audio, ui } = this.app, g = this.g; this.mode = 'schrik'; g.tab = 0; this.view(); this.box.classList.add('weg'); audio.boo(); audio.speak('Hendrik Jan! Opstaan! De thee is klaar!', { pitch: .8, rate: 1.1 }); navigator.vibrate?.([120, 60, 220]); this.bt0 = 0; this.yaw = this.wy = 0; this.pitch = this.wp = 0; const b = ui.add(el('div', 'schrik', '<b>BOE!</b>')); setTimeout(() => { b.firstChild.textContent = 'HENDRIK JAN! OPSTAAN!'; b.classList.add('klein'); }, 1150); setTimeout(() => { b.remove(); if (this.mode !== 'schrik' || this.app.mode !== this) return; this.mode = 'verloren'; this.tray(1); this.screen(`<h1>De thee is klaar!</h1><p>Om ${UREN[g.uur]} uur ’s nachts zit Hendrik Jan<br>aan de muntthee met Marco.</p>`, knop('Nog een keer', 'hoofd', () => this.weer(g.n), 'draai'), knop('Naar de medina', '', () => this.uit(), 'weg')); }, 2900);
  }
  // ------------------------------------------------ samen: de een slaapt, de ander is Marco
  net(o, i) { const n = this.app.samen.net; if (i) n.stuur({ k: 'r', ...o }, i); else for (const g of this.gasten) n.stuur({ k: 'r', ...o }, g); }
  eind(hoe) { if (this.g?.mens) this.net({ s: 'eind', hoe, n: this.g.n, u: this.g.uur }); }
  weer(n) { this.sam && this.app.samen.er ? this.vraag(n) : (this.sam = 0, this.begin(n)); }
  vraag(n) { this.sam = 1; this.mode = 'titel'; this.wn = n; this.gasten.clear(); this.app.samen.net.stuur({ k: 'r', s: 'vraag', n }); this.screen('<h1>Wie is Marco?</h1><p>Je vrienden krijgen nu een uitnodiging.<br>Zodra iemand ja zegt, begint de nacht.</p>', knop('Nog een keer vragen', '', () => this.vraag(n), 'praat'), knop('Speel tegen de computer', '', () => { this.sam = 0; this.begin(n); }), knop('Terug', '', () => this.title(), 'weg')); }
  solo(v) { for (const e of [this.ol, this.kl_, this.kr_, this.bt]) e.classList.toggle('weg', !v); this.sl.classList.toggle('weg', !!v); this.pk.classList.add('weg'); for (const b of Object.values(this.mb)) b.classList.remove('kan', 'nee', 'aan'); }
  netWeg(i) { if (this.app.mode !== this) return; if (this.host && (i === this.host || !i)) { this.app.ui.toast('De slaper is weg.'); this.uit(); return; } if (i) this.gasten.delete(i); else this.gasten.clear(); if (this.g?.mens && !this.gasten.size) { this.g.mens = false; this.g.adem = 0; if (this.mode === 'spel') this.say('Marco doet het nu weer zelf (computer)', 3000); } }
  netRiad(i, sp, m) {
    if (this.app.mode !== this) return; const g = this.g;
    if (m.s === 'mee' && !this.host) { if (this.mode === 'titel' && this.sam) { this.gasten.add(i); kleed(this.marco, JAS(sp.w)); if (!this.wt) this.wt = setTimeout(() => { this.wt = 0; if (this.mode === 'titel' && this.gasten.size) { this.begin(this.wn); this.app.ui.toast([...this.gasten].map(x => this.app.samen.naam(x)).join(' en ') + ' sluipt als Marco'); } }, 900); } else if (this.mode === 'spel' && this.sam) { this.gasten.add(i); g.mens = true; } else this.net({ s: 'nee' }, i); return; }
    if (this.gasten.has(i) && this.mode === 'spel' && g?.mens) { if (m.s === 'ga' && (CAM[m.w] || POST[m.w])) g.ga(m.w); if (m.s === 'in') g.gaBinnen(); if (m.s === 'stop') this.netWeg(i); return; }
    if (i !== this.host) return; if (m.s === 'nee') { this.app.ui.toast('Deze nacht is al voorbij.'); this.uit(); }
    if (m.s === 'vraag') this.screen('<h1>Nog een nacht?</h1><p>' + this.app.samen.naam(i) + ' ligt weer in bed.</p>', knop('Ja, sluipen!', 'hoofd', () => this.sluip(i)), knop('Naar de medina', '', () => this.uit(), 'weg'));
    if (m.s === 'st' && Array.isArray(m.v)) { const [w, p, d, l, a, b, t, c, u, bi, dk, ad, n] = m.v; if (!(CAM[w] || POST[w])) return; const o = this.g, nw = !o || o.waar !== w; this.g = { n: +n || 1, waar: w, plek: p | 0, deur: +!!d, luik: +!!l, lampL: +!!a, lampR: +!!b, kijkt: t && c === w, tab: 0, uur: Math.min(6, Math.max(0, u | 0)), binnen: bi ? 1 : 0, donker: dk ? 1 : 0, adem: Math.min(9, +ad || 0) }; if (this.mode !== 'sluip') { this.mode = 'sluip'; this.scr?.remove(); this.scr = null; this.box.classList.remove('weg'); this.solo(0); this.map.classList.remove('weg'); this.bel.classList.add('weg'); W.uAmb.value = 1.4; } if (nw) { this.app.audio.creep(1); this.st = 1; this.show(SL[w] || CAM[w]); } if (o && (w === 'deur' && o.deur !== this.g.deur || w === 'raam' && o.luik !== this.g.luik)) this.app.audio.thump(1); this.sluipHud(); }
    if (m.s === 'eind') this.sluipEind(m);
  }
  // jij bent Marco
  sluip(i) { this.host = i; this.sam = 1; this.g = null; this.mode = 'titel'; this.box.classList.add('weg'); this.hj.pose = POSES.slaap; this.hj.eyesShut = 1; this.show(CAM.kamer); kleed(this.marco, JAS(this.app.S.wear)); W.uAmb.value = 1.3; this.want = [1, 1, 0]; this.screen('<h1>Jij bent Marco</h1><p>Sluip via de kaart naar de deur of het raam<br>en maak Hendrik Jan wakker. Hij hoort je aankomen!</p>', knop('Terug', '', () => this.uit(), 'weg')); this.app.samen.net.stuur({ k: 'r', s: 'mee' }, i); }
  ga(k) { const g = this.g; if (!g) return; if (k === 'kamer') k = g.waar === 'galerij' ? 'deur' : g.waar === 'terras' ? 'raam' : k; if (k === 'kamer') { this.say('Je moet eerst naar de galerij (deur) of het terras (raam).', 2600); return; } this.app.samen.net.stuur({ k: 'r', s: 'ga', w: k }, this.host); }
  sluipHud() {
    const g = this.g, bij = g.waar === 'deur' || g.waar === 'raam', bu = new Night(1); bu.waar = g.waar; const mag = bu.buren.map(k => k === 'deur' || k === 'raam' ? 'kamer' : k), hier = g.waar === 'deur' ? 'galerij' : g.waar === 'raam' ? 'terras' : g.waar; for (const k in this.mb) { const b = this.mb[k].classList; b.toggle('aan', bij ? k === 'kamer' : k === hier); b.toggle('kan', mag.includes(k)); b.toggle('nee', !mag.includes(k) && !(bij ? k === 'kamer' : k === hier)); }
    const dicht = g.waar === 'deur' ? g.deur : g.luik, wacht = g.adem > .05; this.klok(); this.sl.classList.toggle('gezien', !!g.kijkt); this.sl.firstChild.textContent = g.binnen ? 'Je bent binnen!' : g.donker ? 'Het licht is uit…' : bij ? (dicht ? (g.waar === 'deur' ? 'De deur is dicht' : 'Het luik is dicht') : g.waar === 'deur' ? 'De deur staat open!' : 'Het luik staat open!') : g.kijkt ? 'Hendrik Jan kijkt naar je!' : KAMERS[g.waar].naam; this.sl.lastChild.textContent = g.binnen || g.donker ? 'Even wachten…' : wacht ? `Stil blijven staan… ${Math.ceil(g.adem)}` : bij ? (dicht ? 'Wacht tot hij opendoet, of probeer de andere kant.' : 'Nu!') : 'Tik op een kamer naast je.'; this.pk.classList.toggle('weg', !bij || !!dicht || wacht || !!g.binnen || !!g.donker);
  }
  sluipEind(m) { const gelukt = m.hoe === 'wakker', stop = m.hoe === 'gestopt', n = this.app.samen.naam(this.host), h = this.hj; this.mode = 'einde'; this.g = null; this.box.classList.add('weg'); this.want = [1, 1, 1]; W.uAmb.value = 3; this.show(CAM.kamer); h.eyesShut = gelukt ? 0 : 1; h.want.brows = gelukt ? 1 : 0; h.want.smile = gelukt ? .1 : .4; h.pose = POSES.slaap; if (gelukt) { this.app.audio.boo(); if (!this.app.S.done.wek) { this.app.S.done.wek = 1; } this.app.S.dh += 100; this.app.save(); } else this.app.audio.dawn(); this.screen(gelukt ? `<h1>BOE! Gelukt!</h1><p>${n} is wakker. Tijd voor muntthee!<br><b>+100 DH</b> van Omar</p>` : stop ? `<h1>Gestopt</h1><p>${n} is uit bed gestapt.</p>` : `<h1>6 uur</h1><p>${n} heeft heerlijk doorgeslapen.<br>Volgende keer beter, Marco.</p>`, knop('Naar de medina', 'hoofd', () => this.uit(), 'weg')); }
  tray(v) { const t = this.parts?.theeblad; if (!t) return; t.visible = !!v; this.hasTray = !!v; }

  // ------------------------------------------------ elke tik
  events(ev) {
    const a = this.app.audio, g = this.g; for (const e of ev) {
      if (e.k === 'loop') { const z = e.naar === 'deur' ? -1 : e.naar === 'raam' ? 1 : 0; if (z) { a.creep(1.6, z * .85); this.say(z < 0 ? '(voetstappen links, bij de deur)' : '(voetstappen rechts, bij het raam)', 2400); } else if (e.naar === 'galerij' || e.naar === 'terras') { a.creep(.8, e.naar === 'galerij' ? -.6 : .6); this.say('(gekraak op de trap…)', 1800); } else a.creep(.25); if (g.tab && (g.cam === e.van || g.cam === e.naar)) { this.st = 1.4; a.noise({ f: 2600, q: .3, d: .5, a: .12 }); } }
      if (e.k === 'klop') { const z = e.bij === 'deur' ? -1 : 1; a.knock(z * .8); this.say('Marco: “' + ROEP[Math.random() * ROEP.length | 0] + '”', 3000); }
      if (e.k === 'uur') { this.klok(); a.bell(); } if (e.k === 'bel') { a.bell(); this.say('(rinkeldekinkel in de kamer: ' + KAMERS[e.kamer].naam.toLowerCase() + ')', 2200); }
      if (e.k === 'donker') { a.thump(1); this.view(); this.knoppen(); this.say('De olie is op…', 3200); } if (e.k === 'gehaald') { this.gehaald(); return; } if (e.k === 'wakker') { this.wakker(); return; }
    }
  }
  pose(dt) {
    const m = this.marco, r = m.root, g = this.g; let s = null, vis = true; m.want.brows = 0; m.want.smile = .32; m.lift = 0;
    if (this.mode === 'schrik' || this.mode === 'verloren') { const back = this.mode === 'schrik', c = this.cam.position; this.bt0 = (this.bt0 || 0) + dt; if (back) { const k = Math.min(1, this.bt0 / .16), d = 1.5 - .86 * k; r.position.set(c.x, c.y - m.height + .20 - .3 * (1 - k), c.z - d); r.rotation.y = 0; m.pose = POSES.boe; m.want.smile = 1; m.want.brows = 1; m.want.open = m.mouth = 0; m.nextBlink = 2; } else { m.mouth = 0; r.position.set(.1, 0, -1.55); r.rotation.y = .04; m.pose = POSES.blad; m.want.smile = 1; } }
    else {
      m.mouth = 0; m.pose = POSES.sluip; if (this.mode === 'sluip' && g) { s = g.binnen ? [.9, 0, -1.4, -.2] : POST[g.waar] || CAM[g.waar].m[g.plek % CAM[g.waar].m.length]; if (g.binnen && this.c !== CAM.kamer) this.show(CAM.kamer); m.want.smile = .5; } else if (this.mode === 'titel') s = [-2.95, 0, -.75, H - .5]; else if (this.mode === 'einde' || !g) vis = false; else if (g.binnen) { s = [.9, 0, -1.4, -.2]; } else if (g.waar === 'deur' || g.waar === 'raam') { s = POST[g.waar]; const dicht = g.waar === 'deur' ? g.deur : g.luik; vis = !g.donker || Math.sin(this.t * 2.1) > -.2; if (dicht) vis = false; } else { const L = CAM[g.waar].m; s = L[g.plek % L.length]; if (g.tab && g.cam !== g.waar && !(g.cam === 'kamer')) vis = false; if (!g.tab) vis = false; }
      if (s) { r.position.set(s[0], s[1], s[2]); r.rotation.y = s[3]; }
    }
    r.visible = vis; if (this.hasTray) { const t = this.parts.theeblad; t.position.set(r.position.x, 1.04, r.position.z + .40); t.rotation.y = 0; }
    m.lookW[0] = m.lookW[1] = 0; if (vis) { m.update(dt, 0); m.light(this.probes, r.position.y, 1, W.uLamp.value); } const h = this.hj; h.root.visible = this.c === CAM.kamer && this.mode !== 'verloren'; if (h.root.visible) { h.update(dt, 0); h.light(this.probes, .1, 1, W.uLamp.value); }
  }
  update(dt) {
    this.t += dt; W.uTime.value += dt; const t = this.t, { input, audio } = this.app, g = this.g; W.uBreath.value = .012 + .014 * Math.sin(t * 1.35);
    if (this.mode === 'sluip' && g) { this.want = [.8, Math.max(g.lampL, g.waar === 'galerij' || g.waar === 'deur' ? .6 : 0), Math.max(g.lampR, g.waar === 'terras' || g.waar === 'raam' ? .6 : 0)]; if (g.donker) this.want = [0, .12, .12]; if ((this.sn = (this.sn || 0) - dt) < 0) { this.sn = 4.6 + Math.random(); audio.snore(); } }
    if (g?.mens && (this.nt = (this.nt || 0) + dt) > .12) { this.nt = 0; const q = this.mode === 'spel' || this.mode === 'pauze'; if (q) this.net({ s: 'st', v: [g.waar, g.plek, g.deur, g.luik, g.lampL, g.lampR, g.tab, g.cam, g.uur, g.binnen ? 1 : 0, g.donker ? 1 : 0, +g.kan.toFixed(1), g.n] }); }
    if (this.mode === 'spel') { this.events(g.stap(dt).slice()); if (this.mode === 'spel') { this.ol.firstChild.textContent = 'Lampolie ' + Math.ceil(g.olie) + '%'; this.ol.children[1].firstChild.style.width = g.olie + '%'; const u = g.gebruik + 1; [...this.ol.lastChild.children].forEach((e, i) => e.classList.toggle('a', !g.donker && i < u)); this.bel.classList.toggle('uit', g.bel > 0); this.want = g.donker ? [0, 0, 0] : [.8, g.lampL, g.lampR]; if (g.tab) { if (g.cam === 'galerij') this.want[1] = .55; if (g.cam === 'terras') this.want[2] = .55; } audio.drone(.02 + (g.waar === 'deur' || g.waar === 'raam' ? .10 : g.waar === 'galerij' || g.waar === 'terras' ? .045 : 0)); if ((this.sn = (this.sn || 0) - dt) < 0) { this.sn = 4.6 + Math.random(); audio.snore(); } } }
    // lampen, deur en luik bewegen
    for (let i = 0; i < 3; i++) { const fl = this.mode === 'schrik' && i ? 0 : 1; this.on[i] += (this.want[i] * fl - this.on[i]) * damp(this.want[i] ? 16 : 11, dt); const k = this.on[i] * (1 + .05 * Math.sin(t * 11 + i * 2) + .04 * Math.sin(t * 17.3 + i)) * (g?.donker && g.donker < .9 ? Math.random() : 1), L = this.data.lampk[i], y = (L[0] + L[1] + L[2]) / 3 * .34; W.uLamp.value[i].setRGB((L[0] * .66 + y) * k, (L[1] * .72 + y) * k, (L[2] * .85 + y) * k); for (const m of this.parts['lamp' + (i + 1)]?.children || []) if (m.material.userData.glow) m.material.userData.glow.value = .02 + k; }
    const spd = (x, to, v) => x + cl(to - x, -v * dt, v * dt); this.fi = spd(this.fi, g?.deur ? 0 : 1, 6); this.lu = spd(this.lu, g?.luik ? 0 : 1, 7); const d = this.parts.deur, l = this.parts.luik; d.position.set(-2.5, 0, -1.28); d.rotation.y = -H + this.fi * 2.88; l.position.set(2.46, .74 + this.lu * 1.75, -.75); l.rotation.y = -H; if (this.lu > .98) l.visible = false; else if (this.c.d.includes('luik')) l.visible = true;
    // camera
    const [lx, ly] = input.take(), c = this.cam, por = c.aspect < 1; let fov, ex;
    if (this.mode === 'titel' || this.mode === 'einde') { const e = this.mode === 'einde' ? .4 : .25, k = Math.sin(t * .22) * .12; c.position.set(-.95 + k, 1.52, -.25 + k * .5); c.lookAt(por ? -.12 : -.5, .80, 1.25); fov = por ? 62 : 44; ex = 1.9 + e; }
    else if (this.mode === 'sluip') { const C = this.c, k = Math.sin(t * .35) * .06; c.position.set(...C.p); c.lookAt(...C.q); c.rotateY(k); fov = por ? 80 : 58; ex = 2.6; }
    else if (g?.tab) { const C = this.c, k = Math.sin(t * .35) * .10; c.position.set(...C.p); c.up.set(0, 1, 0); this.v.set(...C.q); c.lookAt(this.v); c.rotateY(k); fov = por ? 84 : 62; ex = 3; }
    else { const k = 2.4 / Math.min(innerWidth, innerHeight); this.wy = cl(this.wy - lx * k, -1.05, 1.05); this.wp = cl(this.wp + ly * k * .6, -.5, .4); if (this.mode === 'verloren' || this.mode === 'schrik') this.wy = this.wp = 0; this.yaw += (this.wy - this.yaw) * damp(9, dt); this.pitch += (this.wp - this.pitch) * damp(9, dt); const sh = this.mode === 'schrik' ? .02 * Math.exp(-(this.bt0 || 0) * 1.5) : 0; c.position.set((Math.random() - .5) * sh, 1.12 + Math.sin(t * 1.35) * .004 + (Math.random() - .5) * sh, 1.72); const cp = Math.cos(this.pitch - .03); this.v.set(Math.sin(this.yaw) * cp, Math.sin(this.pitch - .03), -Math.cos(this.yaw) * cp).add(c.position); c.lookAt(this.v); fov = por ? 74 : 58; ex = 1.7; }
    c.fov = fov; c.updateProjectionMatrix(); const o = this.app.ui.cover(), w = innerWidth, hh = innerHeight; if (o[0] + o[1] > .002) c.setViewOffset(w, hh, o[0] * w * .5, o[1] * hh * .5, w, hh); else if (c.view) c.clearViewOffset(); c.updateMatrixWorld(true); this.app.r.toneMappingExposure = ex;
    const fw = this.mode === 'schrik' ? 3.4 : this.mode === 'verloren' ? 1.2 : 0; for (const u of [W.uFlash.value, CG.uFl.value]) u.set(c.position.x + .25, c.position.y + .35, c.position.z - .1, fw); if (!fw && (this.mode === 'titel' || this.mode === 'einde')) CG.uFl.value.set(-.9, 1.5, .5, this.mode === 'einde' ? 1.5 : .55);
    this.pose(dt); const mr = this.marco.root; this.contact.update([this.marco], () => mr.position.y); this.contact.mesh.visible = mr.visible && this.mode !== 'schrik'; this.sky.position.copy(c.position);
    for (const n in this.parts) { const p = this.parts[n]; if (p.visible) p.updateMatrixWorld(true); }
    if (g?.tab && (this.ntik = !this.ntik)) { this.st = Math.max(0, this.st - dt * 4); const im = this.nx.createImageData(96, 128), q = im.data; for (let i = 0; i < q.length; i += 4) { q[i] = q[i + 1] = q[i + 2] = Math.random() * 255; q[i + 3] = 255; } this.nx.putImageData(im, 0, 0); this.nz.style.opacity = .07 + Math.min(1, this.st) * .8; }
  }
  render(r) { r.render(this.scene, this.cam); }
}
