// Marco in de Medina: opstarten, renderer, hoofdlus
import * as THREE from 'three';
import { dress, G } from './goods.js';
import { Assets } from './assets.js';
import { UI, Input, Kantel, stand, el, knop, ico } from './ui.js';
import { Sound } from './audio.js';
import { Medina } from './medina.js';
import { Nights } from './nights.js';
import { Woestijn } from './woestijn.js';
import { Samen, WIE, netjes, schoon } from './samen.js';

const q = new URLSearchParams(location.search.slice(1) || location.hash.slice(1)), store = { get() { try { return JSON.parse(localStorage.getItem('marco-medina') || '{}'); } catch { return {}; } }, set(v) { try { localStorage.setItem('marco-medina', JSON.stringify(v)); } catch {} } };

// spelstand die meekomt bij het overstappen naar de beveiligde pagina (voicechat); alleen bekende velden
const over = () => { const t = new URLSearchParams(location.hash.slice(1)).get('over'); if (!t) return {}; history.replaceState(null, '', location.pathname + location.search); try { const s = JSON.parse(decodeURIComponent(escape(atob(t)))), o = {}, n = (k, m) => { if (Number.isFinite(s[k])) o[k] = Math.max(0, Math.min(m, s[k])); }; n('dh', 1e6); n('bank', 1e6); n('fame', 1e6); n('night', 99); n('best', 1e6); o.naam = schoon(s.naam); if (Object.hasOwn(WIE, s.wie)) o.wie = s.wie; o.wear = netjes(s.wear); if (Array.isArray(s.own)) o.own = [...new Set(['jas', 'sneakers', ...s.own.filter(k => Object.hasOwn(G, k))])]; o.done = {}; for (const k in s.done || {}) if (/^[a-z0-9]{1,16}$/i.test(k)) o.done[k] = 1; return o; } catch { return {}; } };

