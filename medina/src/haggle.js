// Afdingen met Hassan. Geen three.js: puur regels, zodat het los te testen is (tools/test_haggle.mjs)
export const r5 = x => Math.max(5, Math.round(x / 5) * 5);
const pick = (a, r) => a[Math.floor(r() * a.length) % a.length];

// {p} = prijs, {n} = naam van het artikel
export const SAY = {
  open: ['Voor jou, mijn vriend, speciale prijs: {p} dirham. Handwerk, kijk!', 'Mooi oog heb je! {p} dirham. Mijn neef heeft er drie weken aan gewerkt.', '{p} dirham, ochtendprijs! De eerste klant brengt geluk.', 'Ah, {n}! Kwaliteit uit het Atlasgebergte. {p} dirham.'],
  boos: ['{o} dirham?! Voor {o} dirham krijg je de hanger erbij, niet het kledingstuk!', 'Wollah, daar koop ik nog geen garen voor!', 'Vriend... mijn ezel eet per dag meer dan {o} dirham.', 'La, la, la! Wil je dat mijn kinderen op straat slapen?'],
  tegen: ['Je bent een harde! Goed: {p} dirham.', 'Tsss... {p} dirham, maar niet tegen mijn broer zeggen.', 'Ik zak naar {p}. Voel de stof, voel!', 'Voor een vriend met zo\'n mooie baard: {p} dirham.', 'Luister, khouya. {p} dirham en ik strijk hem zelf.'],
  klein: ['Jij blijft staan, dus ik blijf ook bijna staan. {p} dirham.', 'Als jij niet omhoog gaat, ga ik niet omlaag. {p}.', 'Bezaf talmen! {p} dirham.'],
  duur: ['Te duur?! Bezaf?! Pff... {p} dirham dan.', 'Duur is een vliegticket. Dit is een investering. Maar goed: {p}.'],
  duur2: ['Dat zei je net ook al. {p} dirham, omdat ik van je hou.', 'Mijn oren werken goed, vriend. {p}.'],
  duur3: ['Zeg nog één keer bezaf en ik verdubbel de prijs!'],
  compliment: ['Haha! Mijn moeder zei ook altijd dat ik een mooie winkel heb. {p} dirham voor jou.', 'Eindelijk iemand met smaak! {p}, omdat je zo aardig bent.'],
  compliment2: ['Je praat mooi, maar van complimenten kan ik geen brood kopen.'],
  thee: ['Bismillah! Eerst thee, dan zaken. Ga zitten, khouya.', 'Atay! Zonder thee geen handel. Drie klontjes suiker?'],
  thee2: ['Nog een glas en we kunnen niet meer slapen. Doe een bod!'],
  weg: ['Wacht! Wacht wacht wacht! Kom terug! {p} dirham, laatste woord!', 'Hé! Marco! Waar ga je heen? {p}! Voor {p} neem je hem mee!', 'Khouya! Niet weglopen! Oké, oké: {p} dirham. Ik ben gek vandaag.'],
  weg2: ['Ga maar! De deur is daar! ...Morgen ben ik er ook.', 'Beslama, vriend. Bij de buurman is het slechter én duurder.'],
  laatste: ['Laatste prijs, bij de baard van mijn opa: {p} dirham.', 'Lager kan niet, dan betaal ik jou. {p}. Klaar.'],
  klaar: ['Safi! Genoeg. Jij wilt niet kopen, jij wilt praten.', 'Ik ben moe van jou. Kom straks terug met een echt bod.'],
  deal5: ['Aiaiai... jij bent erger dan mijn schoonmoeder. Mabrouk, meenemen voordat ik ga huilen!'],
  deal4: ['Safi! Jij hebt dit vaker gedaan. Mabrouk!'],
  deal3: ['Deal! Jij blij, ik blij. Bsaha!'],
  deal2: ['Mabrouk! Goede zaken... voor mij, haha!'],
  deal1: ['MABROUK! Kom gerust elke dag terug, mijn beste vriend!'],
  gratis: ['Weet je wat, je krijgt er een glas thee bij. Van het huis.'],
};
export const DARIJA = { bezaf: 'te veel / te duur', safi: 'klaar, goed zo', mabrouk: 'gefeliciteerd', bsaha: 'draag het in gezondheid', khouya: 'mijn broer', wollah: 'ik zweer het', bismillah: 'in Gods naam (voor je begint)', atay: 'muntthee', beslama: 'tot ziens', la: 'nee', salam: 'hallo (vrede)', shukran: 'dank je', wakha: 'oké', yallah: 'kom op' };

