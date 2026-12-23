// Voicechat: het geluid gaat rechtstreeks van telefoon naar telefoon (WebRTC, zonder internet). Alleen het afspreken loopt via het servertje.
import * as THREE from 'three';
import { el, knop, ico } from './ui.js';

const niveau = (an, b) => { an.getFloatTimeDomainData(b); let s = 0; for (const x of b) s += x * x; return Math.min(1, Math.sqrt(s / b.length) * 7); };

export class Praat {
  constructor(app, samen) {
    this.app = app; this.samen = samen; this.net = samen.net; this.aan = false; this.v = new Map(); this.buf = new Float32Array(512); this.r = new THREE.Vector3(); this.mijn = 0; const h = this.net.h;
    h.v = (i, m) => { this.van(i).aan = !!m.aan; this.zorg(i); this.toon(); }; h.s = (i, m) => this.sein(i, m).catch(e => console.warn('voice', e));
    this.knop = app.ui.root.appendChild(el('button', 'pil micknop weg', '', () => this.tik())); this.knop.setAttribute('aria-label', 'Microfoon'); document.addEventListener('visibilitychange', () => this.stil()); addEventListener('pagehide', () => this.stop(true));
  }
  static get kan() { return !!(window.RTCPeerConnection && navigator.mediaDevices?.getUserMedia); }
  van(i) { let o = this.v.get(i); if (!o) this.v.set(i, o = { i, aan: false, niv: 0, wacht: [] }); return o; }
  // iemand is er net bij of vraagt wie er is
  meld(i = 0) { if (this.aan) this.net.stuur({ k: 'v', aan: 1 }, i); }
  weg(i) { const o = this.v.get(i); if (o) { this.sluit(o); this.v.delete(i); } this.toon(); }
  uit() { for (const i of [...this.v.keys()]) this.weg(i); }
  stil() { for (const t of this.mic?.getTracks() || []) t.enabled = this.aan && !document.hidden; }

