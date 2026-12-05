/*
 * Vuurwerk Voorraad – voorraadbeheer + showroom.
 * Geen frameworks of externe bibliotheken; werkt volledig lokaal.
 * Data: via server.py in data/voorraad.json, als pagina in Claude online in je account, anders in de browser (localStorage).
 */
(function () {
  'use strict';

  // ───────────────────────── basis ─────────────────────────
  const BTW = 1.21;
  const SLEUTEL = 'vuurwerk-voorraad-v1';
  const CATEGORIEEN = {
    compound: 'Compound',
    cake: 'Cake',
    pakket: 'Pakket',
    fontein: 'Fontein',
    grond: 'Knal & grond',
  };
  const STIJLEN = {
    fan: 'Waaier (fan)',
    ishape: 'Recht omhoog (I-shape)',
    duo: 'Dubbele waaier',
    triple: 'Drie tegelijk',
    mix: 'Mix / pakket',
    mortar: 'Mortieren',
    ground: 'Grondvuurwerk',
    fountain: 'Fontein',
    'duo-fountain': 'Dubbele fontein',
  };
  const EFFECTEN = {
    peony: 'Peony',
    dahlia: 'Dahlia',
    ring: 'Ring',
    palm: 'Palm',
    willow: 'Willow / goudregen',
    crackling: 'Crackling',
    blink: 'Blink / strobe',
    ghost: 'Ghost (kleurwissel)',
    salute: 'Knal (flits)',
    mine: 'Mine',
    tail: 'Staart',
  };
  const MUTATIE_TYPES = { verkoop: 'Verkoop', inkoop: 'Bijgeboekt', correctie: 'Correctie' };

  const euro = new Intl.NumberFormat('nl-NL', { style: 'currency', currency: 'EUR' });
  const getal = new Intl.NumberFormat('nl-NL', { maximumFractionDigits: 2 });
  const datumFmt = new Intl.DateTimeFormat('nl-NL', { dateStyle: 'medium', timeStyle: 'short' });
  const fmtEuro = (v) => (v == null || Number.isNaN(v) ? '—' : euro.format(v));
  const fmtGetal = (v) => (v == null || Number.isNaN(v) ? '—' : getal.format(v));

  const $ = (sel, el = document) => el.querySelector(sel);
  const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  const kloon = (o) => JSON.parse(JSON.stringify(o));
  const wacht = (ms) => new Promise((klaar) => setTimeout(klaar, ms));

  // Draait de app als pagina in Claude (artifact)? Dan: opslag in het Claude-account,
  // video's openen op YouTube en downloads via Claude.
  const IN_CLAUDE = typeof window.claude?.use === 'function';
  const TAB_ID = 'tab-' + uid();
  const DB_PAD = 'voorraad/hoofd';
  async function claudeCap(naam) {
    try {
      return IN_CLAUDE ? await window.claude.use(naam) : null;
    } catch (e) {
      return null;
    }
  }
  const watchUrl = (id) => 'https://www.youtube.com/watch?v=' + encodeURIComponent(id);
  const slug = (s) => String(s || 'product').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'product';
  const leesGetal = (v) => {
    if (v == null) return null;
    const s = String(v).trim().replace(/\s/g, '').replace(/€/g, '');
    if (!s) return null;
    const n = Number(s.includes(',') ? s.replace(/\./g, '').replace(',', '.') : s);
    return Number.isFinite(n) ? n : null;
  };

  // ───────────────────────── state ─────────────────────────
  let state = null;
  const ui = {
    weergave: 'showroom',
    zoek: '',
    categorie: '',
    levering: '',
    sorteer: 'standaard',
    aandacht: false,
    detailId: null,
    detailTab: 'verkoop',
  };

  function normaliseer(p) {
    p.id = p.id || slug(p.naam) + '-' + uid();
    p.naam = p.naam || p.lijstnaam || 'Naamloos product';
    p.lijstnaam = p.lijstnaam || p.naam;
    p.categorie = CATEGORIEEN[p.categorie] ? p.categorie : 'compound';
    p.eenheid = p.eenheid === 'doos' ? 'doos' : 'st';
    if (p.eenheid === 'st') p.perEenheid = 1;
    p.inkoopAantal = Number(p.inkoopAantal) || 0;
    p.inkoopPrijs = p.inkoopPrijs == null ? null : Number(p.inkoopPrijs);
    p.winkelprijs = p.winkelprijs == null ? null : Number(p.winkelprijs);
    p.minVoorraad = p.minVoorraad == null ? 1 : Number(p.minVoorraad);
    p.specs = p.specs || {};
    p.effecten = Array.isArray(p.effecten) ? p.effecten : [];
    p.kleuren = Array.isArray(p.kleuren) ? p.kleuren : [];
    p.videos = Array.isArray(p.videos) ? p.videos.filter((v) => v && /^[\w-]{11}$/.test(v.id)) : [];
    p.show = Object.assign({ stijl: 'fan', kleuren: ['#ffc94d', '#ff5d8f', '#4cc9f0'], effecten: ['peony'], tempo: 3 }, p.show || {});
    const kleuren = (Array.isArray(p.show.kleuren) ? p.show.kleuren : []).filter((c) => /^#[0-9a-f]{3,8}$/i.test(c));
    p.show.kleuren = kleuren.length ? kleuren : ['#ffc94d', '#ff5d8f', '#4cc9f0'];
    p.show.effecten = Array.isArray(p.show.effecten) ? p.show.effecten : ['peony'];
    return p;
  }

  function startState() {
    const s = JSON.parse(JSON.stringify(window.VUURWERK_START));
    s.producten.forEach(normaliseer);
    s.mutaties = [];
    return s;
  }

  function geldigeState(d) {
    return d && typeof d === 'object' && Array.isArray(d.producten) && d.producten.length >= 0;
  }

  // ───────────────────────── opslag ─────────────────────────
  // Drie manieren:
  //  - server:  via server.py in data/voorraad.json (lokaal gestart met start.bat)
  //  - browser: alleen in deze browser (index.html los geopend)
  //  - claude:  als pagina in Claude; voorraad staat online in je Claude-account en is
  //             op elk apparaat hetzelfde. Deze browser houdt een kopie voor snel starten.
  const SYNC_SLEUTEL = SLEUTEL + '-sync';

  // Wijzigingen van dit apparaat die nog niet online stonden, toevoegen aan de online versie.
  function voegSamen(online, lokaal, bekendeIds) {
    const s = kloon(online);
    s.mutaties = Array.isArray(s.mutaties) ? s.mutaties : [];
    const onlineIds = new Set(s.mutaties.map((m) => m.id));
    const producten = new Set(s.producten.map((p) => p.id));
    const nieuw = (lokaal.mutaties || []).filter((m) => !onlineIds.has(m.id) && !bekendeIds.has(m.id) && producten.has(m.productId));
    s.mutaties.push(...kloon(nieuw));
    s.mutaties.sort((a, b) => String(a.datum).localeCompare(String(b.datum)));
    return { samen: s, toegevoegd: nieuw.length };
  }

  const Opslag = {
    modus: IN_CLAUDE ? 'claude' : 'browser',
    timer: 0,
    wachtrij: false,
    laatst: null,
    fout: false,
    // alleen voor modus 'claude'
    doc: null,
    status: 'laden', // laden | traag | ok | geen | luisterfout | weg
    geladen: false,
    bezig: false,
    alleenLezen: false,
    foutTekst: '',
    pauze: 5000,
    sync: { t: 0, ids: new Set() }, // versie die het laatst gelijk was aan de online versie

    async laad() {
      let data = null;
      if (!IN_CLAUDE && location.protocol.startsWith('http')) {
        try {
          const r = await fetch('api/voorraad', { cache: 'no-store' });
          if (r.ok) {
            const j = await r.json();
            this.modus = 'server';
            data = j.data;
          }
        } catch (e) { /* geen server: val terug op browseropslag */ }
      }
      if (!geldigeState(data)) {
        try {
          data = JSON.parse(localStorage.getItem(SLEUTEL));
        } catch (e) {
          data = null;
        }
      }
      return geldigeState(data) ? data : null;
    },

    cache() {
      try {
        localStorage.setItem(SLEUTEL, JSON.stringify(state));
      } catch (e) { /* vol of geblokkeerd */ }
    },

    bewaar() {
      state.bijgewerkt = Math.max(Date.now(), (state.bijgewerkt || 0) + 1, this.sync.t + 1);
      this.cache();
      if (this.modus === 'claude') {
        this.wachtrij = true;
        this.planClaude(400);
        toonOpslagStatus();
        return;
      }
      if (this.modus !== 'server') {
        this.laatst = new Date();
        toonOpslagStatus();
        return;
      }
      this.wachtrij = true;
      clearTimeout(this.timer);
      this.timer = setTimeout(() => this.schrijf(), 300);
    },

    async schrijf(keepalive) {
      if (this.modus === 'claude') return this.schrijfClaude();
      if (!this.wachtrij) return;
      this.wachtrij = false;
      try {
        const r = await fetch('api/voorraad', {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(state),
          keepalive: !!keepalive,
        });
        if (!r.ok) throw new Error('HTTP ' + r.status);
        this.fout = false;
        this.laatst = new Date();
      } catch (e) {
        if (!this.fout) toast('Opslaan in data/voorraad.json mislukt. De wijziging staat wel in deze browser.', 'fout');
        this.fout = true;
      }
      toonOpslagStatus();
    },

    // ── online opslag in Claude ──
    leesSync() {
      try {
        const s = JSON.parse(localStorage.getItem(SYNC_SLEUTEL));
        if (s && typeof s.t === 'number') this.sync = { t: s.t, ids: new Set(Array.isArray(s.ids) ? s.ids : []) };
      } catch (e) { /* geen eerdere synchronisatie */ }
    },

    zetSync(data) {
      const ids = (data.mutaties || []).map((m) => m.id);
      this.sync = { t: data.bijgewerkt || 0, ids: new Set(ids) };
      try {
        localStorage.setItem(SYNC_SLEUTEL, JSON.stringify({ t: this.sync.t, ids }));
      } catch (e) { /* geblokkeerd */ }
    },

    async verbindClaude() {
      this.leesSync();
      toonOpslagStatus();
      const db = await claudeCap('db');
      if (!db) {
        this.status = 'geen';
        toonOpslagStatus();
        return;
      }
      try {
        this.doc = db.doc(DB_PAD);
      } catch (e) {
        this.status = 'geen';
        toonOpslagStatus();
        return;
      }
      const traag = setTimeout(() => {
        if (!this.geladen) {
          this.status = 'traag';
          toonOpslagStatus();
        }
      }, 10000);
      this.doc.onSnapshot(
        (snap) => {
          if (!snap.metadata.fromCache) clearTimeout(traag);
          this.ontvang(snap);
        },
        (fout) => {
          clearTimeout(traag);
          this.status = fout && fout.code === 'revoked' ? 'weg' : 'luisterfout';
          toonOpslagStatus();
        }
      );
    },

    ontvang(snap) {
      if (snap.metadata.hasPendingWrites) return; // eigen schrijfactie, nog onderweg
      if (snap.metadata.fromCache && !this.geladen) return; // wacht op het echte antwoord
      const eerste = !this.geladen;
      this.geladen = true;
      if (this.status === 'laden' || this.status === 'traag') this.status = 'ok';
      const online = snap.exists ? snap.data() : null;
      const lokaalGewijzigd = !!state.bijgewerkt && state.bijgewerkt !== this.sync.t;

      if (!geldigeState(online)) {
        // nog niets online: zodra er iets gewijzigd is, gaat de voorraad online
        if (lokaalGewijzigd) {
          this.wachtrij = true;
          this.planClaude(0);
        }
        toonOpslagStatus();
        return;
      }
      if (online.schrijver === TAB_ID || (online.bijgewerkt || 0) === this.sync.t) {
        // onze eigen opgeslagen versie, of niets nieuws; wijzigingen van voor het laden alsnog online zetten
        if (eerste && lokaalGewijzigd) {
          this.wachtrij = true;
          this.planClaude(0);
        }
        toonOpslagStatus();
        return;
      }
      if (!lokaalGewijzigd) {
        this.neemOver(online);
        if (!eerste) toast('Voorraad bijgewerkt vanaf een ander apparaat.');
        return;
      }
      // beide kanten gewijzigd: online versie + nieuwe verkopen/mutaties van dit apparaat
      const { samen, toegevoegd } = voegSamen(online, state, this.sync.ids);
      this.neemOver(online, samen);
      if (toegevoegd) {
        state.bijgewerkt = Math.max(Date.now(), (online.bijgewerkt || 0) + 1);
        this.cache();
        this.wachtrij = true;
        this.planClaude(0);
        toast(`${toegevoegd} ${toegevoegd === 1 ? 'wijziging' : 'wijzigingen'} van dit apparaat samengevoegd met de online voorraad.`, 'ok');
      } else if (!eerste) toast('Voorraad bijgewerkt vanaf een ander apparaat.');
    },

    neemOver(online, samen) {
      const s = kloon(samen || online);
      delete s.schrijver;
      s.producten.forEach(normaliseer);
      s.mutaties = Array.isArray(s.mutaties) ? s.mutaties : [];
      state = s;
      this.zetSync(online);
      this.cache();
      renderAlles();
      toonOpslagStatus();
    },

    planClaude(ms) {
      clearTimeout(this.timer);
      this.timer = setTimeout(() => this.schrijfClaude(), ms);
    },

    async schrijfClaude() {
      if (!this.doc || !this.geladen || this.alleenLezen || this.bezig || !this.wachtrij) return;
      if (this.status === 'weg') return;
      this.wachtrij = false;
      this.bezig = true;
      toonOpslagStatus();
      const body = kloon(state);
      body.schrijver = TAB_ID;
      let fout = null;
      for (let poging = 0; poging < 2; poging++) {
        try {
          await this.doc.set(body);
          fout = null;
          break;
        } catch (e) {
          fout = e || {};
          if (fout.code !== 'unavailable' || poging) break;
          await wacht(600 + Math.random() * 900);
        }
      }
      this.bezig = false;
      if (!fout) {
        this.fout = false;
        this.foutTekst = '';
        this.pauze = 5000;
        this.laatst = new Date();
        this.zetSync(body);
        if (this.wachtrij) this.planClaude(400);
      } else this.schrijfFout(fout, body);
      toonOpslagStatus();
    },

    schrijfFout(e, body) {
      const code = e.code;
      const eersteFout = !this.fout;
      this.fout = true;
      let opnieuw = false;
      if (code === 'invalid_argument' || code === 'transform_error') {
        if (JSON.stringify(body).length > 250000) {
          this.foutTekst = 'De voorraad is te groot om online op te slaan. Download een back-up en verwijder oude mutaties.';
        } else {
          // geen schrijfrechten (bijvoorbeeld gedeeld als 'alleen bekijken')
          this.alleenLezen = true;
          this.fout = false;
          toast('Je kunt deze voorraad alleen bekijken. Wijzigingen worden niet online bewaard.', 'fout');
          return;
        }
      } else if (code === 'quota_exceeded') {
        this.foutTekst = 'De online opslag is vol. Download een back-up.';
      } else if (code === 'revoked' || code === 'not_granted' || code === 'capability_disabled' || code === 'capability_removed') {
        this.status = 'weg';
        this.foutTekst = '';
      } else {
        this.foutTekst = 'Online opslaan lukt nu niet. Wordt opnieuw geprobeerd; de wijziging staat wel op dit apparaat.';
        opnieuw = true;
      }
      if (opnieuw) {
        this.wachtrij = true;
        this.planClaude(this.pauze);
        this.pauze = Math.min(this.pauze * 2, 60000);
      }
      if (eersteFout && this.foutTekst) toast(this.foutTekst, 'fout');
    },
  };

  function toonOpslagStatus() {
    const el = $('#opslag-status');
    if (!el) return;
    const tijd = Opslag.laatst ? ' · ' + Opslag.laatst.toLocaleTimeString('nl-NL', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '';
    let klasse = 'ok';
    let tekst;
    if (Opslag.modus === 'claude') {
      const o = Opslag;
      if (o.status === 'geen') {
        klasse = 'browser';
        tekst = 'Online opslag is hier niet beschikbaar: wijzigingen staan alleen op dit apparaat.';
      } else if (o.status === 'weg') {
        klasse = 'fout';
        tekst = 'Online opslag is niet meer beschikbaar: wijzigingen staan alleen op dit apparaat.';
      } else if (o.alleenLezen) {
        klasse = 'browser';
        tekst = 'Alleen bekijken: wijzigingen worden niet online bewaard.';
      } else if (!o.geladen) {
        klasse = o.status === 'laden' ? 'browser' : 'fout';
        tekst = o.status === 'laden'
          ? 'Voorraad laden uit je Claude-account…'
          : 'Online opslag is nog niet bereikbaar. Wijzigingen staan voorlopig op dit apparaat en gaan online zodra het weer lukt.';
      } else if (o.fout) {
        klasse = 'fout';
        tekst = o.foutTekst || 'Online opslaan mislukt.';
      } else if (o.bezig || o.wachtrij) {
        klasse = 'browser';
        tekst = 'Opslaan…';
      } else {
        tekst = 'Online opgeslagen in je Claude-account' + tijd + '. Op je telefoon en computer zie je dezelfde voorraad.';
        if (o.status === 'luisterfout') tekst += ' Herlaad de pagina om wijzigingen van andere apparaten te zien.';
      }
    } else if (Opslag.modus === 'server') {
      klasse = Opslag.fout ? 'fout' : 'ok';
      tekst = Opslag.fout ? 'Opslaan op schijf mislukt (wel in browser bewaard)' : 'Opgeslagen in data/voorraad.json' + tijd;
    } else {
      klasse = 'browser';
      tekst = 'Opgeslagen in deze browser' + tijd + '. Start via start.bat voor opslag op schijf en video’s in de app.';
    }
    el.className = 'opslag-status ' + klasse;
    el.textContent = tekst;
  }

  function bewaarEnToon() {
    Opslag.bewaar();
    renderAlles();
  }

  // ───────────────────────── berekeningen ─────────────────────────
  const product = (id) => state.producten.find((p) => p.id === id);
  const mutatiesVan = (p) => state.mutaties.filter((m) => m.productId === p.id);

  function beginVoorraad(p) {
    return p.perEenheid ? p.inkoopAantal * p.perEenheid : null;
  }
  function voorraad(p) {
    const b = beginVoorraad(p);
    if (b == null) return null;
    return mutatiesVan(p).reduce((som, m) => som + m.aantal, b);
  }
  function maxVoorraad(p) {
    const b = beginVoorraad(p);
    if (b == null) return null;
    const bij = mutatiesVan(p).filter((m) => m.type === 'inkoop').reduce((s, m) => s + m.aantal, 0);
    return Math.max(b + bij, voorraad(p), 1);
  }
  function verkocht(p) {
    return mutatiesVan(p).filter((m) => m.type === 'verkoop').reduce((s, m) => s - m.aantal, 0);
  }
  function omzet(p) {
    return mutatiesVan(p).filter((m) => m.type === 'verkoop').reduce((s, m) => s + -m.aantal * (m.prijs || 0), 0);
  }
  const inkoopTotaal = (p) => (p.inkoopPrijs || 0) * p.inkoopAantal;
  const kostprijs = (p) => (p.perEenheid && p.inkoopPrijs != null ? (p.inkoopPrijs * BTW) / p.perEenheid : null);
  function marge(p) {
    const k = kostprijs(p);
    return k != null && p.winkelprijs != null ? p.winkelprijs - k : null;
  }
  function status(p) {
    const v = voorraad(p);
    if (v == null) return 'onbekend';
    if (v <= 0) return 'op';
    if (v <= p.minVoorraad && v < maxVoorraad(p)) return 'bijna'; // pas melden als er al iets verkocht is
    if (p.winkelprijs == null) return 'prijs';
    return 'ok';
  }
  const aandacht = (p) => status(p) !== 'ok';
  const STATUS_LABEL = { op: 'Uitverkocht', bijna: 'Bijna op', onbekend: 'Inhoud doos?', prijs: 'Prijs ontbreekt', ok: 'Op voorraad' };

  function accent(p) {
    const k = p.show && p.show.kleuren && p.show.kleuren.length ? p.show.kleuren : ['#ffc94d'];
    return [k[0], k[1] || k[0], k[2] || k[1] || k[0]];
  }

  function specRegels(p) {
    const s = p.specs || {};
    const r = [];
    if (s.schoten) r.push(['Schoten', s.schoten]);
    if (s.kruit) r.push(['Kruitgewicht', s.kruit + ' g']);
    if (s.kaliber) r.push(['Kaliber', s.kaliber + ' mm']);
    if (s.duur) r.push(['Brandduur', s.duur + ' s']);
    if (s.hoogte) r.push(['Hoogte', s.hoogte + ' m']);
    if (s.patroon) r.push(['Patroon', s.patroon]);
    return r;
  }
  function specKort(p) {
    const s = p.specs || {};
    return [s.schoten && s.schoten + ' schoten', s.kruit && s.kruit + ' g', s.kaliber && s.kaliber + ' mm', s.duur && s.duur + ' s'].filter(Boolean).join(' · ');
  }

  // ───────────────────────── mutaties ─────────────────────────
  function muteer(p, type, aantal, extra = {}) {
    const v = voorraad(p);
    if (v == null) {
      toast('Vul eerst in hoeveel stuks er in een doos zitten.', 'fout');
      return null;
    }
    aantal = Math.round(aantal);
    if (!aantal) return null;
    if (v + aantal < 0) {
      toast(`Niet genoeg voorraad: er zijn nog ${v} stuks van ${p.naam}.`, 'fout');
      return null;
    }
    const m = {
      id: uid(),
      productId: p.id,
      datum: new Date().toISOString(),
      type,
      aantal,
      prijs: extra.prijs ?? null,
      notitie: extra.notitie || '',
    };
    state.mutaties.push(m);
    bewaarEnToon();
    return m;
  }

  function verkoop(p, aantal = 1, prijs = p.winkelprijs, notitie = '') {
    if (prijs == null) {
      toast('Vul eerst een winkelprijs in voor ' + p.naam + '.', 'fout');
      openDetail(p.id);
      return;
    }
    const m = muteer(p, 'verkoop', -Math.abs(aantal), { prijs, notitie });
    if (m) {
      toast(`${Math.abs(m.aantal)}× ${p.naam} verkocht voor ${fmtEuro(Math.abs(m.aantal) * prijs)}`, 'ok', {
        label: 'Ongedaan maken',
        fn: () => maakOngedaan(m.id),
      });
    }
  }

  function maakOngedaan(mutatieId) {
    const i = state.mutaties.findIndex((m) => m.id === mutatieId);
    if (i < 0) return;
    const m = state.mutaties[i];
    const p = product(m.productId);
    if (p) {
      const v = voorraad(p);
      if (v != null && v - m.aantal < 0) {
        toast('Kan niet ongedaan maken: dan zou de voorraad negatief worden.', 'fout');
        return;
      }
    }
    state.mutaties.splice(i, 1);
    bewaarEnToon();
    toast('Mutatie ongedaan gemaakt.');
  }

  function zetPerEenheid(p, n) {
    n = Math.round(n);
    if (!(n >= 1)) {
      toast('Vul een geldig aantal stuks per doos in (1 of meer).', 'fout');
      return false;
    }
    const oud = p.perEenheid;
    p.perEenheid = n;
    const nieuweV = voorraad(p);
    if (nieuweV < 0) {
      // kan alleen als er al meer verkocht is dan de nieuwe beginvoorraad
      p.perEenheid = oud;
      toast('Dat aantal past niet bij wat er al verkocht is.', 'fout');
      return false;
    }
    bewaarEnToon();
    toast(`${p.naam}: ${n} stuks per doos. Voorraad is nu ${nieuweV} stuks.`, 'ok');
    return true;
  }

  // ───────────────────────── KPI's ─────────────────────────
  function renderKpis() {
    const ps = state.producten;
    let stuks = 0, onbekendeDozen = 0, uitverkocht = 0, verkochtStuks = 0, omzetTot = 0, kostVerkocht = 0;
    let voorraadWaarde = 0, inkoopEx = 0, onvolledig = 0, winstBasisOmzet = 0, winstBasisInkoop = 0;

    for (const p of ps) {
      const v = voorraad(p);
      inkoopEx += inkoopTotaal(p);
      if (v == null) onbekendeDozen += p.inkoopAantal;
      else {
        stuks += v;
        if (v <= 0) uitverkocht++;
      }
      const vk = verkocht(p);
      const oz = omzet(p);
      verkochtStuks += vk;
      omzetTot += oz;
      const k = kostprijs(p);
      if (k != null) kostVerkocht += vk * k;
      if (v != null && p.winkelprijs != null) {
        voorraadWaarde += v * p.winkelprijs;
        winstBasisOmzet += oz + v * p.winkelprijs;
        winstBasisInkoop += inkoopTotaal(p) * BTW + mutatiesVan(p).filter((m) => m.type === 'inkoop').reduce((s, m) => s + m.aantal * (k || 0), 0);
      } else onvolledig++;
    }
    const winst = omzetTot - kostVerkocht;
    const verwacht = winstBasisOmzet - winstBasisInkoop;

    const kpi = (label, waarde, sub, cls = '') => `
      <div class="kpi ${cls}">
        <span class="kpi-label">${label}</span>
        <strong class="kpi-waarde">${waarde}</strong>
        <span class="kpi-sub">${sub}</span>
      </div>`;

    $('#kpis').innerHTML = [
      kpi('Op voorraad', `${fmtGetal(stuks)} <small>stuks</small>`,
        `${ps.length} producten · ${uitverkocht} uitverkocht` + (onbekendeDozen ? ` · <b class="let-op">${onbekendeDozen} doos/dozen nog tellen</b>` : '')),
      kpi('Inkoop', fmtEuro(inkoopEx), `incl. btw ${fmtEuro(inkoopEx * BTW)}`),
      kpi('Verkocht', `${fmtGetal(verkochtStuks)} <small>stuks</small>`, `omzet ${fmtEuro(omzetTot)}`, 'kpi-verkoop'),
      kpi('Winst tot nu toe', fmtEuro(winst), omzetTot ? `marge ${Math.round((winst / omzetTot) * 100)}% op verkopen` : 'nog geen verkopen', winst >= 0 ? 'kpi-winst' : 'kpi-verlies'),
      kpi('Voorraadwaarde', fmtEuro(voorraadWaarde),
        `verwachte winst bij uitverkoop ${fmtEuro(verwacht)}` + (onvolledig ? ` <span class="let-op">(${onvolledig} product${onvolledig === 1 ? '' : 'en'} nog onvolledig)</span>` : '')),
    ].join('');
  }

  // ───────────────────────── filters ─────────────────────────
  function gefilterd() {
    const z = ui.zoek.trim().toLowerCase();
    let lijst = state.producten.filter((p) => {
      if (ui.categorie && p.categorie !== ui.categorie) return false;
      if (ui.levering && String(p.levering) !== ui.levering) return false;
      if (ui.aandacht && !aandacht(p)) return false;
      if (z) {
        const hooi = [p.naam, p.lijstnaam, p.merk, p.artikel, p.type, CATEGORIEEN[p.categorie], ...(p.effecten || []), ...(p.kleuren || [])].join(' ').toLowerCase();
        if (!z.split(/\s+/).every((w) => hooi.includes(w))) return false;
      }
      return true;
    });
    const volgorde = new Map(state.producten.map((p, i) => [p.id, i]));
    const nul = (v, alt) => (v == null ? alt : v);
    const sorteer = {
      standaard: (a, b) => volgorde.get(a.id) - volgorde.get(b.id),
      naam: (a, b) => a.naam.localeCompare(b.naam, 'nl'),
      voorraad: (a, b) => nul(voorraad(a), 1e9) - nul(voorraad(b), 1e9),
      prijs: (a, b) => nul(b.winkelprijs, -1) - nul(a.winkelprijs, -1),
      marge: (a, b) => nul(marge(b), -1e9) - nul(marge(a), -1e9),
      verkocht: (a, b) => verkocht(b) - verkocht(a),
    }[ui.sorteer];
    lijst = lijst.slice().sort(sorteer || undefined);
    return lijst;
  }

  function renderChips() {
    const tel = {};
    state.producten.forEach((p) => (tel[p.categorie] = (tel[p.categorie] || 0) + 1));
    const chip = (waarde, label, n) => `<button type="button" class="chip" data-categorie="${waarde}" aria-pressed="${ui.categorie === waarde}">${label}<span>${n}</span></button>`;
    $('#filter-categorie').innerHTML = chip('', 'Alles', state.producten.length) +
      Object.keys(CATEGORIEEN).filter((k) => tel[k]).map((k) => chip(k, CATEGORIEEN[k], tel[k])).join('');
  }

  // ───────────────────────── showroom ─────────────────────────
  const kaarten = new Map(); // id → { el, scene, showSleutel }

  function maakKaart(p) {
    const el = document.createElement('article');
    el.className = 'kaart';
    el.dataset.id = p.id;
    el.tabIndex = 0;
    el.setAttribute('aria-label', p.naam);
    el.innerHTML = `
      <div class="kaart-show"><canvas aria-hidden="true"></canvas><div class="kaart-overlay"></div></div>
      <div class="kaart-body"></div>`;
    const scene = window.VuurwerkKunst.maak($('canvas', el), p.show);
    const k = { el, scene, showSleutel: JSON.stringify(p.show) };
    kaarten.set(p.id, k);
    return k;
  }

  function vulKaart(k, p) {
    const [a1, a2, a3] = accent(p);
    k.el.style.setProperty('--accent', a1);
    k.el.style.setProperty('--accent2', a2);
    k.el.style.setProperty('--accent3', a3);
    const st = status(p);
    k.el.dataset.status = st;

    const sleutel = JSON.stringify(p.show);
    if (sleutel !== k.showSleutel) {
      k.scene.zetShow(p.show);
      k.showSleutel = sleutel;
    }

    $('.kaart-overlay', k.el).innerHTML = `
      <div class="kaart-labels">
        <span class="label">${esc(CATEGORIEEN[p.categorie])}</span>
        ${p.videos.length ? `<span class="label label-video" title="${p.videos.length} video('s)">▶ ${p.videos.length > 1 ? p.videos.length + ' video’s' : 'video'}</span>` : '<span class="label label-zwak">geen video</span>'}
      </div>
      ${st !== 'ok' ? `<span class="kaart-status status-${st}">${STATUS_LABEL[st]}</span>` : ''}
      <span class="kaart-levering">L${esc(p.levering)}</span>`;

    const v = voorraad(p);
    const mx = maxVoorraad(p);
    const m = marge(p);
    let voorraadHtml;
    if (v == null) {
      voorraadHtml = `
        <div class="doos-vraag">
          <div class="doos-tekst">${p.inkoopAantal} ${p.inkoopAantal === 1 ? 'doos' : 'dozen'}, inhoud nog onbekend</div>
          <form class="doos-form" data-actie="per-doos">
            <input type="number" min="1" step="1" inputmode="numeric" placeholder="stuks per doos" aria-label="Stuks per doos" required>
            <button class="knop knop-klein knop-glans" type="submit">Opslaan</button>
          </form>
        </div>`;
    } else {
      const pct = mx ? Math.max(0, Math.min(100, (v / mx) * 100)) : 0;
      voorraadHtml = `
        <div class="voorraad-rij">
          <div class="voorraad-getal"><strong>${fmtGetal(v)}</strong><span>van ${fmtGetal(mx)} stuks${p.eenheid === 'doos' ? ` · ${p.inkoopAantal}×${p.perEenheid}/doos` : ''}</span></div>
          <div class="balkje" role="progressbar" aria-valuemin="0" aria-valuemax="${mx}" aria-valuenow="${v}"><i style="width:${pct}%"></i></div>
        </div>`;
    }

    const acties = v == null ? '' : `
      <div class="kaart-acties">
        <button class="knop knop-klein knop-verkoop" type="button" data-actie="verkoop" ${v <= 0 ? 'disabled' : ''}>Verkoop 1</button>
        <button class="knop knop-klein" type="button" data-actie="plus" title="1 stuk bijboeken">＋1</button>
        <button class="knop knop-klein knop-stil" type="button" data-actie="open">Details</button>
      </div>`;

    $('.kaart-body', k.el).innerHTML = `
      <div class="kaart-merk">${esc(p.merk)}${p.artikel ? ` · art. ${esc(p.artikel)}` : ''}</div>
      <h3 class="kaart-naam">${esc(p.naam)}</h3>
      <div class="kaart-specs">${esc(specKort(p) || p.type || '')}</div>
      ${voorraadHtml}
      <div class="kaart-prijs">
        <span class="prijs">${p.winkelprijs != null ? fmtEuro(p.winkelprijs) : '<span class="let-op">prijs?</span>'}<small> per stuk</small></span>
        ${m != null ? `<span class="marge ${m >= 0 ? 'pos' : 'neg'}">${m >= 0 ? '+' : ''}${fmtEuro(m)} marge</span>` : ''}
      </div>
      ${acties}`;
  }

  function renderShowroom() {
    const lijst = gefilterd();
    const raster = $('#showroom');
    const ids = new Set(lijst.map((p) => p.id));

    // verwijderde producten opruimen
    for (const [id, k] of kaarten) {
      if (!product(id)) {
        k.scene.vernietig();
        k.el.remove();
        kaarten.delete(id);
      } else if (!ids.has(id) && k.el.isConnected) k.el.remove();
    }
    lijst.forEach((p) => {
      const k = kaarten.get(p.id) || maakKaart(p);
      vulKaart(k, p);
      raster.appendChild(k.el); // verplaatst bestaande kaarten naar de juiste volgorde
    });
    $('#leeg').hidden = lijst.length > 0 || ui.weergave === 'logboek';
  }

  // ───────────────────────── tabel ─────────────────────────
  function renderTabel() {
    const lijst = gefilterd();
    const leveringen = [...new Set(lijst.map((p) => p.levering))].sort((a, b) => a - b);
    const rij = (p) => {
      const v = voorraad(p);
      const m = marge(p);
      return `<tr data-id="${esc(p.id)}" tabindex="0">
        <td><div class="t-naam">${esc(p.lijstnaam)}</div><div class="t-sub">${esc(p.naam)}</div></td>
        <td class="num">${p.inkoopAantal} <small>${p.eenheid === 'doos' ? (p.inkoopAantal === 1 ? 'doos' : 'dozen') : 'st'}</small></td>
        <td class="num">${fmtEuro(p.inkoopPrijs)}</td>
        <td class="num">${fmtEuro(inkoopTotaal(p))}</td>
        <td class="num">${fmtEuro(inkoopTotaal(p) * BTW)}</td>
        <td class="num">${p.winkelprijs != null ? fmtEuro(p.winkelprijs) : '<span class="let-op">?</span>'}</td>
        <td class="num">${p.perEenheid ?? '<span class="let-op">?</span>'}</td>
        <td class="num">${fmtEuro(kostprijs(p))}</td>
        <td class="num ${m != null && m < 0 ? 'neg' : ''}">${fmtEuro(m)}</td>
        <td class="num"><span class="stip status-${status(p)}"></span>${v ?? '?'}</td>
        <td class="num">${verkocht(p) || ''}</td>
        <td class="num">${omzet(p) ? fmtEuro(omzet(p)) : ''}</td>
      </tr>`;
    };
    const totaal = (ps, label, cls) => {
      const ink = ps.reduce((s, p) => s + inkoopTotaal(p), 0);
      const oz = ps.reduce((s, p) => s + omzet(p), 0);
      const vk = ps.reduce((s, p) => s + verkocht(p), 0);
      const vr = ps.reduce((s, p) => s + (voorraad(p) || 0), 0);
      return `<tr class="${cls}"><td>${label}</td><td colspan="2"></td>
        <td class="num">${fmtEuro(ink)}</td><td class="num">${fmtEuro(ink * BTW)}</td><td colspan="4"></td>
        <td class="num">${vr}</td><td class="num">${vk || ''}</td><td class="num">${oz ? fmtEuro(oz) : ''}</td></tr>`;
    };
    const kop = `<thead><tr>
      <th>Naam</th><th class="num">Aantal</th><th class="num">Inkoop</th><th class="num">Totaal inkoop</th>
      <th class="num">Incl. btw</th><th class="num">Winkelprijs p/st</th><th class="num">Stuks/doos</th><th class="num">Kostprijs p/st</th>
      <th class="num">Marge p/st</th><th class="num">Voorraad</th><th class="num">Verkocht</th><th class="num">Omzet</th></tr></thead>`;

    const body = leveringen.map((l) => {
      const ps = lijst.filter((p) => p.levering === l);
      return `<tbody><tr class="groep"><td colspan="12">Levering ${esc(l)}</td></tr>${ps.map(rij).join('')}${totaal(ps, 'Subtotaal', 'subtotaal')}</tbody>`;
    }).join('');

    $('#tabel').innerHTML = lijst.length ? `
      <div class="tabel-scroll"><table class="tabel">${kop}${body}<tfoot>${totaal(lijst, 'Totaal', 'totaal')}</tfoot></table></div>
      <p class="tabel-noot">Kostprijs per stuk = inkoop incl. btw ÷ stuks per doos. Marge = winkelprijs − kostprijs. Klik op een rij voor details.</p>` : '';
    $('#leeg').hidden = lijst.length > 0;
  }

  // ───────────────────────── logboek ─────────────────────────
  function mutatieRegel(m, metProduct = true) {
    const p = product(m.productId);
    const bedrag = m.type === 'verkoop' && m.prijs != null ? fmtEuro(-m.aantal * m.prijs) : '';
    return `<li class="mutatie mutatie-${m.type}">
      <span class="mutatie-type">${MUTATIE_TYPES[m.type] || m.type}</span>
      <span class="mutatie-wat">
        ${metProduct ? `<strong>${esc(p ? p.naam : 'verwijderd product')}</strong>` : ''}
        <span class="mutatie-aantal">${m.aantal > 0 ? '+' : ''}${m.aantal} st</span>
        ${m.type === 'verkoop' && m.prijs != null ? `<span class="mutatie-prijs">à ${fmtEuro(m.prijs)}</span>` : ''}
        ${m.notitie ? `<span class="mutatie-notitie">${esc(m.notitie)}</span>` : ''}
      </span>
      <span class="mutatie-bedrag">${bedrag}</span>
      <time datetime="${esc(m.datum)}">${datumFmt.format(new Date(m.datum))}</time>
      <button class="knop knop-klein knop-stil" type="button" data-ongedaan="${esc(m.id)}" title="Ongedaan maken">↶</button>
    </li>`;
  }

  function renderLogboek() {
    const lijst = state.mutaties.slice().reverse();
    const vk = state.mutaties.filter((m) => m.type === 'verkoop');
    const omzetTot = vk.reduce((s, m) => s + -m.aantal * (m.prijs || 0), 0);
    $('#logboek').innerHTML = `
      <div class="logboek-kop">
        <h2>Logboek</h2>
        <span>${vk.length} verkopen · ${vk.reduce((s, m) => s - m.aantal, 0)} stuks · ${fmtEuro(omzetTot)} omzet</span>
      </div>
      ${lijst.length ? `<ul class="mutaties">${lijst.map((m) => mutatieRegel(m)).join('')}</ul>`
        : '<p class="leeg-tekst">Nog geen mutaties. Registreer een verkoop via een productkaart of de details.</p>'}`;
  }

  // ───────────────────────── detail ─────────────────────────
  let detailScene = null;

  function videoSpeler(p, idx = 0) {
    if (!p.videos.length) {
      return `
        <div class="video-leeg">
          <p>Nog geen video gekoppeld.</p>
          <a class="knop knop-glans" href="https://www.youtube.com/results?search_query=${encodeURIComponent(p.zoekterm || p.naam + ' vuurwerk')}" target="_blank" rel="noopener">Zoek op YouTube ↗</a>
        </div>`;
    }
    const v = p.videos[Math.min(idx, p.videos.length - 1)];
    const logo = '<svg viewBox="0 0 68 48" aria-hidden="true"><path d="M66.5 7.7a8.6 8.6 0 0 0-6-6C55.2 0 34 0 34 0S12.8 0 7.5 1.6a8.6 8.6 0 0 0-6 6.1C0 13 0 24 0 24s0 11 1.5 16.3a8.6 8.6 0 0 0 6 6C12.8 48 34 48 34 48s21.2 0 26.5-1.6a8.6 8.6 0 0 0 6-6C68 35 68 24 68 24s0-11-1.5-16.3z" fill="#f00"/><path d="M45 24 27 14v20z" fill="#fff"/></svg>';
    // In Claude mag een pagina geen YouTube-speler of -plaatjes laden: de video opent dan op YouTube zelf.
    const speler = IN_CLAUDE
      ? `<a class="video-speler zonder-thumb" href="${esc(watchUrl(v.id))}" target="_blank" rel="noopener" aria-label="Bekijk op YouTube: ${esc(v.titel)}">
          <span class="video-vonken" aria-hidden="true"></span>
          <span class="video-play">${logo}</span>
          <span class="video-extern">Opent YouTube ↗</span>
          <span class="video-titel">${esc(v.titel)}</span>
        </a>`
      : `<div class="video-speler" data-video="${esc(v.id)}" data-titel="${esc(v.titel)}">
          <img class="video-thumb" src="https://i.ytimg.com/vi/${esc(v.id)}/hqdefault.jpg" alt="" loading="lazy">
          <button class="video-play" type="button" aria-label="Speel video: ${esc(v.titel)}">${logo}</button>
          <span class="video-titel">${esc(v.titel)}</span>
        </div>`;
    return `
      ${speler}
      ${p.videos.length > 1 ? `<div class="video-tabs">${p.videos.map((x, i) => `<button type="button" class="chip" data-video-idx="${i}" aria-pressed="${i === idx}">Video ${i + 1}</button>`).join('')}</div>` : ''}
      <div class="video-links">
        ${IN_CLAUDE ? '' : `<a href="${esc(watchUrl(v.id))}" target="_blank" rel="noopener">Open op YouTube ↗</a>`}
        <a href="https://www.youtube.com/results?search_query=${encodeURIComponent(p.zoekterm || p.naam + ' vuurwerk')}" target="_blank" rel="noopener">Meer video’s zoeken ↗</a>
        <button type="button" class="link-knop" data-video-weg="${esc(v.id)}">Ontkoppel deze video</button>
      </div>`;
  }

  function renderVideoSectie(p, idx = 0) {
    const el = $('#detail-video');
    if (!el) return;
    el.innerHTML = `
      ${videoSpeler(p, idx)}
      <form class="video-form" data-actie="video-koppel">
        <input type="url" placeholder="Plak een YouTube-link om te koppelen" aria-label="YouTube-link" required>
        <button class="knop knop-klein" type="submit">Koppel</button>
      </form>`;
  }

  function youtubeId(invoer) {
    const s = String(invoer || '').trim();
    if (/^[\w-]{11}$/.test(s)) return s;
    try {
      const u = new URL(s);
      let id = null;
      if (/(^|\.)youtu\.be$/.test(u.hostname)) id = u.pathname.slice(1, 12);
      else if (u.searchParams.get('v')) id = u.searchParams.get('v').slice(0, 11);
      else {
        const m = u.pathname.match(/\/(?:embed|shorts|live|v)\/([\w-]{11})/);
        if (m) id = m[1];
      }
      return id && /^[\w-]{11}$/.test(id) ? id : null;
    } catch (e) {
      return null;
    }
  }

  function speelVideo(speler) {
    const id = speler.dataset.video;
    const titel = speler.dataset.titel || 'YouTube-video';
    if (location.protocol === 'file:') {
      window.open('https://www.youtube.com/watch?v=' + id, '_blank', 'noopener');
      toast('Video geopend op YouTube. Start de app via start.bat (of python server.py) om video’s in de app zelf af te spelen.');
      return;
    }
    speler.classList.add('speelt');
    speler.innerHTML = `<iframe src="https://www.youtube-nocookie.com/embed/${encodeURIComponent(id)}?autoplay=1&rel=0&modestbranding=1"
      title="${esc(titel)}" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
      referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>`;
  }

  function openDetail(id) {
    const p = product(id);
    if (!p) return;
    ui.detailId = id;
    const dlg = $('#detail');
    const [a1, a2, a3] = accent(p);
    const chips = [
      `<span class="chip chip-vast">${esc(CATEGORIEEN[p.categorie])}</span>`,
      p.type && p.type !== CATEGORIEEN[p.categorie] ? `<span class="chip chip-vast">${esc(p.type)}</span>` : '',
      `<span class="chip chip-vast">Levering ${esc(p.levering)}</span>`,
    ].join('');
    const specs = specRegels(p).map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('');

    $('#detail-inhoud').innerHTML = `
      <div class="detail" style="--accent:${esc(a1)};--accent2:${esc(a2)};--accent3:${esc(a3)}">
        <div class="detail-held">
          <canvas class="detail-lucht" aria-hidden="true"></canvas>
          <div class="detail-held-tekst">
            <div class="detail-merk">${esc(p.merk)}${p.artikel ? ` · art. ${esc(p.artikel)}` : ''}</div>
            <h2 id="detail-titel">${esc(p.naam)}</h2>
            <div class="detail-chips">${chips}</div>
          </div>
          <button class="sluit" type="button" data-actie="sluit" aria-label="Sluiten">✕</button>
        </div>
        <div class="detail-grid">
          <div class="detail-links">
            <section class="paneel">
              <h3>Productvideo</h3>
              <div id="detail-video"></div>
            </section>
            <section class="paneel">
              <h3>Over dit vuurwerk</h3>
              ${p.opmerking ? `<p class="melding">${esc(p.opmerking)}</p>` : ''}
              ${p.omschrijving ? `<p class="omschrijving">${esc(p.omschrijving)}</p>` : ''}
              ${specs ? `<dl class="specs">${specs}</dl>` : ''}
              ${p.effecten.length ? `<div class="tag-rij"><span class="tag-kop">Effecten</span>${p.effecten.map((e) => `<span class="tag">${esc(e)}</span>`).join('')}</div>` : ''}
              ${p.kleuren.length ? `<div class="tag-rij"><span class="tag-kop">Kleuren</span>${p.kleuren.map((e) => `<span class="tag">${esc(e)}</span>`).join('')}</div>` : ''}
              <div class="palet" title="Kleuren van de animatie">${p.show.kleuren.map((c) => `<i style="background:${esc(c)}"></i>`).join('')}</div>
              ${p.richtprijs ? `<p class="richtprijs">Prijs bij webshops: <strong>${esc(p.richtprijs)}</strong></p>` : ''}
              ${p.bron ? `<p class="bron"><a href="${esc(p.bron)}" target="_blank" rel="noopener">Productinfo bekijken ↗</a></p>` : ''}
            </section>
          </div>
          <div class="detail-rechts" id="detail-dyn"></div>
        </div>
      </div>`;

    renderVideoSectie(p, 0);
    renderDetailDyn();
    if (!dlg.open) dlg.showModal();
    if (detailScene) detailScene.vernietig();
    detailScene = window.VuurwerkKunst.maak($('.detail-lucht', dlg), p.show, { groot: true });
    $('.sluit', dlg).focus({ preventScroll: true });
  }

  function renderDetailDyn() {
    const p = product(ui.detailId);
    const el = $('#detail-dyn');
    if (!p || !el) return;
    const v = voorraad(p);
    const st = status(p);
    const k = kostprijs(p);
    const m = marge(p);
    const geschiedenis = mutatiesVan(p).slice().reverse();
    const tab = ui.detailTab;

    const voorraadBlok = v == null ? `
      <div class="groot-getal onbekend"><strong>?</strong><span>${p.inkoopAantal} ${p.inkoopAantal === 1 ? 'doos' : 'dozen'}, inhoud onbekend</span></div>
      <form class="rij-form" data-actie="per-doos">
        <label>Hoeveel stuks zitten er in één doos?
          <input type="number" min="1" step="1" inputmode="numeric" required placeholder="bijv. 12">
        </label>
        <button class="knop knop-glans" type="submit">Opslaan</button>
      </form>` : `
      <div class="groot-getal status-${st}"><strong>${v}</strong><span>stuks op voorraad · ${STATUS_LABEL[st]}</span></div>
      <div class="tabs" role="tablist">
        ${['verkoop', 'inkoop', 'correctie'].map((t) => `<button type="button" role="tab" data-tab="${t}" aria-selected="${tab === t}">${{ verkoop: 'Verkoop', inkoop: 'Bijboeken', correctie: 'Tellen' }[t]}</button>`).join('')}
      </div>
      <form class="rij-form" data-actie="verkoop" ${tab === 'verkoop' ? '' : 'hidden'}>
        <label>Aantal<input name="aantal" type="number" min="1" max="${Math.max(1, v)}" step="1" value="1" required></label>
        <label>Prijs p/st<input name="prijs" type="text" inputmode="decimal" value="${p.winkelprijs != null ? p.winkelprijs.toFixed(2).replace('.', ',') : ''}" placeholder="€" required></label>
        <label class="breed">Notitie<input name="notitie" type="text" placeholder="optioneel, bijv. naam koper"></label>
        <button class="knop knop-verkoop" type="submit" ${v <= 0 ? 'disabled' : ''}>Verkoop registreren</button>
      </form>
      <form class="rij-form" data-actie="inkoop" ${tab === 'inkoop' ? '' : 'hidden'}>
        <label>Aantal stuks erbij<input name="aantal" type="number" min="1" step="1" value="1" required></label>
        <label class="breed">Notitie<input name="notitie" type="text" placeholder="optioneel"></label>
        <button class="knop knop-glans" type="submit">Bijboeken</button>
      </form>
      <form class="rij-form" data-actie="correctie" ${tab === 'correctie' ? '' : 'hidden'}>
        <label>Geteld aantal<input name="geteld" type="number" min="0" step="1" value="${v}" required></label>
        <label class="breed">Notitie<input name="notitie" type="text" placeholder="optioneel, bijv. 1 beschadigd"></label>
        <button class="knop" type="submit">Voorraad corrigeren</button>
      </form>`;

    el.innerHTML = `
      <section class="paneel voorraad-paneel">
        <h3>Voorraad</h3>
        ${voorraadBlok}
        <div class="mini-stats">
          <div><span>Verkocht</span><strong>${verkocht(p)}</strong></div>
          <div><span>Omzet</span><strong>${fmtEuro(omzet(p))}</strong></div>
          <div><span>Winst</span><strong>${k != null ? fmtEuro(omzet(p) - verkocht(p) * k) : '—'}</strong></div>
        </div>
      </section>

      <section class="paneel">
        <h3>Prijzen</h3>
        <dl class="prijzen">
          <div><dt>Inkoop per ${p.eenheid === 'doos' ? 'doos' : 'stuk'}</dt><dd>${fmtEuro(p.inkoopPrijs)} <small>excl. btw</small></dd></div>
          <div><dt>Totaal inkoop (${p.inkoopAantal} ${p.eenheid === 'doos' ? (p.inkoopAantal === 1 ? 'doos' : 'dozen') : 'st'})</dt><dd>${fmtEuro(inkoopTotaal(p))} <small>· incl. btw ${fmtEuro(inkoopTotaal(p) * BTW)}</small></dd></div>
          <div><dt>Kostprijs per stuk</dt><dd>${fmtEuro(k)} <small>incl. btw</small></dd></div>
          <div><dt>Winkelprijs per stuk</dt><dd>${p.winkelprijs != null ? fmtEuro(p.winkelprijs) : '<span class="let-op">nog invullen</span>'}</dd></div>
          <div class="nadruk"><dt>Marge per stuk</dt><dd class="${m != null && m < 0 ? 'neg' : 'pos'}">${fmtEuro(m)}${m != null && p.winkelprijs ? ` <small>(${Math.round((m / p.winkelprijs) * 100)}%)</small>` : ''}</dd></div>
        </dl>
      </section>

      <section class="paneel">
        <h3>Instellingen</h3>
        <form class="instellingen" data-actie="instellingen">
          <label>Winkelprijs p/st<input name="winkelprijs" type="text" inputmode="decimal" value="${p.winkelprijs != null ? p.winkelprijs.toFixed(2).replace('.', ',') : ''}" placeholder="€"></label>
          ${p.eenheid === 'doos' ? `<label>Stuks per doos<input name="perEenheid" type="number" min="1" step="1" value="${p.perEenheid ?? ''}"></label>` : ''}
          <label>Melding bij ≤<input name="minVoorraad" type="number" min="0" step="1" value="${p.minVoorraad}"></label>
          <button class="knop knop-klein" type="submit">Opslaan</button>
        </form>
      </section>

      <section class="paneel">
        <h3>Geschiedenis</h3>
        ${geschiedenis.length ? `<ul class="mutaties compact">${geschiedenis.map((x) => mutatieRegel(x, false)).join('')}</ul>` : '<p class="leeg-tekst">Nog geen mutaties voor dit product.</p>'}
      </section>

      <div class="knoppen-rij">
        <button class="knop" type="button" data-actie="bewerk">Product bewerken</button>
        <button class="knop knop-gevaar-stil" type="button" data-actie="verwijder">Verwijderen</button>
      </div>`;
  }

  function sluitDetail() {
    const dlg = $('#detail');
    if (dlg.open) dlg.close();
  }

  // ───────────────────────── formulier ─────────────────────────
  function openFormulier(p) {
    const nieuw = !p;
    const d = p || normaliseer({
      naam: '', lijstnaam: '', merk: '', artikel: '', categorie: 'compound', type: '', levering: 2,
      inkoopAantal: 1, eenheid: 'st', perEenheid: 1, inkoopPrijs: null, winkelprijs: null, specs: {},
      effecten: [], videos: [], show: { stijl: 'fan', kleuren: ['#ffc94d', '#ff4d6d', '#4cc9f0'], effecten: ['peony', 'crackling'], tempo: 4 },
    });
    if (nieuw) {
      d.naam = '';
      d.lijstnaam = '';
    }
    const kleuren = d.show.kleuren.slice(0, 7);
    while (kleuren.length < 3) kleuren.push('#ffffff');
    const optie = (obj, sel) => Object.entries(obj).map(([k, v]) => `<option value="${k}" ${k === sel ? 'selected' : ''}>${v}</option>`).join('');
    const num = (v) => (v == null ? '' : Number(v).toFixed(2).replace('.', ','));

    $('#product-form').innerHTML = `
      <div class="form-kop">
        <h2 id="formulier-titel">${nieuw ? 'Nieuw product' : 'Product bewerken'}</h2>
        <button class="sluit" type="button" data-actie="annuleer" aria-label="Sluiten">✕</button>
      </div>
      <div class="form-grid">
        <fieldset>
          <legend>Product</legend>
          <label class="breed">Productnaam *<input name="naam" required value="${esc(d.naam)}"></label>
          <label>Naam in inkooplijst<input name="lijstnaam" value="${esc(d.lijstnaam === d.naam ? '' : d.lijstnaam)}" placeholder="zelfde als productnaam"></label>
          <label>Merk / collectie<input name="merk" value="${esc(d.merk)}"></label>
          <label>Artikelnummer<input name="artikel" value="${esc(d.artikel)}"></label>
          <label>Categorie<select name="categorie">${optie(CATEGORIEEN, d.categorie)}</select></label>
          <label>Type<input name="type" value="${esc(d.type)}" placeholder="bijv. Compound, Fontein"></label>
          <label class="breed">Omschrijving<textarea name="omschrijving" rows="2">${esc(d.omschrijving)}</textarea></label>
        </fieldset>
        <fieldset>
          <legend>Inkoop & verkoop</legend>
          <label>Levering<input name="levering" type="number" min="1" step="1" value="${esc(d.levering)}"></label>
          <label>Aantal ingekocht<input name="inkoopAantal" type="number" min="0" step="1" value="${d.inkoopAantal}"></label>
          <label>Soort<select name="eenheid"><option value="st" ${d.eenheid === 'st' ? 'selected' : ''}>stuks</option><option value="doos" ${d.eenheid === 'doos' ? 'selected' : ''}>dozen</option></select></label>
          <label>Stuks per doos<input name="perEenheid" type="number" min="1" step="1" value="${d.eenheid === 'doos' ? (d.perEenheid ?? '') : ''}" placeholder="alleen bij dozen"></label>
          <label>Inkoopprijs (excl. btw)<input name="inkoopPrijs" inputmode="decimal" value="${num(d.inkoopPrijs)}" placeholder="€ per stuk/doos"></label>
          <label>Winkelprijs per stuk<input name="winkelprijs" inputmode="decimal" value="${num(d.winkelprijs)}" placeholder="€"></label>
          <label class="breed">Prijs bij webshops (tekst)<input name="richtprijs" value="${esc(d.richtprijs)}" placeholder="bijv. € 99,00 advies"></label>
        </fieldset>
        <fieldset>
          <legend>Specificaties</legend>
          <label>Schoten<input name="schoten" value="${esc(d.specs.schoten)}"></label>
          <label>Kruitgewicht (g)<input name="kruit" value="${esc(d.specs.kruit)}"></label>
          <label>Kaliber (mm)<input name="kaliber" value="${esc(d.specs.kaliber)}"></label>
          <label>Brandduur (s)<input name="duur" value="${esc(d.specs.duur)}"></label>
          <label class="breed">Effecten (komma-gescheiden)<input name="effecten" value="${esc(d.effecten.join(', '))}"></label>
        </fieldset>
        <fieldset>
          <legend>Weergave & video</legend>
          <label>Animatiestijl<select name="stijl">${optie(STIJLEN, d.show.stijl)}</select></label>
          <label>Tempo (schoten/s)<input name="tempo" type="number" min="0.5" max="12" step="0.5" value="${d.show.tempo || 3}"></label>
          <div class="breed kleur-rij"><span>Kleuren</span>${kleuren.map((c, i) => `<input type="color" name="kleur${i}" value="${esc(/^#[0-9a-f]{6}$/i.test(c) ? c : '#ffffff')}" aria-label="Kleur ${i + 1}">`).join('')}</div>
          <div class="breed effect-keuze"><span>Effecten in animatie</span>${Object.entries(EFFECTEN).map(([k, v]) => `<label class="vink"><input type="checkbox" name="fx" value="${k}" ${d.show.effecten.includes(k) ? 'checked' : ''}>${v}</label>`).join('')}</div>
          <label class="breed">YouTube-links (één per regel)<textarea name="videos" rows="3" placeholder="https://www.youtube.com/watch?v=…">${esc(d.videos.map((v) => 'https://www.youtube.com/watch?v=' + v.id).join('\n'))}</textarea></label>
        </fieldset>
      </div>
      <div class="knoppen-rij">
        <button class="knop" type="button" data-actie="annuleer">Annuleren</button>
        <button class="knop knop-glans" type="submit">${nieuw ? 'Toevoegen' : 'Opslaan'}</button>
      </div>`;

    const form = $('#product-form');
    form.dataset.id = nieuw ? '' : d.id;
    $('#formulier').showModal();
    form.elements.naam.focus();
  }

  function bewaarFormulier(form) {
    const f = form.elements;
    const naam = f.naam.value.trim();
    if (!naam) {
      f.naam.focus();
      toast('Geef het product een naam.', 'fout');
      return;
    }
    const bestaand = form.dataset.id ? product(form.dataset.id) : null;
    const p = bestaand || { id: slug(naam) + '-' + uid().slice(-4), videos: [], show: {} };
    const eenheid = f.eenheid.value;
    const perEenheid = eenheid === 'doos' ? (leesGetal(f.perEenheid.value) ? Math.round(leesGetal(f.perEenheid.value)) : null) : 1;

    const oudeVideos = new Map((p.videos || []).map((v) => [v.id, v]));
    const videoRegels = f.videos.value.split(/\n+/).map((s) => s.trim()).filter(Boolean);
    const videos = [];
    for (const r of videoRegels) {
      const id = youtubeId(r);
      if (!id) {
        toast('Geen geldige YouTube-link: ' + r, 'fout');
        return;
      }
      if (!videos.some((v) => v.id === id)) videos.push(oudeVideos.get(id) || { id, titel: 'YouTube-video' });
    }
    const kleuren = $$('input[type=color]', form).map((i) => i.value);
    const fx = $$('input[name=fx]:checked', form).map((i) => i.value);

    Object.assign(p, {
      naam,
      lijstnaam: f.lijstnaam.value.trim() || naam,
      merk: f.merk.value.trim(),
      artikel: f.artikel.value.trim(),
      categorie: f.categorie.value,
      type: f.type.value.trim(),
      omschrijving: f.omschrijving.value.trim(),
      levering: Math.max(1, Math.round(leesGetal(f.levering.value) || 1)),
      inkoopAantal: Math.max(0, Math.round(leesGetal(f.inkoopAantal.value) || 0)),
      eenheid,
      perEenheid,
      inkoopPrijs: leesGetal(f.inkoopPrijs.value),
      winkelprijs: leesGetal(f.winkelprijs.value),
      richtprijs: f.richtprijs.value.trim(),
      specs: Object.assign({}, p.specs, {
        schoten: f.schoten.value.trim(), kruit: f.kruit.value.trim(), kaliber: f.kaliber.value.trim(), duur: f.duur.value.trim(),
      }),
      effecten: f.effecten.value.split(',').map((s) => s.trim()).filter(Boolean),
      videos,
      show: Object.assign({}, p.show, {
        stijl: f.stijl.value,
        tempo: leesGetal(f.tempo.value) || 3,
        kleuren,
        effecten: fx.length ? fx : ['peony'],
      }),
    });
    normaliseer(p);
    if (bestaand && voorraad(p) != null && voorraad(p) < 0) {
      toast('Let op: met deze aantallen is de voorraad negatief. Controleer aantal en stuks per doos.', 'fout');
    }
    if (!bestaand) state.producten.push(p);
    $('#formulier').close();
    bewaarEnToon();
    toast(bestaand ? 'Product bijgewerkt.' : `${p.naam} toegevoegd.`, 'ok');
    if (bestaand && $('#detail').open) openDetail(p.id);
  }

  // ───────────────────────── showmodus ─────────────────────────
  const show = { scene: null, lijst: [], idx: 0, timer: 0, pauze: false };

  function toonShowProduct() {
    const p = show.lijst[show.idx];
    if (!p) return;
    show.scene.zetShow(p.show);
    $('#show-merk').textContent = p.merk + (p.artikel ? ' · art. ' + p.artikel : '');
    $('#show-naam').textContent = p.naam;
    const v = voorraad(p);
    $('#show-sub').textContent = [specKort(p), p.winkelprijs != null ? fmtEuro(p.winkelprijs) : null, v != null ? v + ' op voorraad' : null].filter(Boolean).join('  ·  ');
    const info = $('.show-info');
    info.classList.remove('in');
    void info.offsetWidth; // herstart animatie
    info.classList.add('in');
    $('#show').style.setProperty('--accent', accent(p)[0]);
  }
  function showVolgende(stap = 1) {
    show.idx = (show.idx + stap + show.lijst.length) % show.lijst.length;
    toonShowProduct();
    planShow();
  }
  function planShow() {
    clearTimeout(show.timer);
    if (!show.pauze) show.timer = setTimeout(() => showVolgende(1), 8000);
  }
  function startShow() {
    show.lijst = gefilterd();
    if (!show.lijst.length) show.lijst = state.producten.slice();
    if (!show.lijst.length) return;
    show.idx = 0;
    show.pauze = false;
    $('#show-pauze').textContent = 'Pauze';
    const dlg = $('#show');
    dlg.showModal();
    show.scene = window.VuurwerkKunst.maak($('.show-lucht', dlg), show.lijst[0].show, { groot: true });
    toonShowProduct();
    planShow();
  }
  function stopShow() {
    clearTimeout(show.timer);
    if (show.scene) show.scene.vernietig();
    show.scene = null;
  }

  // ───────────────────────── export / import ─────────────────────────
  let claudeDownloads = null; // in Claude: bestanden aanbieden via de downloads-functie

  async function download(naam, inhoud, type) {
    if (IN_CLAUDE) {
      if (!claudeDownloads) {
        toast('Downloaden kan hier niet. Open de pagina in een browser op een computer.', 'fout');
        return;
      }
      try {
        await claudeDownloads.save({ filename: naam, data: inhoud });
        toast('Bestand opgeslagen.', 'ok');
      } catch (e) {
        const code = e && e.code;
        if (code === 'declined') return;
        if (code === 'host_unavailable') toast('Deze app kan geen bestanden opslaan. Open de pagina in een browser of op een computer.', 'fout');
        else if (code === 'rate_limited') toast('Er staat al een download klaar. Probeer het zo nog eens.', 'fout');
        else toast('Downloaden is niet gelukt.', 'fout');
      }
      return;
    }
    const blob = new Blob([inhoud], { type });
    const url = URL.createObjectURL(blob);
    const a = Object.assign(document.createElement('a'), { href: url, download: naam });
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  const datumStempel = () => new Date().toISOString().slice(0, 10);

  function exporteerCsv() {
    const n = (v) => (v == null || Number.isNaN(v) ? '' : String(Math.round(v * 100) / 100).replace('.', ','));
    const cel = (v) => {
      const s = String(v ?? '');
      return /[;"\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
    };
    const kop = ['Naam', 'Productnaam', 'Merk', 'Artikel', 'Categorie', 'Levering', 'Aantal', 'Soort', 'Stuks per doos', 'Inkoop', 'Totaal inkoop', 'Incl. btw',
      'Winkelprijs per stuk', 'Kostprijs per stuk', 'Marge per stuk', 'Voorraad', 'Verkocht', 'Omzet', 'Video'];
    const rijen = state.producten.map((p) => [
      p.lijstnaam, p.naam, p.merk, p.artikel, CATEGORIEEN[p.categorie], p.levering, p.inkoopAantal, p.eenheid === 'doos' ? 'dozen' : 'st',
      p.perEenheid ?? '', n(p.inkoopPrijs), n(inkoopTotaal(p)), n(inkoopTotaal(p) * BTW), n(p.winkelprijs), n(kostprijs(p)), n(marge(p)),
      voorraad(p) ?? '', verkocht(p), n(omzet(p)), p.videos[0] ? 'https://www.youtube.com/watch?v=' + p.videos[0].id : '',
    ]);
    const csv = '﻿' + [kop, ...rijen].map((r) => r.map(cel).join(';')).join('\r\n');
    download(`vuurwerk-voorraad-${datumStempel()}.csv`, csv, 'text/csv;charset=utf-8');
  }

  function exporteerBackup() {
    download(`vuurwerk-voorraad-backup-${datumStempel()}.json`, JSON.stringify(state, null, 2), 'application/json');
  }

  function importeer(bestand) {
    const lezer = new FileReader();
    lezer.onload = async () => {
      let data;
      try {
        data = JSON.parse(lezer.result);
      } catch (e) {
        toast('Dit bestand is geen geldige JSON-back-up.', 'fout');
        return;
      }
      if (!geldigeState(data)) {
        toast('Deze back-up bevat geen productlijst.', 'fout');
        return;
      }
      const ok = await bevestig('Back-up terugzetten?', `De huidige voorraad wordt vervangen door de back-up met ${data.producten.length} producten en ${(data.mutaties || []).length} mutaties.`, 'Terugzetten');
      if (!ok) return;
      data.producten.forEach(normaliseer);
      data.mutaties = Array.isArray(data.mutaties) ? data.mutaties : [];
      state = data;
      bewaarEnToon();
      toast('Back-up teruggezet.', 'ok');
    };
    lezer.readAsText(bestand);
  }

  async function herstelStart() {
    const ok = await bevestig('Startvoorraad herstellen?', 'Alle verkopen, correcties en wijzigingen worden gewist en de voorraad gaat terug naar de inkooplijst. Download eventueel eerst een back-up.', 'Herstellen');
    if (!ok) return;
    state = startState();
    bewaarEnToon();
    toast('Startvoorraad hersteld.', 'ok');
  }

  // ───────────────────────── meldingen ─────────────────────────
  function toast(tekst, soort = '', actie) {
    const el = document.createElement('div');
    el.className = 'toast ' + (soort ? 'toast-' + soort : '');
    el.innerHTML = `<span>${esc(tekst)}</span>`;
    if (actie) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'knop knop-klein';
      b.textContent = actie.label;
      b.addEventListener('click', () => {
        actie.fn();
        el.remove();
      });
      el.appendChild(b);
    }
    $('#toasts').appendChild(el);
    setTimeout(() => el.classList.add('weg'), actie ? 6500 : 4200);
    setTimeout(() => el.remove(), actie ? 7000 : 4700);
  }

  function bevestig(titel, tekst, jaLabel = 'Ja') {
    const dlg = $('#bevestig');
    $('#bevestig-titel').textContent = titel;
    $('#bevestig-tekst').textContent = tekst;
    $('#bevestig-ja').textContent = jaLabel;
    dlg.returnValue = '';
    dlg.showModal();
    return new Promise((klaar) => dlg.addEventListener('close', () => klaar(dlg.returnValue === 'ja'), { once: true }));
  }

  // ───────────────────────── renderen ─────────────────────────
  function renderAlles() {
    renderKpis();
    renderChips();
    $('#showroom').hidden = ui.weergave !== 'showroom';
    $('#tabel').hidden = ui.weergave !== 'tabel';
    $('#logboek').hidden = ui.weergave !== 'logboek';
    if (ui.weergave === 'showroom') renderShowroom();
    else if (ui.weergave === 'tabel') renderTabel();
    else {
      renderLogboek();
      $('#leeg').hidden = true;
    }
    if ($('#detail').open) {
      if (product(ui.detailId)) renderDetailDyn();
      else sluitDetail();
    }
    $$('.weergave [data-weergave]').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.weergave === ui.weergave)));
  }

  // ───────────────────────── events ─────────────────────────
  function koppelEvents() {
    $('#zoek').addEventListener('input', (e) => {
      ui.zoek = e.target.value;
      renderAlles();
    });
    $('#filter-categorie').addEventListener('click', (e) => {
      const b = e.target.closest('[data-categorie]');
      if (!b) return;
      ui.categorie = b.dataset.categorie;
      renderAlles();
    });
    $('#filter-levering').addEventListener('change', (e) => {
      ui.levering = e.target.value;
      renderAlles();
    });
    $('#sorteer').addEventListener('change', (e) => {
      ui.sorteer = e.target.value;
      renderAlles();
    });
    $('#filter-aandacht').addEventListener('change', (e) => {
      ui.aandacht = e.target.checked;
      renderAlles();
    });
    $('.weergave').addEventListener('click', (e) => {
      const b = e.target.closest('[data-weergave]');
      if (!b) return;
      ui.weergave = b.dataset.weergave;
      renderAlles();
    });

    // kaarten
    const raster = $('#showroom');
    raster.addEventListener('click', (e) => {
      const kaart = e.target.closest('.kaart');
      if (!kaart) return;
      const p = product(kaart.dataset.id);
      if (!p) return;
      const knop = e.target.closest('[data-actie]');
      if (knop && knop.tagName === 'BUTTON') {
        e.stopPropagation();
        if (knop.dataset.actie === 'verkoop') verkoop(p, 1);
        else if (knop.dataset.actie === 'plus') {
          const m = muteer(p, 'inkoop', 1);
          if (m) toast(`1 stuk ${p.naam} bijgeboekt.`, 'ok', { label: 'Ongedaan maken', fn: () => maakOngedaan(m.id) });
        } else if (knop.dataset.actie === 'open') openDetail(p.id);
        return;
      }
      if (e.target.closest('form, input, button, a')) return;
      openDetail(p.id);
    });
    raster.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && e.target.classList.contains('kaart')) openDetail(e.target.dataset.id);
    });
    raster.addEventListener('submit', (e) => {
      e.preventDefault();
      const kaart = e.target.closest('.kaart');
      const p = kaart && product(kaart.dataset.id);
      if (p && e.target.dataset.actie === 'per-doos') zetPerEenheid(p, leesGetal($('input', e.target).value));
    });

    // tabel & logboek
    $('#tabel').addEventListener('click', (e) => {
      const tr = e.target.closest('tr[data-id]');
      if (tr) openDetail(tr.dataset.id);
    });
    $('#tabel').addEventListener('keydown', (e) => {
      const tr = e.target.closest('tr[data-id]');
      if (tr && e.key === 'Enter') openDetail(tr.dataset.id);
    });
    document.addEventListener('click', (e) => {
      const b = e.target.closest('[data-ongedaan]');
      if (b) maakOngedaan(b.dataset.ongedaan);
    });

    // detail
    const detail = $('#detail');
    detail.addEventListener('click', async (e) => {
      if (e.target === detail) return sluitDetail(); // klik op achtergrond
      const p = product(ui.detailId);
      if (!p) return;
      const actie = e.target.closest('[data-actie]');
      const tab = e.target.closest('[data-tab]');
      const vidIdx = e.target.closest('[data-video-idx]');
      const vidWeg = e.target.closest('[data-video-weg]');
      const play = !IN_CLAUDE && e.target.closest('.video-speler:not(.speelt)');

      if (tab) {
        ui.detailTab = tab.dataset.tab;
        renderDetailDyn();
      } else if (vidIdx) renderVideoSectie(p, Number(vidIdx.dataset.videoIdx));
      else if (vidWeg) {
        const ok = await bevestig('Video ontkoppelen?', 'De video wordt niet meer bij dit product getoond.', 'Ontkoppelen');
        if (!ok) return;
        p.videos = p.videos.filter((v) => v.id !== vidWeg.dataset.videoWeg);
        bewaarEnToon();
        renderVideoSectie(p, 0);
      } else if (play) speelVideo(play);
      else if (actie && actie.tagName === 'BUTTON') {
        const a = actie.dataset.actie;
        if (a === 'sluit') sluitDetail();
        else if (a === 'bewerk') openFormulier(p);
        else if (a === 'verwijder') {
          const ok = await bevestig(`${p.naam} verwijderen?`, 'Het product en de bijbehorende mutaties worden verwijderd.', 'Verwijderen');
          if (!ok) return;
          state.producten = state.producten.filter((x) => x.id !== p.id);
          state.mutaties = state.mutaties.filter((m) => m.productId !== p.id);
          sluitDetail();
          bewaarEnToon();
          toast(`${p.naam} verwijderd.`);
        }
      }
    });
    detail.addEventListener('submit', (e) => {
      e.preventDefault();
      const p = product(ui.detailId);
      if (!p) return;
      const form = e.target;
      const f = form.elements;
      switch (form.dataset.actie) {
        case 'per-doos':
          zetPerEenheid(p, leesGetal($('input', form).value));
          break;
        case 'verkoop': {
          const aantal = Math.round(leesGetal(f.aantal.value) || 0);
          const prijs = leesGetal(f.prijs.value);
          if (aantal < 1) return toast('Vul een aantal van minimaal 1 in.', 'fout');
          if (prijs == null || prijs < 0) return toast('Vul een geldige prijs in.', 'fout');
          verkoop(p, aantal, prijs, f.notitie.value.trim());
          break;
        }
        case 'inkoop': {
          const aantal = Math.round(leesGetal(f.aantal.value) || 0);
          if (aantal < 1) return toast('Vul een aantal van minimaal 1 in.', 'fout');
          if (muteer(p, 'inkoop', aantal, { notitie: f.notitie.value.trim() })) toast(`${aantal} stuks ${p.naam} bijgeboekt.`, 'ok');
          break;
        }
        case 'correctie': {
          const geteld = leesGetal(f.geteld.value);
          if (geteld == null || geteld < 0) return toast('Vul het getelde aantal in.', 'fout');
          const verschil = Math.round(geteld) - voorraad(p);
          if (!verschil) return toast('De voorraad klopt al.');
          if (muteer(p, 'correctie', verschil, { notitie: f.notitie.value.trim() })) toast(`Voorraad gecorrigeerd naar ${Math.round(geteld)} stuks.`, 'ok');
          break;
        }
        case 'video-koppel': {
          const id = youtubeId($('input', form).value);
          if (!id) return toast('Dat lijkt geen geldige YouTube-link.', 'fout');
          if (p.videos.some((v) => v.id === id)) return toast('Deze video is al gekoppeld.');
          p.videos.push({ id, titel: p.naam + ' – video ' + (p.videos.length + 1) });
          bewaarEnToon();
          renderVideoSectie(p, p.videos.length - 1);
          toast('Video gekoppeld.', 'ok');
          break;
        }
        case 'instellingen': {
          const wp = f.winkelprijs.value.trim() === '' ? null : leesGetal(f.winkelprijs.value);
          if (f.winkelprijs.value.trim() !== '' && (wp == null || wp < 0)) return toast('Ongeldige winkelprijs.', 'fout');
          const min = leesGetal(f.minVoorraad.value);
          const n = f.perEenheid && f.perEenheid.value.trim() !== '' ? Math.round(leesGetal(f.perEenheid.value) || 0) : p.perEenheid;
          if (n !== p.perEenheid) {
            // eerst stuks per doos (wordt gecontroleerd), daarna de rest
            if (!zetPerEenheid(p, n)) return;
          }
          p.winkelprijs = wp;
          p.minVoorraad = min == null || min < 0 ? 1 : Math.round(min);
          bewaarEnToon();
          toast('Instellingen opgeslagen.', 'ok');
          break;
        }
      }
    });
    detail.addEventListener('close', () => {
      if (detailScene) detailScene.vernietig();
      detailScene = null;
      ui.detailId = null;
      $('#detail-inhoud').innerHTML = ''; // stopt ook een spelende video
    });

    // formulier
    const fdlg = $('#formulier');
    $('#product-form').addEventListener('submit', (e) => {
      e.preventDefault();
      bewaarFormulier(e.target);
    });
    fdlg.addEventListener('click', (e) => {
      if (e.target === fdlg || e.target.closest('[data-actie="annuleer"]')) fdlg.close();
    });

    // kop
    $('#knop-nieuw').addEventListener('click', () => openFormulier(null));
    $('#knop-show').addEventListener('click', startShow);
    $('.menu-lijst').addEventListener('click', (e) => {
      const b = e.target.closest('[data-actie]');
      if (!b) return;
      $('.menu').open = false;
      ({
        csv: exporteerCsv,
        backup: exporteerBackup,
        import: () => $('#import-bestand').click(),
        reset: herstelStart,
      })[b.dataset.actie]();
    });
    document.addEventListener('click', (e) => {
      const menu = $('.menu');
      if (menu.open && !menu.contains(e.target)) menu.open = false;
    });
    $('#import-bestand').addEventListener('change', (e) => {
      if (e.target.files[0]) importeer(e.target.files[0]);
      e.target.value = '';
    });

    // showmodus
    const sdlg = $('#show');
    $('#show-volgende').addEventListener('click', () => showVolgende(1));
    $('#show-vorige').addEventListener('click', () => showVolgende(-1));
    $('#show-pauze').addEventListener('click', (e) => {
      show.pauze = !show.pauze;
      e.target.textContent = show.pauze ? 'Verder' : 'Pauze';
      planShow();
    });
    $('#show-sluit').addEventListener('click', () => sdlg.close());
    sdlg.addEventListener('close', stopShow);
    sdlg.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowRight') showVolgende(1);
      if (e.key === 'ArrowLeft') showVolgende(-1);
    });

    // video-thumbnails die niet laden (offline): nette achtergrond tonen
    document.addEventListener('error', (e) => {
      if (e.target instanceof HTMLImageElement && e.target.classList.contains('video-thumb')) {
        e.target.closest('.video-speler')?.classList.add('zonder-thumb');
        e.target.remove();
      }
    }, true);

    // openstaande wijziging nog wegschrijven bij sluiten
    window.addEventListener('pagehide', () => {
      if (Opslag.wachtrij) Opslag.schrijf(true);
    });
  }

  // ───────────────────────── start ─────────────────────────
  async function start() {
    const geladen = await Opslag.laad();
    if (geladen) {
      geladen.producten.forEach(normaliseer);
      geladen.mutaties = Array.isArray(geladen.mutaties) ? geladen.mutaties : [];
      state = geladen;
    } else {
      state = startState();
    }
    // eerste keer met server: direct wegschrijven zodat data/voorraad.json bestaat
    if (Opslag.modus === 'server') {
      Opslag.wachtrij = true;
      Opslag.schrijf();
    } else if (Opslag.modus !== 'claude') Opslag.bewaar();

    koppelEvents();
    renderAlles();
    toonOpslagStatus();

    if (IN_CLAUDE) {
      // eerst tonen wat dit apparaat nog weet, dan de online voorraad erbij halen
      Opslag.verbindClaude();
      claudeCap('downloads').then((d) => {
        claudeDownloads = d;
        if (!d) $$('[data-actie="csv"], [data-actie="backup"]').forEach((b) => { b.hidden = true; });
      });
      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'hidden' && Opslag.wachtrij) Opslag.schrijfClaude();
      });
    }

    const kop = $('.kop-lucht');
    const alleKleuren = [...new Set(state.producten.flatMap((p) => p.show.kleuren))].slice(0, 12);
    window.VuurwerkKunst.maak(kop, { stijl: 'mix', kleuren: alleKleuren, effecten: ['peony', 'willow', 'crackling', 'ring', 'palm'], tempo: 1.2, grootte: 0.9 });
  }

  start();
})();
