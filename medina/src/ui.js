// Schermlaag: knoppen, panelen, gesprekken, joystick
const P = {
  munt: '<circle cx="12" cy="12" r="9"/><path d="M12 6.6l1.5 3.3 3.6.4-2.7 2.4.8 3.5L12 14.4l-3.2 1.8.8-3.5-2.7-2.4 3.6-.4z"/>', hanger: '<path d="M12 8.6V7.4a2.2 2.2 0 1 0-2.2-2.2M12 8.6l9 6.6c1 .8.5 2.3-.8 2.3H3.8c-1.300 0-1.800-1.500-.8-2.300z"/>', camera: '<path d="M4 8h3l1.600-2.500h6.800L17 8h3a1.500 1.500 0 0 1 1.500 1.500v8A1.500 1.500 0 0 1 20 19H4a1.500 1.500 0 0 1-1.500-1.500v-8A1.500 1.500 0 0 1 4 8z"/><circle cx="12" cy="13" r="3.600"/>', menu: '<path d="M4 7h16M4 12h16M4 17h16"/>', dicht: '<path d="M6 6l12 12M18 6L6 18"/>', deur: '<path d="M5 21V10a7 7 0 0 1 14 0v11M3 21h18M12 4v17M14.800 13v2"/>', wie: '<circle cx="9" cy="8" r="3.4"/><path d="M2.600 19.500c.6-3.700 3-5.500 6.400-5.500s5.800 1.800 6.400 5.500M16 5a3.200 3.200 0 0 1 0 6.200M18 14.500c1.900.7 3 2.400 3.400 5"/>', mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.500 11.500a6.500 6.500 0 0 0 13 0M12 18v3"/>', micuit: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.500 11.500a6.500 6.500 0 0 0 13 0M12 18v3M4 4l16 16"/>', praat: '<path d="M4 5h16v11H11l-4.500 4v-4H4z"/>', thee: '<path d="M7 8h9l-1 12H8zM6 8h11M9.500 3.500c1 1-.6 1.700.3 2.800M13 3.500c1 1-.6 1.700.3 2.800"/>', weg: '<path d="M14 4h5v16h-5M4 12h10M10 8l4 4-4 4"/>', duur: '<path d="M3 12l9-9h8v8l-9 9z"/><circle cx="16" cy="8" r="1.400"/>', hart: '<path d="M12 20s-7.500-4.600-7.500-10A4.200 4.200 0 0 1 12 7.500 4.200 4.200 0 0 1 19.500 10c0 5.400-7.500 10-7.500 10z"/>', pin: '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M3 10h18M7 14.500h4"/>', vink: '<path d="M4.500 12.500l5 5 10-11"/>', rondje: '<circle cx="12" cy="12" r="8"/>', ster: '<path d="M12 3l2.600 5.700 6.200.7-4.600 4.200 1.300 6.100L12 16.600 6.500 19.700l1.300-6.100L3.200 9.400l6.200-.7z"/>', draai: '<path d="M4 12a8 8 0 1 0 2.500-5.800M4 4v4.500h4.500"/>', licht: '<path d="M9 18h6M10 21h4M7 10a5 5 0 1 1 8.500 3.600c-.9.900-1.200 1.700-1.200 2.400H9.700c0-.7-.3-1.500-1.200-2.400A5 5 0 0 1 7 10z"/>', raam: '<path d="M5 21V10a7 7 0 0 1 14 0v11zM12 3v18M5 13h14"/>', scherm: '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>', bel: '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.500 2h-15zM10 20.500h4"/>', oog: '<path d="M2.500 12S6 5.500 12 5.500 21.500 12 21.500 12 18 18.500 12 18.500 2.500 12 2.500 12z"/><circle cx="12" cy="12" r="3"/>', opslaan: '<path d="M12 4v11M7.500 11l4.500 4.500L16.500 11M5 20h14"/>', kat: '<path d="M5 20v-9L4 4l4 3h8l4-3-1 7v9zM9.500 12v1M14.500 12v1M11 16h2"/>', wieg: '<path d="M3 18V8M3 14h18v4M21 14a4 4 0 0 0-4-4h-6v4"/><circle cx="7" cy="11" r="1.700"/>',
};
export const ico = n => `<svg class="i" viewBox="0 0 24 24">${P[n] || ''}</svg>`;
export const el = (tag, cls = '', html = '', on) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html) e.innerHTML = html; if (on) e.addEventListener('click', ev => { ev.stopPropagation(); on(ev); }); return e; };
export const knop = (txt, cls, on, ic) => el('button', 'kn ' + cls, (ic ? ico(ic) : '') + `<span>${txt}</span>`, on);