class App {
  constructor() {
    const cv = this.cv = document.getElementById('c'); this.q = q; this.audio = new Sound(); this.ui = new UI(this.audio); this.input = new Input(cv, this.ui); this.kantel = new Kantel(this.input); this.input.kijkt = () => this.mode && (this.mode === this.nights ? (this.nights.mode === 'spel' && !this.nights.g?.tab ? 1 : 0) : this.input.on ? -1 : 0);      // buiten draait de camera om Marco heen, in bed kijk je zelf
    this.S = Object.assign({ dh: 850, bank: 2500, own: ['jas', 'sneakers'], wear: { top: 'jas', voet: 'sneakers', hoofd: null, bril: null, nek: null }, done: {}, last: {}, fame: 0, night: 1, best: 0, snd: 1, stem: 1, kw: 'auto', stand: 'auto', kantel: 0, praat: 'dichtbij' }, store.get(), over()); this.S.wear.top = 'jas';      // Marco begint altijd in zijn eigen beige jas
    const r = this.r = new THREE.WebGLRenderer({ canvas: cv, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: q.has('test') }); r.toneMapping = THREE.AgXToneMapping; r.toneMappingExposure = 1.12; r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; r.info.autoReset = false;
    this.A = new Assets(); this.A.aniso = Math.min(8, r.capabilities.getMaxAnisotropy()); this.mobile = /Android|iPhone|iPad|Mobile/i.test(navigator.userAgent) || matchMedia('(pointer:coarse)').matches;
    const mem = navigator.deviceMemory || 8; if (window.MedinaApp?.stand && this.S.stand !== 'auto') stand(this.S.stand); if (this.S.kantel && Kantel.kan) { if (window.DeviceOrientationEvent.requestPermission) addEventListener('click', () => this.kantel.zet(1), { once: true }); else this.kantel.zet(1); } this.level = this.S.kw === 'laag' ? 0 : this.S.kw === 'hoog' ? 2 : mem <= 3 ? 0 : 1; this.pr = 1; this.maxPR = Math.min(devicePixelRatio || 1, [1.25, 1.75, 2.5][this.level]); this.scale = 1; this.ft = 16; addEventListener('resize', () => this.size()); this.size();
    cv.addEventListener('webglcontextlost', e => { e.preventDefault(); this.ui.toast('De telefoon had even geen geheugen. Ik begin opnieuw…'); setTimeout(() => location.reload(), 1200); }); document.addEventListener('visibilitychange', () => { this.audio.pause(document.hidden); this.last = 0; });
  }
  save() { store.set(this.S); const w = JSON.stringify(this.S.wear); if (w !== this.w_) { this.w_ = w; this.samen?.ik(); } }
  size() { const w = innerWidth, h = innerHeight; this.pr = this.maxPR * this.scale; this.r.setPixelRatio(this.pr); this.r.setSize(w, h, false); this.mode?.resize?.(w, h); }
  // beeldscherpte past zich aan de telefoon aan
  adapt(ms) { if (q.has('test') || ms > 400) return; this.ft += (ms - this.ft) * .06; this.n = (this.n || 0) + 1; if (this.n < 70) return; const s = this.scale; if (this.ft > 24 && s > .55) this.scale = Math.max(.55, s * .86); else if (this.ft < 17.4 && s < 1 && this.n > 400) this.scale = Math.min(1, s * 1.08); if (s !== this.scale) { this.size(); this.n = 0; } }
  prog(k, t) { const b = document.querySelector('#laad .balk b'); if (b) b.style.width = (k * 100).toFixed(1) + '%'; if (t) { const p = document.querySelector('#laad p'); if (p) p.textContent = t; } }
  async start() {
    this.prog(.02); await this.A.bundle('wereld', k => this.prog(.02 + k * .38)); this.prog(.4, 'Marco trekt zijn jas aan…'); await this.A.bundle('marco', k => this.prog(.4 + k * .2)); this.prog(.6, 'Hassan zet de thee klaar…'); await this.A.bundle('volk', k => this.prog(.6 + k * .2));
    await new Promise(f => setTimeout(f, 20)); this.medina = new Medina(this); await this.medina.build(k => this.prog(.8 + k * .18)); this.enter(this.medina); this.prog(1, 'Salam aleikoum!'); this.samen = new Samen(this); if (this.S.wie && this.S.wie !== 'marco') await this.medina.wissel(this.S.wie).catch(e => { console.warn(e); this.S.wie = 'marco'; }); this.medina.title(); this.samen.net.start(); this.samen.hud();
    const l = document.getElementById('laad'); l.style.opacity = 0; setTimeout(() => l.remove(), 900); this.last = 0; if (!q.has('test')) this.r.setAnimationLoop(t => this.loop(t)); this.ready = true;
  }
  enter(m) { this.mode?.leave?.(); this.mode = m; m.enter?.(); m.resize?.(innerWidth, innerHeight); }
  async riad(gastheer = 0) {
    await this.ui.fade(async () => { const w = this.ui.add(el('div', 'midden donker', '<div class="ster"></div><p>De deur kraakt open…</p>')); await new Promise(f => setTimeout(f, 60)); if (!this.nights) { await this.A.bundle('riad'); this.nights = new Nights(this); await this.nights.build(); } this.enter(this.nights); gastheer ? this.nights.sluip(gastheer) : this.nights.title(); w.remove(); });
  }
  async naarWoestijn() {
    await this.ui.fade(async () => { const w = this.ui.add(el('div', 'midden donker', '<div class="ster"></div><p>De woestijn in…</p>')); await new Promise(f => setTimeout(f, 60)); try { if (!this.woestijn) { await this.A.bundle('woestijn'); const d = new Woestijn(this); await d.build(); this.woestijn = d; } const P = this.woestijn.P; Object.assign(P, { x: this.samen.net.on ? (this.samen.net.id % 4 - 1.5) * 1.2 : 0, z: 386, yaw: Math.PI, v: 0, gy: undefined }); this.woestijn.rig.yaw = Math.PI; this.woestijn.gy = undefined; this.enter(this.woestijn); this.woestijn.follow(0); this.samen.net.stuur({ k: 'bv' }); } finally { w.remove(); } });
  }
  async uitWoestijn() { await this.ui.fade(() => { this.enter(this.medina); Object.assign(this.medina.P, { x: 2.4, z: -20.2, yaw: 0, v: 0, gy: undefined }); this.medina.rig.yaw = 0; this.medina.follow(0); this.medina.free(); this.medina.money(); }); }
  async back() { await this.ui.fade(() => { this.enter(this.medina); this.medina.fromRiad(); }); }
  loop(t) { const ms = this.last ? t - this.last : 16; this.last = t; this.step(Math.min(ms / 1000, .06)); this.adapt(ms); }
  step(dt) { const m = this.mode; if (!m) return; m.update(dt); this.samen?.update(dt); this.r.info.reset(); m.render(this.r); this.ui.updateBubbles(dt, m.cam, this._v ||= new THREE.Vector3()); }
}

const app = window.app = new App(); if (q.has('test')) Object.assign(window, { THREE, dress });
app.start().catch(e => { console.error(e); const p = document.querySelector('#laad p'); if (p) p.innerHTML = 'Er ging iets mis bij het laden: ' + e.message + '<br>Gebruik een recente Chrome, of op een iPhone minstens iOS 16.4.'; });
