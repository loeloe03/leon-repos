// node tools/test_haggle.mjs : speelt duizenden onderhandelingen en controleert de regels
import { Haggle } from '../src/haggle.js';
const rng = s => () => (s = (s * 1664525 + 1013904223) >>> 0) / 4294967296; let bad = 0; const ok = (c, m) => { if (!c) { bad++; if (bad < 9) console.log('FOUT', m); } };
const S = {
  toerist: h => h.offer(h.ask), meteen: h => { let r = h.offer(h.ask * .5); for (let i = 0; i < 12 && h.state === 'bezig'; i++) r = h.offer(Math.max(h.offers.at(-1), h.offers.at(-1) + (h.ask - h.offers.at(-1)) * .35)); return r; },
  slim: h => { h.tactic('duur'); h.tactic('compliment'); h.tactic('thee'); h.offer(h.w * .55); h.offer(h.w * .68); h.offer(h.w * .78); if (h.state === 'bezig') h.tactic('weg'); for (let i = 0; i < 9 && h.state === 'bezig'; i++) h.offer(h.offers.at(-1) + (h.ask - h.offers.at(-1)) * .3); },
  beledig: h => { for (let i = 0; i < 9 && h.state === 'bezig'; i++) h.offer(h.w * .1); }, zeur: h => { for (let i = 0; i < 20 && h.state === 'bezig'; i++) h.tactic('duur'); }, loop: h => { h.tactic('weg'); },
};
for (const [n, f] of Object.entries(S)) {
  let sold = 0, st = 0, paid = 0, end = 0; const N = 3000;
  for (let i = 0; i < N; i++) { const h = new Haggle({ naam: 'fez', w: [40, 110, 350, 900][i % 4] }, { rnd: rng(i * 7919 + 13), fame: (i % 5) / 5 }); const a0 = h.start(); ok(!/[{}]/.test(a0.say), 'open haken ' + a0.say); let last = h.ask; const o = h.offer.bind(h); h.offer = v => { const r = o(v); ok(h.ask <= last, 'prijs steeg'); ok(h.ask >= h.floor, 'onder de bodem'); ok(!/[{}]|undefined|NaN/.test(r.say), r.say); last = h.ask; return r; }; f(h); ok(h.state !== 'verkocht' || (h.price >= h.floor * .999 && h.price <= h.open), `prijs ${h.price} ${h.floor} ${h.open}`); if (h.state === 'verkocht') { sold++; st += h.stars(h.price); paid += h.price / h.w; } else end++; ok(h.offer(1).type === 'niets' || h.state === 'bezig', 'na afloop'); }
  console.log(n.padEnd(9), 'verkocht', (sold / N * 100).toFixed(0) + '%', 'sterren', sold ? (st / sold).toFixed(2) : '-', 'betaald x waarde', sold ? (paid / sold).toFixed(2) : '-');
}
console.log(bad ? bad + ' fouten' : 'alles goed'); process.exit(bad ? 1 : 0);
