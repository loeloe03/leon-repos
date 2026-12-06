/*
 * Gedeelde logica voor winkel en beheer: staffelprijzen, pakketten, gratis cadeaus,
 * bestelcodes en opmaak. Werkt zonder externe bibliotheken.
 */
(function () {
  'use strict';

  const r2 = (v) => Math.round((Number(v) + Number.EPSILON) * 100) / 100;
  const euroFmt = new Intl.NumberFormat('nl-NL', { style: 'currency', currency: 'EUR' });
  const euro = (v) => (v == null || Number.isNaN(Number(v)) ? '—' : euroFmt.format(v));
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const index = (lijst) => Object.fromEntries((lijst || []).map((x) => [x.id, x]));
  const som = (lijst, f) => r2(lijst.reduce((t, x) => t + f(x), 0));

  const CATEGORIEEN = {
    compound: 'Compounds',
    cake: 'Cakes',
    pakket: 'Pakketten',
    fontein: 'Fonteinen',
    grond: 'Grondvuurwerk',
  };

  /** Prijs per stuk bij een bepaald aantal (de hoogste staffel die van toepassing is). */
  function stukprijs(p, aantal) {
    let prijs = Number(p.prijs) || 0;
    for (const s of [...(p.staffels || [])].sort((a, b) => a.vanaf - b.vanaf)) {
      if (aantal >= s.vanaf) prijs = Number(s.prijs);
    }
    return prijs;
  }

  /** Wat de inhoud van een pakket los (zonder korting) zou kosten. */
  function losprijs(pakket, pm) {
    return som(pakket.onderdelen || [], (o) => (pm[o.id] ? pm[o.id].prijs * o.aantal : 0));
  }

  /** Hoeveel van een pakket er nog gemaakt kunnen worden met de beschikbare voorraad. */
  function pakketBeschikbaar(pakket, pm) {
    const n = (pakket.onderdelen || []).map((o) => Math.floor(((pm[o.id] && pm[o.id].beschikbaar) || 0) / o.aantal));
    return n.length ? Math.max(0, Math.min(...n)) : 0;
  }

  function trapWaarde(trap, pm) {
    return som(trap.items || [], (i) => (pm[i.id] ? pm[i.id].prijs * i.aantal : 0));
  }

  /**
   * Bereken een winkelmand of bestelling.
   *   cat   = { producten (met 'beschikbaar'), pakketten, cadeauTrappen }
   *   mand  = { p: { productId: aantal }, k: { pakketId: aantal } }
   *   opties.cadeaus = false  → geen automatische cadeaus
   *   opties.prijzen = { product- of pakketId: stukprijs }  → handmatige prijs (beheer)
   */
  function bereken(cat, mand, opties = {}) {
    const pm = index(cat.producten);
    const km = index(cat.pakketten);
    const regels = [];
    const vraag = {};
    const tel = (id, n) => { vraag[id] = (vraag[id] || 0) + n; };

    for (const [id, ruw] of Object.entries((mand && mand.p) || {})) {
      const p = pm[id];
      const n = Math.floor(Number(ruw));
      if (!p || !(n > 0)) continue;
      const handmatig = opties.prijzen && opties.prijzen[id] != null;
      const sp = handmatig ? Number(opties.prijzen[id]) : stukprijs(p, n);
      regels.push({
        type: 'product', id, naam: p.naam, aantal: n, stukprijs: sp, normaalprijs: Number(p.prijs),
        totaal: r2(sp * n), besparing: r2(Math.max(0, p.prijs - sp) * n), handmatig,
      });
      tel(id, n);
    }
    for (const [id, ruw] of Object.entries((mand && mand.k) || {})) {
      const k = km[id];
      const n = Math.floor(Number(ruw));
      if (!k || !(n > 0)) continue;
      const los = losprijs(k, pm);
      const handmatig = opties.prijzen && opties.prijzen[id] != null;
      const sp = handmatig ? Number(opties.prijzen[id]) : Number(k.prijs);
      regels.push({
        type: 'pakket', id, naam: k.naam, aantal: n, stukprijs: sp, normaalprijs: los,
        totaal: r2(sp * n), besparing: r2(Math.max(0, los - sp) * n), handmatig,
        onderdelen: k.onderdelen.map((o) => ({ id: o.id, aantal: o.aantal })),
      });
      for (const o of k.onderdelen) tel(o.id, o.aantal * n);
    }

    const subtotaal = som(regels, (r) => r.totaal);
    const besparing = som(regels, (r) => r.besparing);
    const trappen = [...(cat.cadeauTrappen || [])].sort((a, b) => a.vanaf - b.vanaf);
    const trap = [...trappen].reverse().find((t) => subtotaal >= t.vanaf) || null;
    const volgende = trappen.find((t) => subtotaal < t.vanaf) || null;

    const cadeaus = [];
    if (trap && opties.cadeaus !== false) {
      for (const i of trap.items) {
        const p = pm[i.id];
        if (!p) continue;
        const vrij = Math.max(0, (p.beschikbaar || 0) - (vraag[i.id] || 0));
        const n = Math.min(i.aantal, vrij);
        if (n > 0) {
          cadeaus.push({ type: 'cadeau', id: i.id, naam: p.naam, aantal: n, gevraagd: i.aantal, stukprijs: 0, totaal: 0, waarde: r2(p.prijs * n) });
          tel(i.id, n);
        }
      }
    }

    const tekorten = Object.entries(vraag)
      .filter(([id, n]) => pm[id] && n > (pm[id].beschikbaar || 0))
      .map(([id, n]) => ({ id, naam: pm[id].naam, gevraagd: n, beschikbaar: pm[id].beschikbaar || 0 }));

    return {
      regels,
      cadeaus,
      subtotaal,
      totaal: subtotaal,
      besparing,
      cadeauWaarde: som(cadeaus, (c) => c.waarde),
      trap,
      volgende,
      nogTeGaan: volgende ? r2(volgende.vanaf - subtotaal) : 0,
      vraag,
      tekorten,
      aantal: regels.reduce((t, r) => t + r.aantal, 0),
    };
  }

  // ── bestelcode: "3SM-10CS-1KP" (aantal + code van product of pakket) ──
  function mandNaarCode(cat, mand) {
    const pm = index(cat.producten);
    const km = index(cat.pakketten);
    const delen = [];
    for (const [id, n] of Object.entries((mand && mand.p) || {})) if (pm[id] && n > 0) delen.push(`${n}${pm[id].code}`);
    for (const [id, n] of Object.entries((mand && mand.k) || {})) if (km[id] && n > 0) delen.push(`${n}${km[id].code}`);
    return delen.join('-');
  }

  function codeNaarMand(cat, code) {
    const perCode = {};
    for (const p of cat.producten || []) if (p.code) perCode[p.code.toUpperCase()] = ['p', p.id];
    for (const k of cat.pakketten || []) if (k.code) perCode[k.code.toUpperCase()] = ['k', k.id];
    const mand = { p: {}, k: {} };
    const onbekend = [];
    for (const deel of String(code || '').toUpperCase().split(/[-\s,;+]+/).filter(Boolean)) {
      const m = deel.match(/^(\d{1,4})([A-Z][A-Z0-9]{0,4})$/);
      const doel = m && perCode[m[2]];
      if (!doel) {
        onbekend.push(deel);
        continue;
      }
      mand[doel[0]][doel[1]] = (mand[doel[0]][doel[1]] || 0) + Number(m[1]);
    }
    return { mand, onbekend };
  }

  /** Haal de bestelcode uit een geplakt bericht of link. */
  function vindCode(tekst) {
    const s = String(tekst || '');
    const link = s.match(/[?&#]mand=([0-9A-Za-z\-]+)/);
    if (link) return link[1];
    const regel = s.match(/bestelcode\s*[:=]\s*([0-9A-Za-z\-]+)/i);
    if (regel) return regel[1];
    return s.trim().match(/^[0-9A-Za-z\-\s,;+]+$/) ? s.trim() : '';
  }

  const youtubeId = (invoer) => {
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
  };

  window.Vuurwerk = {
    r2, euro, esc, index, som, CATEGORIEEN,
    stukprijs, losprijs, pakketBeschikbaar, trapWaarde, bereken,
    mandNaarCode, codeNaarMand, vindCode, youtubeId,
  };
})();
