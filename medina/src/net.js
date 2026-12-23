// Verbinding met het servertje op de telefoon van de gastheer. Berichten zijn JSON; de server zet er het nummer van de afzender voor.
export class Net {
  constructor() { this.on = false; this.id = 0; this.others = new Set(); this.h = {}; this.poging = 0; this.kan = /^https?:$/.test(location.protocol); this.veilig = location.protocol === 'https:'; this.mis = 0; }
  start() { if (this.kan && !this.ws) this.verbind(); }
  verbind() {
    let w; if (this.veilig && this.mis >= 2) w = this.ws = new Stroom(); else try { w = this.ws = new WebSocket((this.veilig ? 'wss://' : 'ws://') + location.host + '/ws'); } catch { this.kan = false; return; }
    w.onmessage = e => { const s = String(e.data), i = s.indexOf('|'); let m; try { m = JSON.parse(s.slice(i + 1)); } catch { return; } const van = +s.slice(0, i); if (!m || typeof m !== 'object') return; if (van === 0) this.server(m); else if (this.others.has(van)) this.h[m.k]?.(van, m); };
    w.onclose = () => { const was = this.on; this.on = false; this.ws = null; for (const i of [...this.others]) this.weg(i); if (was) this.h.uit?.(); if (this.vol) return; if (!was) this.mis++; if (!was && ++this.poging > 5 && !this.ooit) { this.kan = false; return; } setTimeout(() => this.verbind(), was || this.ooit ? 1800 : 500); };
  }
  server(m) {
    if (m.k === 'welkom') { this.id = m.id; this.on = this.ooit = true; this.poging = 0; if (this.ws.sleutel !== undefined) this.ws.sleutel = m.s; for (const i of m.nu) { this.others.add(i); } this.h.aan?.(); }
    if (m.k === 'nieuw') { this.others.add(m.id); this.h.nieuw?.(m.id); } if (m.k === 'weg') this.weg(m.id); if (m.k === 'vol') { this.vol = true; this.h.vol?.(); }
  }
  weg(i) { if (this.others.delete(i)) this.h.weg?.(i); }
  stuur(o, aan = 0) { if (this.on && this.ws?.readyState === 1 && this.ws.bufferedAmount < 60000) this.ws.send((aan ? '@' + aan + '|' : '') + JSON.stringify(o)); }
}

// Reserveroute als Safari een wss-verbinding met het eigen certificaat weigert: ontvangen via een open stroom, versturen in kleine bundels
class Stroom {
  constructor() { this.readyState = 0; this.bufferedAmount = 0; this.rij = []; this.sleutel = ''; const e = this.e = new EventSource('/stroom'); e.onmessage = m => { this.readyState = 1; this.onmessage?.(m); }; e.onerror = () => this.dicht(); this.hart = setInterval(() => { if (!this.rij.length) this.rij.push(''); this.weg(); }, 4000); }
  dicht() { if (this.readyState === 3) return; this.readyState = 3; clearInterval(this.hart); this.e.close(); this.onclose?.(); }
  send(t) { if (t.includes('"k":"p"')) { const i = this.rij.findIndex(x => x.includes('"k":"p"')); if (i >= 0) this.rij.splice(i, 1); } this.rij.push(t); this.bufferedAmount += t.length; this.weg(); }
  async weg() { if (this.bezig || !this.sleutel || this.readyState !== 1 || !this.rij.length) return; this.bezig = 1; const b = this.rij.join('\n'); this.rij = []; this.bufferedAmount = 0; try { const r = await fetch('/zend?' + this.sleutel, { method: 'POST', body: b }); if (!r.ok) throw 0; this.fout = 0; } catch { this.fout = (this.fout || 0) + 1; if (this.fout > 3) this.dicht(); } this.bezig = 0; if (this.rij.length) this.weg(); }
}