  // ------------------------------------------------ microfoon aan en uit
  async tik() {
    if (this.bezig) return; if (this.aan) { this.stop(); this.app.ui.toast('Je microfoon staat uit.'); return; } if (!Praat.kan) return this.veilig(); this.bezig = 1;
    try { this.sessie(true); this.mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } }); this.app.audio.start(); this.aan = true; const c = this.app.audio.c, t = this.mic.getAudioTracks()[0]; t.onended = () => this.stop(); if (c) { this.bron = c.createMediaStreamSource(this.mic); this.an = c.createAnalyser(); this.an.fftSize = 512; this.bron.connect(this.an); } this.stil(); for (const o of this.v.values()) o.zend?.replaceTrack(t).catch(() => { }); this.net.stuur({ k: 'v', aan: 1 }); for (const i of this.net.others) this.zorg(i); this.app.ui.toast('Je microfoon staat aan. Tik nog eens om hem uit te zetten.', 3200); }
    catch (e) { this.sessie(false); this.app.ui.toast(e.name === 'NotAllowedError' ? 'Geef het spel eerst toestemming voor de microfoon.' : 'Ik kan geen microfoon vinden.', 3600); } this.bezig = 0; this.toon();
  }
  stop(stil) { if (!this.aan) return; this.aan = false; for (const t of this.mic.getTracks()) { t.onended = null; t.stop(); } this.bron?.disconnect(); this.mic = this.an = this.bron = null; this.mijn = 0; const m = this.app.medina?.marco; if (m) m.mouth = 0; for (const o of this.v.values()) o.zend?.replaceTrack(null).catch(() => { }); this.sessie(false); if (!stil) this.net.stuur({ k: 'v', aan: 0 }); this.toon(); }
  sessie(praat) { try { if (navigator.audioSession) navigator.audioSession.type = praat ? 'play-and-record' : 'playback'; } catch { } }

  // ------------------------------------------------ verbinding per vriend; altijd belt de speler met het laagste nummer
  zorg(i) { const o = this.van(i); if ((this.aan || o.aan) && !o.pc && window.RTCPeerConnection && this.net.id < i) this.bel(o).catch(e => console.warn('voice', e)); }
  maak(o) {
    this.sluit(o); const pc = o.pc = new RTCPeerConnection({ iceServers: [] }); o.wacht = []; pc.onicecandidate = e => { if (e.candidate && o.pc === pc) this.net.stuur({ k: 's', ic: e.candidate.toJSON() }, o.i); };
    pc.ontrack = e => { o.st = e.streams[0] || new MediaStream([e.track]); o.el = new Audio(); o.el.muted = true; o.el.srcObject = o.st; o.el.play?.().catch(() => { }); };      // het stille element houdt de stroom in Chrome op gang; horen doe je via de geluidsmenger
    pc.onconnectionstatechange = () => { if (o.pc !== pc) return; if (pc.connectionState === 'failed') { this.sluit(o); clearTimeout(o.t); o.t = setTimeout(() => this.v.get(o.i) === o && this.zorg(o.i), 1500); } this.toon(); }; return pc;
  }
  async bel(o) { const pc = this.maak(o), t = pc.addTransceiver('audio', { direction: 'sendrecv', streams: [new MediaStream()] }); o.zend = t.sender; if (this.aan) await o.zend.replaceTrack(this.mic.getAudioTracks()[0]); await pc.setLocalDescription(await pc.createOffer()); this.net.stuur({ k: 's', sd: { type: 'offer', sdp: pc.localDescription.sdp } }, o.i); }
  async sein(i, m) {
    if (!window.RTCPeerConnection) return; const o = this.van(i);
    if (m.sd?.type === 'offer') { if (this.net.id < i) return; const pc = this.maak(o); await pc.setRemoteDescription({ type: 'offer', sdp: String(m.sd.sdp) }); const t = pc.getTransceivers()[0]; if (!t || o.pc !== pc) return; t.direction = 'sendrecv'; o.zend = t.sender; if (this.aan) await o.zend.replaceTrack(this.mic.getAudioTracks()[0]); await pc.setLocalDescription(await pc.createAnswer()); this.net.stuur({ k: 's', sd: { type: 'answer', sdp: pc.localDescription.sdp } }, i); await this.haal(o); }
    else if (m.sd?.type === 'answer') { if (o.pc?.signalingState !== 'have-local-offer') return; await o.pc.setRemoteDescription({ type: 'answer', sdp: String(m.sd.sdp) }); await this.haal(o); }
    else if (m.ic) { if (o.pc?.remoteDescription) await o.pc.addIceCandidate(m.ic).catch(() => { }); else if (o.wacht.length < 40) o.wacht.push(m.ic); }
  }
  async haal(o) { for (const c of o.wacht.splice(0)) await o.pc.addIceCandidate(c).catch(() => { }); }
  sluit(o) { if (o.pc) { o.pc.onconnectionstatechange = null; o.pc.close(); } o.src?.disconnect(); o.pan?.disconnect(); o.gain?.disconnect(); if (o.el) o.el.srcObject = null; o.pc = o.zend = o.st = o.el = o.src = o.an = o.gain = o.pan = null; o.niv = 0; }

  // ------------------------------------------------ per beeld: hoe hard hoor je wie, en monden die meebewegen
  update(dt) {
    const c = this.app.audio.c, md = this.app.woestijn && this.app.mode === this.app.woestijn ? this.app.woestijn : this.app.medina; if (!this.v.size && !this.aan) return;
    if (this.an) { this.mijn += (niveau(this.an, this.buf) - this.mijn) * .4; if (md.marco) md.marco.mouth = Math.min(.5, this.mijn * .8); this.knop.style.setProperty('--v', this.mijn.toFixed(2)); }
    for (const o of this.v.values()) {
      if (!o.st) continue; if (!o.src) { if (!c) continue; o.src = c.createMediaStreamSource(o.st); o.an = c.createAnalyser(); o.an.fftSize = 512; o.gain = c.createGain(); o.gain.gain.value = 0; o.src.connect(o.an); o.src.connect(o.gain); if (c.createStereoPanner) { o.pan = c.createStereoPanner(); o.gain.connect(o.pan).connect(c.destination); } else o.gain.connect(c.destination); }
      const s = this.samen.sp.get(o.i), ver = this.sterkte(s); o.gain.gain.setTargetAtTime(o.aan ? ver[0] : 0, c.currentTime, .12); o.pan?.pan.setTargetAtTime(ver[1], c.currentTime, .12); o.niv += ((o.aan ? niveau(o.an, this.buf) : 0) - o.niv) * .4; if (s?.p) s.p.mouth = Math.min(.5, o.niv * .8); s?.lab?.classList.toggle('praat', o.niv > .06);
    }
  }
  sterkte(s) {
    const S = this.app.S; if (!s) return [1, 0]; const wo = this.app.woestijn && this.app.mode === this.app.woestijn, md = wo ? this.app.woestijn : this.app.medina, mij = md.ttl ? 2 : this.app.mode === this.app.nights ? 1 : wo ? 3 : 0; if (mij === 2 || s.m === 2 || mij === 1 && s.m === 1) return [1, 0]; if (S.praat === 'overal') return [1, 0]; if (mij !== s.m) return [.3, 0];
    const dx = s.x - md.P.x, dz = s.z - md.P.z, d = Math.hypot(dx, dz), k = Math.min(1, Math.max(0, 1 - (d - 3) / 21)); if (d < .5) return [1, 0]; const r = this.r.setFromMatrixColumn(md.cam.matrixWorld, 0); return [k * k * (3 - 2 * k), Math.max(-.7, Math.min(.7, (dx * r.x + dz * r.z) / d * .7))];
  }
  toon() { const n = this.samen.sp.size; this.knop.classList.toggle('weg', !this.net.on || !n && !this.aan); this.knop.classList.toggle('aan', this.aan); const p = [...this.v.values()].filter(o => o.aan).length; this.knop.innerHTML = ico(this.aan ? 'mic' : 'micuit') + (p ? `<span>${p}</span>` : ''); }

  // ------------------------------------------------ gewone http-pagina's krijgen van de telefoon geen microfoon
  async veilig() {
    const { ui } = this.app, v = ui.sheet(); let url = ''; try { const l = (await (await fetch('/info')).json()).veilig || []; const u = l[0] && new URL(l[0]); if (u) url = `https://${location.hostname}:${u.port}/`; } catch { }
    v.append(el('h2', '', 'Praten met je vrienden')); const ios = /iPhone|iPad|Mac OS/i.test(navigator.userAgent);
    if (!url) v.append(el('p', '', 'De microfoon werkt hier niet. Je kunt je vrienden wel horen.')); else v.append(el('p', '', 'Je hoort je vrienden al. Om zelf te praten moet je telefoon het spel via een beveiligde pagina openen.'), el('ol', '', ios ? '<li>Je krijgt de melding dat de verbinding niet privé is. Dat klopt: het spel komt van de telefoon van je vriend, niet van internet.</li><li>Tik op <b>Toon details</b> en dan op <b>bezoek deze website</b>.</li><li>Tik in het spel weer op de microfoon.</li>' : '<li>Je krijgt een waarschuwing over de verbinding. Dat klopt: het spel komt van de telefoon van je vriend, niet van internet.</li><li>Tik op <b>Geavanceerd</b> en dan op <b>Doorgaan</b>.</li><li>Tik in het spel weer op de microfoon.</li>'), el('div', 'uitleg', 'Het spel laadt één keer opnieuw. Je geld en kleren gaan mee.'));
    const r = await new Promise(f => { if (url) v.append(knop('Openen', 'hoofd vol', () => f(1), 'mic')); v.append(knop('Niet nu', 'vol', () => f(0))); }); ui.close(); if (r) location.href = url + '#over=' + encodeURIComponent(btoa(unescape(encodeURIComponent(JSON.stringify(this.app.S)))));
  }
}