export class UI {
  constructor(audio) {
    this.root = document.getElementById('ui'); this.audio = audio; this.bubbles = []; this.root.addEventListener('pointerdown', e => { if (e.target.closest('button')) audio?.tik(); }, true);
    this.black = el('div', 'zwart'); this.root.append(this.black);
  }
  add(e) { this.root.insertBefore(e, this.black); return e; }
  get portrait() { return innerHeight > innerWidth; }
  toast(t, ms = 2600) { this._t?.remove(); const e = this._t = this.add(el('div', 'toast', t)); setTimeout(() => e.remove(), ms); }
  place(t, s) { if (this._pn === t) return; this._pn = t; const e = this._p ||= this.add(el('div', 'plek')); e.innerHTML = `${t}<small>${s}</small>`; e.style.opacity = 1; clearTimeout(this._pt); this._pt = setTimeout(() => e.style.opacity = 0, 2600); }
  async fade(fn, ms = 450) { this.black.style.transitionDuration = ms + 'ms'; this.black.style.opacity = 1; await new Promise(f => setTimeout(f, ms + 40)); await fn?.(); await new Promise(f => setTimeout(f, 60)); this.black.style.opacity = 0; }
  sheet(cls = '') { this.close(); const e = this.vel = this.add(el('div', 'vel ' + cls)); return e; }
  close() { this.vel?.remove(); this.vel = null; }
  // hoeveel van het beeld is bedekt: [x, y] verschuiving voor de camera (deel van het scherm)
  cover() { if (!this.vel) return [0, 0]; const r = this.vel.getBoundingClientRect(); return this.portrait ? [0, r.height / innerHeight / 2] : [r.width / innerWidth / 2, 0]; }
  // gesprek: geeft het nummer van de gekozen regel
  say(who, text, opts = ['Verder'], extra = '') {
    return new Promise(f => { const v = this.sheet(); v.append(el('div', 'naam', who)); const z = el('div', 'zegt'); v.append(z); if (extra) v.append(el('div', 'uitleg', extra)); let i = 0; const full = text; const id = setInterval(() => { i += 2; z.textContent = full.slice(0, i); if (i >= full.length) clearInterval(id); }, 22); const k = el('div', 'keuzes'); opts.forEach((o, n) => k.append(knop(o.t || o, (o.c || (n ? '' : 'hoofd')), () => { clearInterval(id); this.close(); f(n); }, o.i))); v.append(k); });
  }
  bubble(p, text, secs = 3, dy = .24) { if (p._bub) p._bub.e.remove(), this.bubbles.splice(this.bubbles.indexOf(p._bub), 1); const e = this.root.insertBefore(el('div', 'wolk', text), this.root.firstChild), b = p._bub = { p, e, t: secs, dy }; this.bubbles.push(b); return b; }
  updateBubbles(dt, cam, v) {
    for (const b of [...this.bubbles]) { b.t -= dt; if (b.t < 0 || !b.p.root.visible) { b.e.remove(); this.bubbles.splice(this.bubbles.indexOf(b), 1); b.p._bub = null; continue; } b.p.B.head.getWorldPosition(v); v.y += b.dy; v.project(cam); const on = v.z < 1 && Math.abs(v.x) < 1.1 && Math.abs(v.y) < 1.2; b.e.style.opacity = on ? Math.min(1, b.t * 3) : 0; if (on) { const w = b.w ||= b.e.offsetWidth, x = Math.min(innerWidth - w - 8, Math.max(8, (v.x * .5 + .5) * innerWidth - w / 2)), h = b.h ||= b.e.offsetHeight; b.e.style.transform = `translate(${x | 0}px,${Math.max(8, (.5 - v.y * .5) * innerHeight - h - 8) | 0}px)`; } }
  }
}

