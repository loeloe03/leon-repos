// Spelregels van Five Nights with Marco, los van het beeld (zo is het spel ook zonder scherm te testen)
export const KAMERS = {
  patio: { nr: 1, naam: 'Binnenplaats' }, keuken: { nr: 2, naam: 'Keuken' }, salon: { nr: 3, naam: 'Salon' }, trap: { nr: 4, naam: 'Trap' }, galerij: { nr: 5, naam: 'Galerij' }, terras: { nr: 6, naam: 'Dakterras' }, kamer: { nr: 7, naam: 'Slaapkamer' },
};
// naar welke kamer hij verder sluipt, met kans
const PAD = { patio: [['keuken', .5], ['salon', .5]], keuken: [['trap', .75], ['salon', .25]], salon: [['trap', .75], ['keuken', .25]], trap: [['galerij', .52], ['terras', .48]], galerij: [['deur', .88], ['trap', .12]], terras: [['raam', .88], ['trap', .12]] };
export const NAAST = { patio: ['keuken', 'salon'], keuken: ['patio', 'salon', 'trap'], salon: ['patio', 'keuken', 'trap'], trap: ['keuken', 'salon', 'galerij', 'terras'], galerij: ['trap'], terras: ['trap'] };
const NIVEAU = [0, 5, 7.5, 10, 12.5, 15, 19];
export const UUR = 14;           // seconden per uur, dus een nacht duurt 84 seconden

export class Night {
  constructor(n, rnd = Math.random) {
    this.n = n; this.rnd = rnd; this.t = 0; this.olie = 100; this.waar = 'patio'; this.plek = 0; this.deur = 0; this.luik = 0; this.lampL = 0; this.lampR = 0; this.tab = 0; this.cam = 'patio'; this.bel = 0; this.over = null; this.donker = 0; this.binnen = 0; this.wacht = 0; this.ev = []; this.rust = [0, 9, 6.5, 5, 4, 3, 2][n]; this.tik = 0;
  }
  get uur() { return Math.min(6, Math.floor(this.t / UUR)); }
  get niveau() { return Math.min(20, NIVEAU[this.n] + Math.max(0, this.uur - 1) * .7); }
  get tempo() { return 4.1 - this.n * .16; }
  get gebruik() { return this.donker ? 0 : this.deur + this.luik + this.lampL + this.lampR + this.tab; }
  meld(k, o = {}) { this.ev.push({ k, ...o }); }
  kies(l) { let r = this.rnd(), s = 0; for (const [k, w] of l) { s += w; if (r < s) return k; } return l[l.length - 1][0]; }
  naar(k) { const van = this.waar; this.waar = k; this.plek = Math.floor(this.rnd() * 97); this.meld('loop', { van, naar: k }); if (k === 'deur' || k === 'raam') this.wacht = 4.6 - this.n * .28 + this.rnd() * 1.6; }
  zet(k, v) { if (this.over || this.donker) return false; this[k] = v ? 1 : 0; return true; }
  // belletje in een kamer: Marco gaat kijken als hij er vlakbij is
  klingel(k) { if (this.n < 3 || this.bel > 0 || this.donker || this.over || !NAAST[k]) return false; this.bel = 9; this.olie = Math.max(0, this.olie - 2); this.meld('bel', { kamer: k }); if (NAAST[k].includes(this.waar) && this.rnd() < .85) this.lok = [k, .9]; return true; }
  // een mens bestuurt Marco (samen spelen): waar mag hij heen, en hoe lang moet hij nog wachten
  get buren() { return this.waar === 'deur' ? ['galerij'] : this.waar === 'raam' ? ['terras'] : [...NAAST[this.waar], ...(this.waar === 'galerij' ? ['deur'] : this.waar === 'terras' ? ['raam'] : [])]; }
  get kan() { return Math.max(0, this.adem || 0); }
  ga(k) { if (!this.mens || this.over || this.donker || this.binnen || this.kan > 0 || !this.buren.includes(k)) return false; this.naar(k); this.adem = k === 'deur' || k === 'raam' ? 2.6 : Math.max(1.6, 3.1 - this.n * .2); this.buiten = 0; return true; }
  gaBinnen() { if (!this.mens || this.over || this.binnen || this.kan > 0 || !(this.waar === 'deur' || this.waar === 'raam')) return false; if (this.waar === 'deur' ? this.deur : this.luik) { this.meld('klop', { bij: this.waar }); this.adem = 1.6; return false; } this.meld('binnen', { bij: this.waar }); this.binnen = 1e-3; this.via = this.waar; return true; }
  stap(dt) {
    this.ev.length = 0; if (this.over) return this.ev; const u0 = this.uur; this.t += dt; this.bel = Math.max(0, this.bel - dt); if (this.uur !== u0) this.meld('uur', { uur: this.uur }); if (this.uur >= 6) { this.over = 'gehaald'; this.meld('gehaald'); return this.ev; }
    if (this.donker) { this.donker += dt; if (this.donker > this.dEind) this.pak(); return this.ev; }
    this.olie -= dt * (.29 + .74 * this.gebruik) * (1 + .035 * (this.n - 1)); if (this.olie <= 0) { this.olie = 0; this.deur = this.luik = this.lampL = this.lampR = this.tab = 0; this.donker = 1e-3; this.dEind = 7 + this.rnd() * 7; this.waar = 'deur'; this.meld('donker'); return this.ev; }
    if (this.binnen) { this.binnen += dt; if (!this.tab || this.binnen > 5) this.pak(); return this.ev; }
    if (this.lok && (this.lok[1] -= dt) < 0) { this.naar(this.lok[0]); this.lok = null; this.tik = 0; return this.ev; }
    if (this.mens) {      // wordt hij bekeken of beschenen, dan durft hij minder snel; te lang voor een dichte deur en hij druipt af
      const l = this.tab && this.cam === this.waar || this.waar === 'deur' && this.lampL || this.waar === 'raam' && this.lampR; this.adem = Math.max(0, (this.adem || 0) - dt * (l ? .45 : 1)); const dicht = this.waar === 'deur' ? this.deur : this.waar === 'raam' && this.luik; this.buiten = dicht ? (this.buiten || 0) + dt : 0; if (this.buiten > 7) { this.meld('klop', { bij: this.waar }); this.naar(this.rnd() < .5 ? 'keuken' : 'salon'); this.adem = 2; this.buiten = 0; } return this.ev;
    }
    if (this.waar === 'deur' || this.waar === 'raam') {
      this.wacht -= dt; if (this.wacht < 0) { const dicht = this.waar === 'deur' ? this.deur : this.luik; if (dicht) { this.meld('klop', { bij: this.waar }); this.naar(this.rnd() < .5 ? 'patio' : this.rnd() < .5 ? 'keuken' : 'salon'); this.tik = -1.5; } else { this.meld('binnen', { bij: this.waar }); this.binnen = 1e-3; this.via = this.waar; } }
      return this.ev;
    }
    if (this.t < this.rust) return this.ev; this.tik += dt; if (this.tik < this.tempo) return this.ev; this.tik = 0; const ziet = this.tab && this.cam === this.waar; // kijk je naar hem, dan staat hij liever stil
    if (this.rnd() * 20 < this.niveau * (ziet ? .45 : 1) + (this.waar === 'patio' ? 2 : 0)) this.naar(this.kies(PAD[this.waar])); return this.ev;
  }
  pak() { this.over = 'wakker'; this.meld('wakker', { via: this.donker ? 'donker' : this.via }); }
}
