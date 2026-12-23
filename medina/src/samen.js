// Samen spelen: vrienden op dezelfde hotspot lopen rond in dezelfde medina
import * as THREE from 'three';
import qrcode from 'qrcode-generator';
import { Net } from './net.js';
import { Person, POSES } from './person.js';
import { parsePack } from './pack.js';
import { dress, G } from './goods.js';
import { el, knop, ico } from './ui.js';
import { Praat } from './praat.js';

const damp = (k, dt) => 1 - Math.exp(-k * dt), wrap = a => Math.atan2(Math.sin(a), Math.cos(a)), num = (x, a, b, d = 0) => Number.isFinite(x) ? Math.min(b, Math.max(a, x)) : d;
export const schoon = (s, n = 16) => String(s ?? '').replace(/[<>&"'`\u0000-\u001f]/g, '').trim().slice(0, n);
const OVER = { marco: 'Komt voor de zon en een scherpe prijs. Altijd in zijn beige jas, mét vlek.', leon: 'Groene pufferjas, witte polo. Laat zich geen toeristenprijs aansmeren.', justin: 'Witte hoodie, brede lach. Krijgt van elke verkoper een glas thee.', hendrik: 'Net wakker in de riad. Loopt in pyjama door de medina.' }, KIJK = { marco: 'zakken', leon: 'zakken', justin: 'zwaai', hendrik: 'schouders' };
export const WIE = { marco: 'Marco', leon: 'Leon', justin: 'Justin', hendrik: 'Hendrik Jan' }, PAKKET = { marco: 'marco', leon: 'leon', justin: 'justin', hendrik: 'riad' };
// wat je naar elkaar kunt roepen: [knop, tekst, houding]
const ROEP = [['Zwaai', 'Hé!', 'zwaai'], ['Kom mee', 'Yallah, kom mee!', 'geef'], ['Thee?', 'Muntthee?', 'hart'], ['Te duur', 'Veel te duur!', 'schouders'], ['Haha', 'Hahaha!', 'armen'], ['Wacht', 'Wacht op mij!', 'zwaai']];

export const kleed = dress;
export const netjes = w => { const o = { top: 'jas', voet: 'sneakers', hoofd: null, bril: null, nek: null }; for (const s in o) if (w && Object.hasOwn(G, w[s]) && G[w[s]].slot === s) o[s] = w[s]; return o; };

export class Samen {
  constructor(app) { this.app = app; this.net = new Net(); this.sp = new Map(); this.t = 0; this.v = new THREE.Vector3(); const h = this.net.h, { ui, audio } = app;
    h.aan = () => { this.ik(); this.net.stuur({ k: 'wie' }); this.praat.meld(); this.hud(); }; h.uit = () => { ui.toast('Verbinding kwijt. Ik probeer het opnieuw…'); this.hud(); app.nights?.netWeg(0); this.praat.uit(); }; h.vol = () => ui.toast('Er doen al acht spelers mee.');
    h.nieuw = i => { this.ik(i); this.praat.meld(i); this.hud(); }; h.wie = i => { this.ik(i); this.praat.meld(i); }; h.weg = i => { const s = this.sp.get(i); if (s) { if (s.zit) app.woestijn?.netZ(i, { z: [-1, 0] }); ui.toast(s.naam + ' is weg'); this.ruim(s); this.sp.delete(i); } this.praat.weg(i); this.hud(); app.nights?.netWeg(i); };
    h.ik = (i, m) => { const s = this.sp.get(i), wie = WIE[m.wie] ? m.wie : 'marco', naam = schoon(m.n) || WIE[wie]; if (!s) { this.sp.set(i, { i, wie, naam, w: netjes(m.w), x: 0, z: 0, y: 0, v: 0, m: 0 }); if (m.klaar) this.komt(naam); } else { if (s.wie !== wie) this.ruim(s); if (m.klaar && !s.klaar) this.komt(naam); Object.assign(s, { wie, naam, w: netjes(m.w) }); if (s.p) kleed(s.p, s.w); if (s.lab) s.lab.firstChild.textContent = naam; } this.sp.get(i).klaar = !!m.klaar; this.hud(); };
    h.p = (i, m) => { const s = this.sp.get(i); if (!s) return; const [x, z, y, v, md] = Array.isArray(m.p) ? m.p : []; Object.assign(s, { tx: num(x, (md | 0) === 3 ? -470 : -20, (md | 0) === 3 ? 470 : 20), tz: num(z, (md | 0) === 3 ? -470 : -30, (md | 0) === 3 ? 470 : 30), ty: num(y, -99, 99), tv: num(v, 0, 5), m: md | 0 }); if (!s.er) { s.x = s.tx; s.z = s.tz; s.y = s.ty; s.er = 1; } };
    h.b = (i, m) => app.woestijn?.netB(i, m); h.z = (i, m) => app.woestijn ? app.woestijn.netZ(i, m) : 0; h.bv = i => { const d = app.woestijn; if (d && app.mode === d) { d.zeg(i); d.buggies.forEach(b => { if (d.b === b && d.st === 0 || !b.zit[0] && ![...this.sp.values()].some(s => s.m === 3 && s.i < this.net.id && s.i !== i)) d.stuurBuggy(b, i); }); } }; h.bt = () => { if (app.mode === app.woestijn) app.woestijn.toet(); }; h.bl = (i, m) => ui.toast(`${this.naam(i)} reed de rally in ${num(m.t, 0, 999)} s`, 4000);
    h.e = (i, m) => { const s = this.sp.get(i), r = ROEP[m.e | 0]; if (!s?.p || !r) return; this.roept(s.p, r); };
    this.praat = new Praat(app, this);
    h.r = (i, m) => { const s = this.sp.get(i); if (s) this.riad(i, s, m); };
  }
  komt(n) { this.app.ui.toast(n + ' loopt nu ook rond!'); this.app.audio.bell?.(); }
  get er() { return this.net.on && this.sp.size > 0; }
  naam(i) { return this.sp.get(i)?.naam || 'Iemand'; }
  ik(aan = 0) { const S = this.app.S; this.net.stuur({ k: 'ik', n: S.naam || '', wie: S.wie || 'marco', w: S.wear, klaar: !this.app.medina?.ttl }, aan); }
  ruim(s) { if (s.p) { const m = this.app.medina; m.people.splice(m.people.indexOf(s.p), 1); s.p.root.removeFromParent(); s.p = null; } s.lab?.remove(); s.lab = null; }
  roept(p, r) { p.pose = POSES[r[2]]; this.app.ui.bubble(p, r[1], 2.8); p.want.smile = .8; clearTimeout(p._rt); p._rt = setTimeout(() => { p.pose = null; p.want.smile = .2; }, 2600); }
  // figuur van een andere speler maken (gebruikt hetzelfde model, eigen kleren)
  async maak(s) {
    const m = this.app.medina, A = this.app.A; s.bezig = 1; try { await A.bundle(PAKKET[s.wie]); if (!this.sp.has(s.i)) return; const pk = m['pk_' + s.wie] ||= parsePack(A.buf(s.wie + '/pack.bin')), p = new Person(pk, A.from(s.wie), m.env, { quality: [.25, .4, .7][this.app.level], world: true }); p.name = s.wie; p.speler = s; p.r = .28; kleed(p, s.w); s.p = p; m.scene.add(p.root); m.people.push(p); s.lab = this.app.ui.root.insertBefore(el('div', 'naamkaart', `<b>${s.naam}</b><i></i>`), this.app.ui.root.firstChild); } catch (e) { console.warn(e); s.fout = 1; } s.bezig = 0;
  }
  // andere spelers bewegen; per tik een paar bytes over de hotspot
  update(dt) {
    this.praat.update(dt); if (!this.net.on) return; const app = this.app, wo = app.mode === app.woestijn && !!app.woestijn, md = wo ? app.woestijn : app.medina, P = md.P, zn = wo ? 3 : 0; this.t += dt; const r = app.mode === app.nights ? 1 : 0;
    if (this.t > .08) { const p = [+P.x.toFixed(2), +P.z.toFixed(2), +P.yaw.toFixed(2), +(P.v || 0).toFixed(1), md.ttl ? 2 : r || zn], s = p.join(); if (s !== this.oud || this.t > 1) { this.oud = s; this.t = 0; this.net.stuur({ k: 'p', p }); } }
    for (const s of this.sp.values()) {
      if (!s.er) continue; if (!s.p && !s.bezig && !s.fout && (s.m === 0 || s.m === 3)) this.maak(s); const p = s.p; if (!p) continue; s.hier = s.m === zn; if (s.hier && p.root.parent !== md.scene) md.scene.add(p.root); if (s.m !== 3 && s.zit) app.woestijn?.netZ(s.i, { z: [-1, 0] }); if (!s.hier) { p.root.visible = false; s.lab.style.opacity = 0; continue; }
      const dx = s.tx - s.x, dz = s.tz - s.z, d = Math.hypot(dx, dz), f = d > 3 ? 1 : damp(8, dt); s.x += dx * f; s.z += dz * f; s.y += wrap(s.ty - s.y) * damp(9, dt); const v = d > 3 ? 0 : d * 8; s.v += (Math.max(v > .12 ? v : 0, s.tv * .6 * (d > .02)) - s.v) * damp(9, dt); if (s.v < .05) s.v = 0; p.x = s.x; p.z = s.z; p.v = Math.min(5, s.v); if (!s.zit) p.root.position.set(s.x, md.gy2(s, dt), s.z); if (!s.zit) p.root.rotation.set(0, s.y, 0); const a = wrap(Math.atan2(P.x - s.x, P.z - s.z) - s.y), n = Math.hypot(P.x - s.x, P.z - s.z); p.lookW[0] = n < 4 && Math.abs(a) < 1.5 ? Math.max(-58, Math.min(58, a * 57.3)) : 0;
      if (r) { s.lab.style.opacity = 0; continue; } const c = md.cam, q = this.v.set(s.x, (s.gy || 0) + 2.02, s.z).project(c), on = q.z < 1 && Math.abs(q.x) < 1 && Math.abs(q.y) < 1 && !md.ttl && !app.ui.vel; s.lab.style.opacity = on ? n < 12 ? 1 : .6 : 0; if (p._bub) s.lab.style.opacity = 0; if (on) { s.lab.style.transform = `translate(${((q.x * .5 + .5) * innerWidth) | 0}px,${((.5 - q.y * .5) * innerHeight) | 0}px) translate(-50%,-100%)`; const t = n > 7 ? Math.round(n) + ' m' : ''; if (s.lt !== t) s.lab.lastChild.textContent = s.lt = t; }
    }
  }
  // knoppen in de medina
  hud() { this.praat.toon(); const m = this.app.woestijn && this.app.mode === this.app.woestijn ? this.app.woestijn : this.app.medina; if (!m?.hud) return; if (this.knop && this.knop.parentNode !== m.hud) { m.hud.append(this.knop); this.rij?.remove(); this.rij = null; } if (!this.knop) { this.knop = el('button', 'pil roepknop', '', () => this.roepen()); m.hud.append(this.knop); this.rij = null; } const n = this.sp.size; this.knop.classList.toggle('weg', !n); this.knop.innerHTML = ico('praat') + `<span>${n + 1}</span>`; if (!n) { this.rij?.remove(); this.rij = null; } }
  roepen() { if (this.rij) { this.rij.remove(); this.rij = null; return; } const r = this.rij = el('div', 'roeprij'); ROEP.forEach((t, i) => r.append(knop(t[0], 'klein', () => { this.net.stuur({ k: 'e', e: i }); this.roept(this.app.medina.marco, t); r.remove(); this.rij = null; }))); this.knop.parentNode.append(r); }

  // ------------------------------------------------ wie ben je?
  async kies(titel) {
    const { ui, S } = this.app, m = this.app.mode === this.app.woestijn && this.app.woestijn || this.app.medina; let wie = m.wie, bezig = 0; const was = { ...m.rig.o }, pose = m.marco.pose, yaw = m.P.yaw, vrij = !titel && !m.busy; if (vrij) { m.busy = true; this.app.input.on = false; } m.hud.classList.add('weg');
    const kijk = () => { m.marco.pose = POSES[KIJK[m.wie]]; m.marco.want.smile = .55; }, v = ui.sheet('kies'), kop = el('div', 'wieKop'), r = el('div', 'wieRij'), i = el('input', 'naamveld'), kn = {}; m.orbit({ yaw: titel ? -1.72 : yaw, pitch: .03, d: 3.9, h: 1.02, fov: 34, min: .7, max: 4.2, auto: .12, draai: 1, track: d => 1.02 + Math.max(0, 1.9 - d) * .52 }); kijk();
    i.maxLength = 16; i.placeholder = 'Je naam (mag leeg blijven)'; i.value = S.naam && !Object.values(WIE).includes(S.naam) ? S.naam : ''; i.autocomplete = 'off'; i.setAttribute('aria-label', 'Je naam'); i.addEventListener('keydown', e => e.stopPropagation());
    const zet = () => { kop.innerHTML = `<h2>${WIE[wie]}</h2><p>${OVER[wie]}</p>`; for (const k in kn) { kn[k].classList.toggle('goud', k === wie); kn[k].setAttribute('aria-pressed', k === wie); } };
    // elke keuze staat meteen in beeld; snel doortikken laadt alleen de laatste
    const pak = async k => { wie = k; zet(); if (bezig) return; bezig = 1; v.classList.add('laadt'); while (m.wie !== wie) { const w = wie; try { await m.wissel(w); } catch (e) { console.warn(e); ui.toast(`${WIE[w]} laden lukt niet.`); wie = m.wie; } } bezig = 0; v.classList.remove('laadt'); zet(); kijk(); };
    for (const k in WIE) r.append(kn[k] = knop(WIE[k], 'klein', () => pak(k))); zet(); v.append(kop, r, i); await new Promise(f => v.append(knop('Dit ben ik', 'hoofd vol', async () => { while (bezig) await new Promise(g => setTimeout(g, 40)); f(); })));
    S.wie = m.wie; S.naam = schoon(i.value) || WIE[S.wie]; this.app.save(); ui.close(); m.marco.want.smile = .15; m.marco.pose = titel ? POSES.zakken : null; if (titel) { m.P.yaw = yaw; m.orbit(was); } else { m.follow(); if (vrij) { m.busy = false; this.app.input.on = true; } m.hud.classList.remove('weg'); } this.ik();
  }
  get gast() { return !/^(localhost|127\.0\.0\.1)$/.test(location.hostname) && this.net.kan; }
  // ------------------------------------------------ uitleg en QR-code
  async lobby(titel) {
    const { ui } = this.app, v = ui.sheet('samen'); let klaar, tik; const stop = new Promise(f => klaar = f), vak = el('div'), lijst = el('div', 'spelers'); v.append(el('button', 'sluit klik', ico('dicht'), () => klaar(0)), el('h2', '', 'Samen spelen'), vak, lijst);
    if (!this.net.kan) vak.innerHTML = '<p>Samen spelen werkt zonder internet, via een hotspot. Eén telefoon is de gastheer en heeft daarvoor de Android-app <b>medina.apk</b> nodig. De rest hoeft niets te installeren.</p><p class="uitleg">Je speelt nu het losse bestand. Dat kan alleen in je eentje.</p>';
    else if (this.gast) vak.innerHTML = '<p>Je bent verbonden met de telefoon van de gastheer.</p>';
    else { const app = window.MedinaApp; let oud, stem = false; const st = async () => { let a = []; try { const j = await (await fetch('/info')).json(); a = stem && j.veilig?.length ? j.veilig : j.adres; } catch { } if (oud === a.join()) return; oud = a.join(); if (!a.length) { vak.innerHTML = '<p><b>Zet eerst je hotspot aan</b>, of ga op dezelfde wifi als je vrienden. Mobiel internet is niet nodig.</p>'; if (app) vak.append(knop('Hotspot-instellingen', 'hoofd vol', () => app.hotspot())); return; } const q = qrcode(0, 'M'); q.addData(a[0]); q.make(); vak.innerHTML = `<div class="qr">${q.createSvgTag({ cellSize: 4, margin: 8, scalable: true })}</div><ol><li>Vrienden verbinden met jouw hotspot of wifi.</li><li>Ze scannen deze code met hun camera.</li></ol><div class="adres">${a[0].replace('http://', '')}</div>${stem ? '<div class="uitleg">Deze code is voor vrienden die zelf ook willen praten. Hun telefoon waarschuwt dat de verbinding niet privé is, omdat het spel van jouw telefoon komt. Laat ze op een iPhone kiezen voor <b>Toon details</b> en <b>bezoek deze website</b>, op Android voor <b>Geavanceerd</b> en <b>Doorgaan</b>.</div>' : ''}${a.length > 1 ? `<div class="uitleg">Lukt het niet? Probeer ${a.slice(1).map(x => x.replace('http://', '')).join(' of ')}</div>` : ''}<div class="uitleg">Vraagt een telefoon of je verbonden wilt blijven zonder internet? Kies ja.</div>`; const r = el('div', 'rij'); for (const [t, w] of [['Alleen spelen', false], ['Met voicechat', true]]) r.append(knop(t, 'klein' + (stem === w ? ' goud' : ''), () => { stem = w; oud = null; st(); }, w ? 'mic' : undefined)); vak.prepend(r); if (app) vak.append(knop('Hotspot-instellingen', 'klein', () => app.hotspot())); }; await st(); tik = setInterval(st, 2500); }
    if (this.net.kan) { const t = () => { const l = [`${this.app.S.naam || WIE[this.app.S.wie || 'marco']} (jij)`, ...[...this.sp.values()].map(s => s.naam)]; const h = l.map(n => `<span>${n}</span>`).join(''); if (lijst.innerHTML !== h) lijst.innerHTML = h; }; t(); const id = setInterval(t, 600); stop.then(() => clearInterval(id)); v.append(knop('Naam en figuur kiezen', 'vol', () => klaar(1))); }
    const r = await stop; clearInterval(tik); ui.close(); if (r) await this.kies(titel);
  }

  // ------------------------------------------------ uitnodiging voor de riad
  riad(i, s, m) {
    const { app } = this, N = app.nights; if (m.s === 'vraag' && app.mode === app.medina) { if (!app.medina.ttl) this.vraag(i, s); return; } N?.netRiad?.(i, s, m);
  }
  vraag(i, s) {
    this.uitn?.remove(); const e = this.uitn = this.app.ui.add(el('div', 'uitnodiging', `<b>${s.naam}</b> ligt in bed in de riad. Maak jij Hendrik Jan wakker?`)); const r = el('div', 'rij'), weg = () => { e.remove(); if (this.uitn === e) this.uitn = null; }; r.append(knop('Ja, sluipen!', 'hoofd klein', async () => { weg(); if (this.app.medina.busy) { this.app.ui.toast('Rond eerst je gesprek af.'); this.vraag(i, s); return; } await this.app.riad(i); }), knop('Nee', 'klein', weg)); e.append(r); this.app.audio.bell(); setTimeout(weg, 30000);
  }
}