// joystick links, rondkijken rechts, knijpen om te zoomen; toetsenbord en muis werken ook
// De stand van de telefoon: dwars, rechtop of vanzelf. De app regelt dat zelf; een browser kan het alleen schermvullend.
export const STAND = { auto: 'vanzelf', dwars: 'dwars', recht: 'rechtop' };
export const kanVol = () => !!window.MedinaApp?.stand || !!document.documentElement.requestFullscreen;
export async function stand(k) {
  if (window.MedinaApp?.stand) { window.MedinaApp.stand(k); return true; } const o = screen.orientation;
  if (k === 'auto') { try { o?.unlock?.(); } catch { } return true; }
  try { if (!document.fullscreenElement) await document.documentElement.requestFullscreen({ navigationUI: 'hide' }); await o.lock(k === 'dwars' ? 'landscape' : 'portrait'); return true; } catch { return false; }
}
// Rondkijken door de telefoon te kantelen of te draaien. Alleen de beweging telt, dus elke houding is goed.
export class Kantel {
  constructor(input) { this.input = input; this.f = e => this.meet(e); this.aan = 0; }
  static get kan() { return isSecureContext && 'DeviceOrientationEvent' in window && matchMedia('(pointer:coarse)').matches; }
  async zet(v) {
    removeEventListener('deviceorientation', this.f); this.oud = null; this.aan = 0; if (!v) return true;
    const D = window.DeviceOrientationEvent; if (D?.requestPermission) { try { if (await D.requestPermission() !== 'granted') return false; } catch { return false; } } addEventListener('deviceorientation', this.f); this.aan = 1; return true;
  }
  // kijkrichting = de achterkant van de telefoon, in de wereld
  meet(e) {
    if (e.alpha === null || e.beta === null) return; const r = Math.PI / 180, a = e.alpha * r, b = e.beta * r, g = e.gamma * r, x = -(Math.cos(a) * Math.sin(g) + Math.sin(a) * Math.sin(b) * Math.cos(g)), y = -(Math.sin(a) * Math.sin(g) - Math.cos(a) * Math.sin(b) * Math.cos(g)), z = -Math.cos(b) * Math.cos(g), o = this.oud, n = this.oud = { y: Math.atan2(y, x), p: Math.asin(Math.max(-1, Math.min(1, z))), v: Math.hypot(x, y) };
    const s = o && this.input.kijkt?.(); if (!s) return; let dy = Math.atan2(Math.sin(n.y - o.y), Math.cos(n.y - o.y)) * Math.min(1, n.v * 1.6), dp = n.p - o.p; if (Math.abs(dy) > .5 || Math.abs(dp) > .5) return; const k = 1.35 * Math.min(innerWidth, innerHeight) / 2.6; this.input.look[0] += dy * k * s; this.input.look[1] += dp * k * 1.2 * s;
  }
}
export class Input {
  constructor(cv, ui) {
    this.move = [0, 0]; this.look = [0, 0]; this.zoom = 0; this.keys = new Set(); this.on = false; this.pt = new Map(); this.dragT = 0; this.stick = ui.add(el('div', 'stok', '<i></i>')); this.nub = this.stick.firstChild; const R = 48;
    cv.addEventListener('pointerdown', e => { cv.setPointerCapture?.(e.pointerId); const left = this.on && e.pointerType !== 'mouse' && e.clientX < innerWidth * .46 && ![...this.pt.values()].some(p => p.st); const p = { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, st: left, t: performance.now() }; this.pt.set(e.pointerId, p); if (left) { this.stick.style.cssText = `left:${p.x0}px;top:${p.y0}px;opacity:1`; this.nub.style.transform = ''; } });
    cv.addEventListener('pointermove', e => { const p = this.pt.get(e.pointerId); if (!p) return; const dx = e.clientX - p.x, dy = e.clientY - p.y; if (p.st) { let x = e.clientX - p.x0, y = e.clientY - p.y0; const l = Math.hypot(x, y); if (l > R * 1.7) { p.x0 += x * (1 - R * 1.7 / l); p.y0 += y * (1 - R * 1.7 / l); this.stick.style.left = p.x0 + 'px'; this.stick.style.top = p.y0 + 'px'; } const k = Math.min(1, l / R); x = x / (l || 1) * k; y = y / (l || 1) * k; this.move = [x, y]; this.ren = l > R * 1.28; this.stick.classList.toggle('ren', this.ren); this.nub.style.transform = `translate(${x * 40}px,${y * 40}px)`; }
      else { const o = [...this.pt.values()].filter(q => !q.st); if (o.length > 1) { const q = o.find(q => q !== p), d0 = Math.hypot(p.x - q.x, p.y - q.y), d1 = Math.hypot(e.clientX - q.x, e.clientY - q.y); this.zoom += (d0 - d1) * .006; } else { this.look[0] += dx; this.look[1] += dy; this.dragT = performance.now(); } } p.x = e.clientX; p.y = e.clientY; });
    const up = e => { const p = this.pt.get(e.pointerId); if (!p) return; this.pt.delete(e.pointerId); if (p.st) { this.move = [0, 0]; this.ren = false; this.stick.style.opacity = 0; } else if (Math.hypot(e.clientX - p.x0, e.clientY - p.y0) < 9 && performance.now() - p.t < 350) this.tap?.(e.clientX, e.clientY); }; cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
    cv.addEventListener('wheel', e => { this.zoom += e.deltaY * .0016; e.preventDefault(); }, { passive: false }); addEventListener('keydown', e => { if (e.repeat) return; this.keys.add(e.code); this.key?.(e.code); }); addEventListener('keyup', e => this.keys.delete(e.code)); addEventListener('blur', () => this.reset());
  }
  reset() { this.keys.clear(); this.pt.clear(); this.move = [0, 0]; this.ren = false; this.stick.style.opacity = 0; }
  // [x, y, rennen]
  vec() { const k = this.keys, h = (...c) => c.some(x => k.has(x)) ? 1 : 0; let x = this.move[0] + h('KeyD', 'ArrowRight') - h('KeyA', 'ArrowLeft'), y = this.move[1] + h('KeyS', 'ArrowDown') - h('KeyW', 'ArrowUp'); const l = Math.hypot(x, y); if (l > 1) { x /= l; y /= l; } return [x, y, this.ren || k.has('ShiftLeft') || k.has('ShiftRight')]; }
  take() { const l = this.look, z = this.zoom; this.look = [0, 0]; this.zoom = 0; return [l[0], l[1], z]; }
}
