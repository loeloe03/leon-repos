// Verbinding met het servertje op de telefoon van de gastheer. Berichten zijn JSON; de server zet er het nummer van de afzender voor.
export class Net {
  constructor() { this.on = false; this.id = 0; this.others = new Set(); this.h = {}; this.poging = 0; this.kan = location.protocol === 'http:'; this.tijd = {}; }
  start() { if (this.kan && !this.ws) this.verbind(); }
  verbind() {
    let w; try { w = this.ws = new WebSocket('ws://' + location.host + '/ws'); } catch { this.kan = false; return; }
    w.onmessage = e => { const s = String(e.data), i = s.indexOf('|'); let m; try { m = JSON.parse(s.slice(i + 1)); } catch { return; } const van = +s.slice(0, i); if (!m || typeof m !== 'object') return; if (van === 0) this.server(m); else if (this.others.has(van)) this.h[m.k]?.(van, m); };
    w.onclose = () => { const was = this.on; this.on = false; this.ws = null; for (const i of [...this.others]) this.weg(i); if (was) this.h.uit?.(); if (this.vol) return; if (!was && ++this.poging > 4 && !this.ooit) { this.kan = false; return; } setTimeout(() => this.verbind(), 1800); };
  }
  server(m) {
    if (m.k === 'welkom') { this.id = m.id; this.on = this.ooit = true; this.poging = 0; for (const i of m.nu) { this.others.add(i); } this.h.aan?.(); }
    if (m.k === 'nieuw') { this.others.add(m.id); this.h.nieuw?.(m.id); } if (m.k === 'weg') this.weg(m.id); if (m.k === 'vol') { this.vol = true; this.h.vol?.(); }
  }
  weg(i) { if (this.others.delete(i)) this.h.weg?.(i); }
  stuur(o, aan = 0) { if (this.on && this.ws.readyState === 1 && this.ws.bufferedAmount < 60000) this.ws.send((aan ? '@' + aan + '|' : '') + JSON.stringify(o)); }
}
