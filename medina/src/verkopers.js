// Verkopers die achter je aan lopen en een agent die op rennen let
import { G, dress } from './goods.js';
const wrap = a => Math.atan2(Math.sin(a), Math.cos(a)), damp = (k, dt) => 1 - Math.exp(-k * dt), kies = l => l[Math.random() * l.length | 0];
export const ROEP = ['My friend! You look like Harry Kane!', 'You look like a Berber!', 'Harry Kane! Come, come, special price!', 'Berber man! Very strong, very handsome!', 'Hollander? Kijken, kijken, niet kopen!', 'Only looking, looking is free!', 'I know your cousin in Amsterdam!', 'Goedkoper dan de Lidl, my friend!', 'Good price, democratic price!', 'Why you walk so fast, my friend?', 'Yallah, for you today: half price!'];

// loopt naar (x, z); geeft de afstand
function loop(m, p, x, z, sp, dt, stop) {
  const dx = x - p.x, dz = z - p.z, d = Math.hypot(dx, dz), v = d > stop ? Math.min(sp, .4 + (d - stop) * 2.2) : 0; p.root.rotation.y += Math.max(-6 * dt, Math.min(6 * dt, wrap(Math.atan2(dx, dz) - p.root.rotation.y))); p.v += (v - p.v) * damp(6, dt);
  if (p.v > .03) { const e = { x: p.x, z: p.z }, k = Math.min(p.v * dt, d) / (d || 1); m.nav.move(e, dx * k, dz * k, .26, p); p.x = e.x; p.z = e.z; } p.root.position.set(p.x, m.nav.gys(p.x, p.z), p.z); p.lookW[0] = p.lookW[1] = 0; return d;
}
async function gesprek(m, fn) { if (m.busy) return; m.busy = true; m.P.v = 0; m.app.input.reset(); m.app.input.on = false; m.hud.classList.add('weg'); try { await fn(); } finally { if (m.app.mode === m) m.free(); } }

export function verkoper(m, p, waar) {
  const ui = m.app.ui, spot = { id: 'volger', x: 99, z: 99, r: 0, label: 'Praat met verkoper', ic: 'praat' }; m.spots.push(spot); p.rust = 4; p.volgt = 0;
  const roep = t => { ui.bubble(p, m.noem(t), 3.4); m.app.audio.tone(200, { f2: 165, d: .14, a: .05 }); };
  const klaar = (n, t) => { p.volgt = 0; p.rust = n; spot.r = 0; if (t) roep(t); };
  spot.run = async () => {
    const S = m.app.S, g = waar.map(i => G[i]).find(g => !S.own.includes(g.id)), naam = g ? g.naam : 'armbandje', prijs = g ? Math.max(Math.round(g.w * .6), Math.round(g.w * (1.7 - .05 * p.volgt))) : 15; m.face(p);
    const n = await m.talk(p, 'Verkoper', `You look like ${Math.random() < .5 ? 'Harry Kane' : 'a Berber'}, my friend! Voor jou: een ${naam}, ${prijs} dirham.`, [`Kopen (${prijs} DH)`, 'La, shukran']);
    if (n === 0 && m.pay(prijs)) { m.app.audio.deal(); if (g) { S.own.push(g.id); S.wear[g.slot] = g.id; if (m.wie === 'marco') dress(m.marco, S.wear); } klaar(60, 'Shukran, Harry Kane!'); } else klaar(35, 'Okay okay, maybe later, my friend!');
  };
  p.tick = dt => {
    const P = m.P, d = Math.hypot(P.x - p.x, P.z - p.z), mag = !m.busy && ['soek', 'plein', 'terras'].includes(m.zn);
    if (p.volgt) {
      loop(m, p, P.x, P.z, 1.9, dt, 1.35); if (m.busy) return; p.volgt += dt; spot.x = p.x; spot.z = p.z; spot.r = 2; p.zeg -= dt; if (p.zeg < 0) { p.zeg = 5; roep(p.volgt < 3 ? ROEP[p.eerst++ % 2] : kies(ROEP)); }
      if (p.volgt > 32 || d > 8 || !mag) klaar(25, d > 8 ? 'Come back, my friend!' : '');
    } else { p.rust -= dt; m.walk(p, dt); if (p.rust < 0 && d < 4.5 && mag) { p.volgt = .01; p.zeg = 0; p.eerst ??= 0; } }
  };
}

export function agent(m, p) {
  const ui = m.app.ui, S = m.app.S; p.kalm = 5; p.jaag = 0;
  const betaal = n => { const k = Math.min(n, S.dh); if (k) m.pay(k); return k; };
  const praat = (t, o, x) => m.talk(p, 'Agent', t, o, x);
  const pak = () => gesprek(m, async () => {
    p.jaag = 0; p.kalm = 40; m.face(p); const k = betaal(250); await praat(k ? `Hebbes! Weglopen voor de politie kost je ${k} dirham.` : 'Hebbes! Geen dirham op zak? Dan veeg jij morgen het plein.', ['Sorry, agent']);
  });
  const houd = () => gesprek(m, async () => {
    p.kalm = 40; m.app.audio.tone(2300, { f2: 2500, d: .5, a: .12, type: 'square' }); m.face(p);
    const n = await praat('Halt! Rennen in de medina is verboden. Dat is 200 dirham boete. Of… heb je misschien iets voor de koffie?', ['Betaal de boete (200 DH)', 'Koffiegeld geven (50 DH)', 'Wegrennen!']);
    if (n === 0) { const k = betaal(200); await praat(k < 200 ? `Meer heb je niet? Vooruit, ${k} dirham dan. Rustig lopen, hè.` : 'Dank u. Uw bonnetje komt over zes tot acht weken.', ['Tot ziens']); }
    else if (n === 1) { if (!m.pay(50)) return; if (Math.random() < .7) { p.want.smile = .8; await praat('Welke overtreding? Ik heb niets gezien. Lekkere koffie hier!', ['Shukran']); p.kalm = 90; } else { const k = betaal(150); await praat(k ? `Omkoping?! Mijn chef kijkt mee. Nog ${k} dirham erbij.` : 'Omkoping?! Je hebt geluk dat je blut bent.', ['Oei']); } }
    else { p.jaag = .01; }
  });
  p.tick = dt => {
    const P = m.P, d = Math.hypot(P.x - p.x, P.z - p.z); p.kalm -= dt;
    if (p.jaag) { if (m.busy) return; p.jaag += dt; loop(m, p, P.x, P.z, 3.3, dt, .5); if (p.jaag > 1.2 && d < .95) pak(); else if (d > 8 || p.jaag > 16) { p.jaag = 0; p.kalm = 30; ui.toast('Je bent de agent kwijt!'); m.app.audio.yes(); } else if (!((p.jaag * 10 | 0) % 35)) ui.bubble(p, 'Halt! Politie!', 1.6); return; }
    m.walk(p, dt); if (p.kalm < 0 && d < 5 && P.v > 2.5 && !m.busy) houd();
  };
}