export class Haggle {
  // w = eerlijke waarde; last = prijs waar we eerder strandden; fame = hoe goed Hassan je kent (0..1)
  constructor(item, { rnd = Math.random, last = 0, fame = 0 } = {}) {
    this.item = item; this.rnd = rnd; const w = item.w; this.w = w;
    this.open = r5(w * (2.15 + rnd() * .85)); this.floor = r5(w * (.80 + rnd() * .20) * (1 - fame * .06)); this.ask = last ? Math.min(this.open, last) : this.open;
    this.patience = 6; this.mood = .55 + fame * .15; this.offers = []; this.used = {}; this.state = 'bezig'; this.price = 0;
  }
  line(k, extra = {}) { return pick(SAY[k], this.rnd).replaceAll('{p}', this.ask).replaceAll('{n}', this.item.naam).replaceAll('{o}', extra.o ?? ''); }
  out(type, k, extra) { return { type, ask: this.ask, patience: this.patience, mood: this.mood, state: this.state, say: k ? this.line(k, extra) : '' }; }
  start() { return this.out('open', 'open'); }
  drop(to) { this.ask = Math.max(this.floor, Math.min(this.ask, r5(to))); }
  tire(n) { this.patience -= n; if (this.patience <= 0) { this.state = 'klaar'; this.mood = Math.max(0, this.mood - .15); return true; } return false; }
  offer(v) {
    if (this.state !== 'bezig') return this.out('niets'); v = Math.round(v); const prev = this.offers.at(-1) || 0; this.offers.push(v);
    if (v >= this.ask) return this.deal(v);
    if (v < this.w * .38 || v < this.floor * .42) { this.mood = Math.max(0, this.mood - .16); if (this.tire(1.5)) return this.out('klaar', 'klaar'); return this.out('boos', 'boos', { o: v }); }
    const raise = prev ? (v - prev) / Math.max(this.ask - prev, 1) : .3, gap = (this.ask - v) / this.ask;
    // goed genoeg?
    if (v >= this.floor) { const p = 1 - Math.pow(gap, .7) * (1.35 - this.mood * .6) + (6 - this.patience) * .07; if (this.rnd() < p || gap < .05) return this.deal(v); }
    if (this.tire(1)) return this.out('klaar', 'klaar');
    const target = Math.max(this.floor, v), k = (raise < .04 && prev ? .10 : .26 + .5 * Math.min(raise, .5)) * (.65 + this.mood * .7); this.drop(this.ask - (this.ask - target) * k);
    if (this.ask <= this.floor * 1.03 || this.patience <= 1) return this.out('laatste', 'laatste'); this.mood = Math.min(1, this.mood + Math.min(raise, .3) * .15);
    return this.out('tegen', raise < .04 && prev ? 'klein' : 'tegen');
  }
  tactic(t) {
    if (this.state !== 'bezig') return this.out('niets'); const n = this.used[t] = (this.used[t] || 0) + 1;
    if (t === 'duur') { if (n === 1) { this.drop(this.ask - (this.ask - this.floor) * (.18 + this.mood * .10)); return this.out('tegen', 'duur'); } if (n === 2) { this.drop(this.ask - (this.ask - this.floor) * .06); this.patience -= .5; return this.out('tegen', 'duur2'); } if (this.tire(1.5)) return this.out('klaar', 'klaar'); return this.out('boos', 'duur3'); }
    if (t === 'compliment') { if (n === 1) { this.mood = Math.min(1, this.mood + .2); this.drop(this.ask - (this.ask - this.floor) * .08); return this.out('blij', 'compliment'); } this.patience -= .5; return this.out('klein', 'compliment2'); }
    if (t === 'thee') { if (n === 1) { this.mood = Math.min(1, this.mood + .15); this.patience = Math.min(6, this.patience + 2.5); return this.out('thee', 'thee'); } return this.out('klein', 'thee2'); }
    if (t === 'weg') {
      const best = Math.max(0, ...this.offers), serious = best >= this.floor * .62 || this.offers.length >= 2;
      if (n === 1 && serious) { this.drop(Math.max(this.floor * (1.02 + this.rnd() * .10), this.ask - (this.ask - this.floor) * (.55 + this.mood * .25))); this.patience = Math.max(this.patience, 2); return this.out('terug', 'weg'); }
      this.state = 'weg'; return this.out('weg', 'weg2');
    }
  }
  deal(v) { this.state = 'verkocht'; this.price = v; const s = this.stars(v); return { ...this.out('deal', 'deal' + s), price: v, stars: s, saved: this.open - v }; }
  stars(v) { const k = (this.open - v) / Math.max(1, this.open - this.floor); return k > .93 ? 5 : k > .78 ? 4 : k > .52 ? 3 : k > .22 ? 2 : 1; }
}
