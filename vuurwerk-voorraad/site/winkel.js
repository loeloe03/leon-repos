/*
 * Klantwinkel: assortiment, aanbiedingen, winkelmand en bestellijst om door te sturen.
 */
(function () {
  'use strict';

  const V = window.Vuurwerk;
  const { euro, esc } = V;
  const $ = (sel, el = document) => el.querySelector(sel);
  const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));
  const MAND_SLEUTEL = 'vuurwerk-mand-v1';
  const KLANT_SLEUTEL = 'vuurwerk-klant-v1';

  let cat = { producten: [], pakketten: [], cadeauTrappen: [], instellingen: {} };
  let pm = {};
  let km = {};
  let mand = { p: {}, k: {} };
  const ui = { categorie: '', zoek: '', sorteer: 'standaard' };

  const ICONEN = {
    compound: '<svg viewBox="0 0 64 64" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="3"><rect x="8" y="22" width="48" height="34" rx="4"/><path d="M8 34h48M8 45h48M24 22v34M40 22v34"/><path d="M32 4v10M22 8l4 8M42 8l-4 8" stroke-linecap="round"/></g></svg>',
    cake: '<svg viewBox="0 0 64 64" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="3"><rect x="12" y="26" width="40" height="30" rx="4"/><circle cx="22" cy="36" r="3"/><circle cx="32" cy="36" r="3"/><circle cx="42" cy="36" r="3"/><circle cx="22" cy="46" r="3"/><circle cx="32" cy="46" r="3"/><circle cx="42" cy="46" r="3"/><path d="M32 6v12M23 10l4 8M41 10l-4 8" stroke-linecap="round"/></g></svg>',
    pakket: '<svg viewBox="0 0 64 64" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round"><path d="M8 22 32 12l24 10v28L32 60 8 50z"/><path d="M8 22l24 10 24-10M32 32v28"/><path d="M20 17l24 10" /></g></svg>',
    fontein: '<svg viewBox="0 0 64 64" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"><path d="M22 58h20L34 30h-4z" stroke-linejoin="round"/><path d="M32 26V8M32 22l-10-12M32 22l10-12M32 24 18 18M32 24l14-6"/></g></svg>',
    grond: '<svg viewBox="0 0 64 64" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"><path d="M6 56h52"/><path d="M32 44V28M32 44 20 34M32 44l12-10M32 44 16 44M32 44h16"/><circle cx="32" cy="22" r="2"/><circle cx="16" cy="30" r="2"/><circle cx="48" cy="30" r="2"/></g></svg>',
  };

  // ───────────────────────── opslag ─────────────────────────
  function laadMand() {
    try {
      const m = JSON.parse(localStorage.getItem(MAND_SLEUTEL));
      if (m && typeof m === 'object') mand = { p: { ...(m.p || {}) }, k: { ...(m.k || {}) } };
    } catch (e) { /* geen opslag beschikbaar */ }
  }
  function bewaarMand() {
    try {
      localStorage.setItem(MAND_SLEUTEL, JSON.stringify(mand));
    } catch (e) { /* geen opslag beschikbaar */ }
  }
  function laadKlant() {
    try {
      return JSON.parse(localStorage.getItem(KLANT_SLEUTEL)) || {};
    } catch (e) {
      return {};
    }
  }
  function bewaarKlant(k) {
    try {
      localStorage.setItem(KLANT_SLEUTEL, JSON.stringify(k));
    } catch (e) { /* geen opslag beschikbaar */ }
  }

  /** Haal onbekende producten weg en beperk aantallen tot wat er nog te koop is. */
  function schoonMand(m) {
    const schoon = { p: {}, k: {} };
    for (const [id, n] of Object.entries(m.p || {})) {
      const aantal = Math.min(Math.floor(Number(n)) || 0, pm[id] ? pm[id].beschikbaar : 0);
      if (aantal > 0) schoon.p[id] = aantal;
    }
    for (const [id, n] of Object.entries(m.k || {})) {
      const aantal = Math.min(Math.floor(Number(n)) || 0, km[id] ? V.pakketBeschikbaar(km[id], pm) : 0);
      if (aantal > 0) schoon.k[id] = aantal;
    }
    // samen te veel van één product? Eerst losse producten, dan pakketten verminderen.
    for (let ronde = 0; ronde < 200; ronde++) {
      const tekort = V.bereken(cat, schoon, { cadeaus: false }).tekorten[0];
      if (!tekort) break;
      if (schoon.p[tekort.id]) {
        if (--schoon.p[tekort.id] <= 0) delete schoon.p[tekort.id];
        continue;
      }
      const k = Object.keys(schoon.k).find((id) => km[id].onderdelen.some((o) => o.id === tekort.id));
      if (!k) break;
      if (--schoon.k[k] <= 0) delete schoon.k[k];
    }
    return schoon;
  }

  // ───────────────────────── winkelmand ─────────────────────────
  const inMand = (type, id) => (mand[type] && mand[type][id]) || 0;

  function ruimte(type, id) {
    const vraag = V.bereken(cat, mand, { cadeaus: false }).vraag;
    if (type === 'p') return Math.max(0, (pm[id] ? pm[id].beschikbaar : 0) - (vraag[id] || 0));
    const k = km[id];
    if (!k) return 0;
    return Math.max(0, Math.min(...k.onderdelen.map((o) => Math.floor(((pm[o.id] ? pm[o.id].beschikbaar : 0) - (vraag[o.id] || 0)) / o.aantal))));
  }

  function zet(type, id, gewenst) {
    const nu = inMand(type, id);
    let n = Math.max(0, Math.floor(gewenst));
    if (n > nu) {
      const max = nu + ruimte(type, id);
      if (n > max) {
        n = max;
        toast(max === nu ? 'Meer is er helaas niet beschikbaar.' : `Er zijn er nog maar ${max} beschikbaar.`);
      }
    }
    if (n === nu) return;
    if (n > 0) mand[type][id] = n;
    else delete mand[type][id];
    bewaarMand();
    renderNaWijziging();
    if (n > nu && nu === 0) pulseerMandKnop();
  }

  function pulseerMandKnop() {
    const b = $('#mand-knop');
    b.classList.remove('puls');
    void b.offsetWidth;
    b.classList.add('puls');
  }

  // ───────────────────────── stukjes HTML ─────────────────────────
  const thumb = (id) => `https://i.ytimg.com/vi/${encodeURIComponent(id)}/hqdefault.jpg`;

  function beeld(p, groot = false) {
    const v = p.videos && p.videos[0];
    const tekst = esc(p.inhoudKort || V.CATEGORIEEN[p.categorie] || '');
    if (v) {
      return `<div class="beeld cat-${esc(p.categorie)}${groot ? ' beeld-groot' : ''}">
        <img src="${thumb(v.id)}" alt="" loading="lazy" decoding="async">
        <span class="beeld-reserve">${ICONEN[p.categorie] || ''}<span>${tekst}</span></span>
        <span class="beeld-video" aria-hidden="true">▶ video</span>
      </div>`;
    }
    return `<div class="beeld beeld-leeg cat-${esc(p.categorie)}${groot ? ' beeld-groot' : ''}">
      <span class="beeld-reserve">${ICONEN[p.categorie] || ''}<span>${tekst}</span></span>
    </div>`;
  }

  function stepper(type, id, max, compact = false) {
    const n = inMand(type, id);
    if (max <= 0 && n === 0) return '<span class="uitverkocht">Uitverkocht</span>';
    if (n === 0) {
      return `<button class="knop knop-primair knop-mand${compact ? ' knop-klein' : ''}" type="button" data-mand="plus" data-type="${type}" data-id="${esc(id)}">+ In winkelmand</button>`;
    }
    return `<div class="stepper${compact ? ' stepper-klein' : ''}" role="group" aria-label="Aantal in winkelmand">
      <button type="button" data-mand="min" data-type="${type}" data-id="${esc(id)}" aria-label="Eén minder">−</button>
      <input type="number" inputmode="numeric" min="0" value="${n}" data-mand="zet" data-type="${type}" data-id="${esc(id)}" aria-label="Aantal">
      <button type="button" data-mand="plus" data-type="${type}" data-id="${esc(id)}" aria-label="Eén meer" ${ruimte(type, id) <= 0 ? 'disabled' : ''}>+</button>
    </div>`;
  }

  function prijsBlok(p) {
    const advies = p.adviesprijs && p.adviesprijs > p.prijs ? `<s class="advies" title="Adviesprijs">${euro(p.adviesprijs)}</s>` : '';
    const staffel = (p.staffels || []).length
      ? `<span class="staffel-hint">vanaf ${p.staffels[0].vanaf} st. ${euro(p.staffels[0].prijs)}</span>`
      : '';
    return `<div class="prijs-blok"><span class="prijs">${euro(p.prijs)}</span>${advies}${staffel}</div>`;
  }

  function beschikbaarTekst(n) {
    if (n <= 0) return '<span class="voorraad leeg">Uitverkocht</span>';
    if (n === 1) return '<span class="voorraad laatste">Nog 1 beschikbaar</span>';
    if (n <= 3) return `<span class="voorraad laatste">Nog ${n} beschikbaar</span>`;
    return `<span class="voorraad">Nog ${n} beschikbaar</span>`;
  }

  function onderdelenTekst(k, scheiding = ', ') {
    return k.onderdelen.map((o) => `${o.aantal}× ${pm[o.id] ? pm[o.id].naam : o.id}`).join(scheiding);
  }

  // ───────────────────────── renderen ─────────────────────────
  function renderVast() {
    const i = cat.instellingen || {};
    document.title = i.winkelnaam ? `${i.winkelnaam} · vuurwerk bestellen` : 'Vuurwerk';
    $('#winkelnaam').textContent = i.winkelnaam || 'Vuurwerk';
    $('#ondertitel').textContent = i.ondertitel || '';
    $('#hero-titel').textContent = i.ondertitel || 'Het mooiste vuurwerk, scherp geprijsd';
    $('#intro').textContent = i.intro || '';
    $('#afhaalinfo').textContent = i.afhaalinfo || '';
    $('#voettekst').textContent = i.voettekst || '';
    const contact = [];
    if (i.whatsapp) contact.push(`<a href="https://wa.me/${esc(i.whatsapp)}" target="_blank" rel="noopener">WhatsApp</a>`);
    if (i.email) contact.push(`<a href="mailto:${esc(i.email)}">${esc(i.email)}</a>`);
    $('#contact').innerHTML = contact.length ? 'Vragen? ' + contact.join(' · ') : '';

    const trappen = cat.cadeauTrappen || [];
    $('#cadeau-kaart').hidden = !trappen.length;
    $('#trappen').innerHTML = trappen.map((t) => `
      <li>
        <span class="trap-bedrag">vanaf ${euro(t.vanaf)}</span>
        <span class="trap-items">${t.items.map((x) => `${x.aantal}× ${esc(pm[x.id] ? pm[x.id].naam : x.id)}`).join(' + ')}</span>
        <span class="trap-waarde">t.w.v. ${euro(V.trapWaarde(t, pm))}</span>
      </li>`).join('');

    const cats = Object.keys(V.CATEGORIEEN).filter((c) => cat.producten.some((p) => p.categorie === c));
    $('#categorie-chips').innerHTML = [['', 'Alles', cat.producten.length], ...cats.map((c) => [c, V.CATEGORIEEN[c], cat.producten.filter((p) => p.categorie === c).length])]
      .map(([c, label, n]) => `<button type="button" class="chip" data-categorie="${c}" aria-pressed="${ui.categorie === c}">${esc(label)} <small>${n}</small></button>`)
      .join('');
  }

  function renderAanbiedingen() {
    const pakketten = cat.pakketten || [];
    const staffels = cat.producten.filter((p) => (p.staffels || []).length);
    $('#aanbiedingen').hidden = !pakketten.length && !staffels.length;
    $('#pakketten').innerHTML = pakketten.map((k) => {
      const los = V.losprijs(k, pm);
      const max = V.pakketBeschikbaar(k, pm);
      const winst = V.r2(los - k.prijs);
      return `<article class="pakket-kaart">
        ${winst > 0 ? `<span class="lint">Bespaar ${euro(winst)}</span>` : ''}
        <h3>${esc(k.naam)}</h3>
        <p>${esc(k.omschrijving || '')}</p>
        <ul class="inhoud-lijst">${k.onderdelen.map((o) => `<li><strong>${o.aantal}×</strong> <button type="button" class="link-knop" data-detail="${esc(o.id)}">${esc(pm[o.id] ? pm[o.id].naam : o.id)}</button></li>`).join('')}</ul>
        <div class="pakket-voet">
          <div class="prijs-blok"><span class="prijs">${euro(k.prijs)}</span>${los > k.prijs ? `<s class="advies" title="Los gekocht">${euro(los)}</s>` : ''}</div>
          ${stepper('k', k.id, max, true)}
        </div>
      </article>`;
    }).join('');
    $('#staffel-producten').innerHTML = staffels.map((p) => `
      <article class="staffel-kaart" data-detail="${esc(p.id)}">
        <div class="staffel-kop">
          <h3>${esc(p.naam)}</h3>
          <span class="klein">${esc(p.inhoudKort || '')}</span>
        </div>
        <table class="staffel-tabel">
          <tr><td>1 st.</td><td>${euro(p.prijs)}</td></tr>
          ${p.staffels.map((s) => `<tr><td>vanaf ${s.vanaf} st.</td><td><strong>${euro(s.prijs)}</strong> p/st</td></tr>`).join('')}
        </table>
        <div class="staffel-voet">${beschikbaarTekst(p.beschikbaar)} ${stepper('p', p.id, p.beschikbaar, true)}</div>
      </article>`).join('');
  }

  function gefilterd() {
    const z = ui.zoek.trim().toLowerCase();
    let lijst = cat.producten.filter((p) => {
      if (ui.categorie && p.categorie !== ui.categorie) return false;
      if (!z) return true;
      return [p.naam, p.merk, p.type, p.inhoud, p.inhoudKort, p.omschrijving, ...(p.effecten || []), ...(p.kleuren || [])]
        .join(' ').toLowerCase().includes(z);
    });
    const schoten = (p) => (String((p.specs || {}).schoten || '0').match(/\d+/g) || [0]).map(Number).reduce((a, b) => a * b, 1);
    const volgorde = {
      'prijs-op': (a, b) => a.prijs - b.prijs,
      'prijs-af': (a, b) => b.prijs - a.prijs,
      schoten: (a, b) => schoten(b) - schoten(a),
      naam: (a, b) => a.naam.localeCompare(b.naam, 'nl'),
    }[ui.sorteer];
    if (volgorde) lijst = [...lijst].sort(volgorde);
    else lijst = [...lijst].sort((a, b) => (b.beschikbaar > 0) - (a.beschikbaar > 0));
    return lijst;
  }

  function renderProducten() {
    const lijst = gefilterd();
    $('#geen-resultaat').hidden = lijst.length > 0;
    $('#producten').innerHTML = lijst.map((p) => `
      <article class="kaart${p.beschikbaar <= 0 ? ' is-uitverkocht' : ''}" data-id="${esc(p.id)}">
        <button type="button" class="kaart-beeld" data-detail="${esc(p.id)}" aria-label="Details en video van ${esc(p.naam)}">${beeld(p)}</button>
        <div class="kaart-tekst">
          <div class="labels">
            <span class="label">${esc(V.CATEGORIEEN[p.categorie] || p.categorie)}</span>
            ${(p.staffels || []).length ? '<span class="label label-actie">Staffelkorting</span>' : ''}
          </div>
          <h3><button type="button" class="link-knop kaart-naam" data-detail="${esc(p.id)}">${esc(p.naam)}</button></h3>
          <p class="inhoud-kort">${esc(p.inhoud || p.inhoudKort || '')}</p>
          <div class="kaart-voet">
            ${prijsBlok(p)}
            ${beschikbaarTekst(p.beschikbaar)}
          </div>
          <div class="kaart-actie">${stepper('p', p.id, p.beschikbaar)}</div>
        </div>
      </article>`).join('');
  }

  function renderMandKnop(r) {
    $('#mand-aantal').textContent = r.aantal;
    $('#mand-totaal').textContent = euro(r.totaal);
    $('#zwevend-totaal').textContent = `${r.aantal} ${r.aantal === 1 ? 'artikel' : 'artikelen'} · ${euro(r.totaal)}`;
    $('#zwevende-mand').hidden = r.aantal === 0 || $('#mand').open;
  }

  function regelHtml(r) {
    const type = r.type === 'pakket' ? 'k' : 'p';
    const p = pm[r.id];
    let hint = '';
    if (r.type === 'product' && p && (p.staffels || []).length) {
      const volgende = p.staffels.find((s) => s.vanaf > r.aantal);
      if (volgende && volgende.vanaf - r.aantal <= ruimte('p', r.id)) {
        const extra = volgende.vanaf - r.aantal;
        hint = `<p class="nudge">Neem er nog ${extra} bij en betaal ${euro(volgende.prijs)} per stuk.</p>`;
      }
    }
    const sub = r.type === 'pakket'
      ? `<p class="klein">${esc(onderdelenTekst(km[r.id]))}</p>`
      : `<p class="klein">${esc(p ? p.inhoudKort || '' : '')} · ${euro(r.stukprijs)} p/st${r.besparing > 0 ? ` <span class="groen">(−${euro(r.besparing)})</span>` : ''}</p>`;
    return `<li class="mand-regel">
      <div class="mand-regel-tekst">
        <strong>${esc(r.naam)}</strong>
        ${sub}
        ${hint}
      </div>
      <div class="mand-regel-acties">
        ${stepper(type, r.id, 1, true)}
        <span class="mand-regel-totaal">${euro(r.totaal)}</span>
        <button type="button" class="link-knop klein" data-mand="weg" data-type="${type}" data-id="${esc(r.id)}">Verwijder</button>
      </div>
    </li>`;
  }

  function renderMand() {
    const r = V.bereken(cat, mand);
    renderMandKnop(r);
    if (!$('#mand').open) return r;
    if (!r.regels.length) {
      $('#mand-inhoud').innerHTML = `<div class="mand-leeg"><p>Je winkelmand is nog leeg.</p><button class="knop" type="button" data-sluit>Verder winkelen</button></div>`;
      $('#mand-voet').innerHTML = '';
      return r;
    }
    let voortgang = '';
    if (r.volgende) {
      const vorige = r.trap ? r.trap.vanaf : 0;
      const pct = Math.max(4, Math.min(100, ((r.subtotaal - vorige) / (r.volgende.vanaf - vorige)) * 100));
      voortgang = `<div class="voortgang">
        <p>Nog <strong>${euro(r.nogTeGaan)}</strong> en je krijgt gratis: ${esc(r.volgende.items.map((i) => `${i.aantal}× ${pm[i.id] ? pm[i.id].naam : i.id}`).join(' + '))}</p>
        <div class="balk"><i style="width:${pct.toFixed(1)}%"></i></div>
      </div>`;
    } else if (r.trap) {
      voortgang = '<div class="voortgang klaar"><p>Je hebt het hoogste cadeau binnen!</p></div>';
    }
    const cadeaus = r.cadeaus.length
      ? `<div class="cadeaus">
          <h3>Gratis erbij <span class="klein">t.w.v. ${euro(r.cadeauWaarde)}</span></h3>
          <ul>${r.cadeaus.map((c) => `<li><span>${c.aantal}× ${esc(c.naam)}</span><strong class="groen">GRATIS</strong></li>`).join('')}</ul>
          ${r.cadeaus.some((c) => c.aantal < c.gevraagd) ? '<p class="klein">Van sommige cadeaus is minder over; je krijgt wat er nog is.</p>' : ''}
        </div>`
      : '';
    $('#mand-inhoud').innerHTML = `${voortgang}<ul class="mand-regels">${r.regels.map(regelHtml).join('')}</ul>${cadeaus}`;
    const korting = r.besparing + r.cadeauWaarde;
    $('#mand-voet').innerHTML = `
      <dl class="totalen">
        ${r.besparing > 0 ? `<div><dt>Korting</dt><dd class="groen">−${euro(r.besparing)}</dd></div>` : ''}
        ${r.cadeauWaarde > 0 ? `<div><dt>Gratis vuurwerk</dt><dd class="groen">${euro(r.cadeauWaarde)}</dd></div>` : ''}
        <div class="totaal"><dt>Totaal</dt><dd>${euro(r.totaal)}</dd></div>
      </dl>
      ${korting > 0 ? `<p class="voordeel">Je voordeel: ${euro(korting)}</p>` : ''}
      <button class="knop knop-primair knop-breed" type="button" id="naar-export">Bestellijst maken &amp; versturen</button>
      <button class="link-knop klein" type="button" id="mand-leeg">Winkelmand leegmaken</button>`;
    return r;
  }

  function renderNaWijziging() {
    renderAanbiedingen();
    renderProducten();
    renderMand();
    if ($('#detail').open && ui.detailId) renderDetailActie();
    if ($('#export').open) renderExport();
  }

  // ───────────────────────── details ─────────────────────────
  function videoSpeler(p, idx) {
    const v = p.videos[idx];
    return `<div class="video" data-video="${esc(v.id)}">
      <img src="${thumb(v.id)}" alt="" loading="lazy">
      <button type="button" class="video-play" data-speel="${esc(v.id)}" aria-label="Speel video: ${esc(v.titel)}">
        <svg viewBox="0 0 68 48" aria-hidden="true"><path d="M66.5 7.7a8.6 8.6 0 0 0-6-6C55.2 0 34 0 34 0S12.8 0 7.5 1.6a8.6 8.6 0 0 0-6 6.1C0 13 0 24 0 24s0 11 1.5 16.3a8.6 8.6 0 0 0 6 6C12.8 48 34 48 34 48s21.2 0 26.5-1.6a8.6 8.6 0 0 0 6-6C68 35 68 24 68 24s0-11-1.5-16.3z" fill="#f00"/><path d="M45 24 27 14v20z" fill="#fff"/></svg>
      </button>
      <span class="video-titel">${esc(v.titel)}</span>
    </div>
    ${p.videos.length > 1 ? `<div class="video-tabs">${p.videos.map((x, i) => `<button type="button" class="chip" data-video-idx="${i}" aria-pressed="${i === idx}">Video ${i + 1}</button>`).join('')}</div>` : ''}
    <p class="klein"><a href="https://www.youtube.com/watch?v=${esc(v.id)}" target="_blank" rel="noopener">Bekijk op YouTube ↗</a></p>`;
  }

  function specsHtml(p) {
    const s = p.specs || {};
    const rij = [
      ['Schoten', s.schoten],
      ['Kruit', s.kruit && `${s.kruit} g`],
      ['Kaliber', s.kaliber && `${s.kaliber} mm`],
      ['Duur', s.duur && `± ${s.duur} sec`],
    ].filter(([, v]) => v);
    return rij.length ? `<dl class="specs">${rij.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>` : '';
  }

  function openDetail(id) {
    const p = pm[id];
    if (!p) return;
    ui.detailId = id;
    ui.videoIdx = 0;
    const tags = (lijst, kop) => (lijst && lijst.length ? `<div class="tag-rij"><span class="tag-kop">${kop}</span>${lijst.map((t) => `<span class="tag">${esc(t)}</span>`).join('')}</div>` : '');
    $('#detail-inhoud').innerHTML = `
      <div class="detail">
        <div class="detail-media" id="detail-media">${p.videos.length ? videoSpeler(p, 0) : beeld(p, true)}</div>
        <div class="detail-info">
          <p class="bovenkop">${esc([V.CATEGORIEEN[p.categorie], p.merk].filter(Boolean).join(' · '))}</p>
          <h2 id="detail-naam">${esc(p.naam)}</h2>
          <div class="inhoud-blok">
            <h3>Wat krijg je?</h3>
            <p>${esc(p.inhoud || p.inhoudKort || '')}</p>
          </div>
          ${p.omschrijving ? `<p>${esc(p.omschrijving)}</p>` : ''}
          ${specsHtml(p)}
          ${tags(p.effecten, 'Effecten')}
          ${tags(p.kleuren, 'Kleuren')}
          <div id="detail-actie"></div>
          ${p.artikel ? `<p class="klein">Artikelnummer ${esc(p.artikel)}</p>` : ''}
        </div>
      </div>`;
    renderDetailActie();
    const dlg = $('#detail');
    if (!dlg.open) dlg.showModal();
    $('#detail-inhoud').scrollTop = 0;
  }

  function renderDetailActie() {
    const p = pm[ui.detailId];
    if (!p) return;
    const staffels = (p.staffels || []).length
      ? `<table class="staffel-tabel"><tr><td>1 st.</td><td>${euro(p.prijs)}</td></tr>${p.staffels.map((s) => `<tr><td>vanaf ${s.vanaf} st.</td><td><strong>${euro(s.prijs)}</strong> p/st</td></tr>`).join('')}</table>`
      : '';
    const pakketten = (cat.pakketten || []).filter((k) => k.onderdelen.some((o) => o.id === p.id));
    $('#detail-actie').innerHTML = `
      <div class="koop-blok">
        <div>
          ${prijsBlok(p)}
          <span class="klein">per ${esc(p.eenheid || 'stuk')}</span>
        </div>
        ${beschikbaarTekst(p.beschikbaar)}
        ${staffels}
        <div class="koop-actie">${stepper('p', p.id, p.beschikbaar)}</div>
        ${pakketten.length ? `<p class="klein">Ook in: ${pakketten.map((k) => `<a href="#aanbiedingen" data-sluit-naar="aanbiedingen">${esc(k.naam)}</a>`).join(', ')}</p>` : ''}
      </div>`;
  }

  // ───────────────────────── bestellijst ─────────────────────────
  function klantGegevens() {
    const f = $('#export-form');
    return {
      naam: f.naam.value.trim(),
      telefoon: f.telefoon.value.trim(),
      opmerking: f.opmerking.value.trim(),
    };
  }

  function bestelLink(code) {
    return `${location.origin}/?mand=${encodeURIComponent(code)}`;
  }

  function lijstTekst(r, klant, code) {
    const i = cat.instellingen || {};
    const regels = [];
    regels.push(`Vuurwerkbestelling${i.winkelnaam ? ' – ' + i.winkelnaam : ''}`);
    if (klant.naam) regels.push(`Naam: ${klant.naam}`);
    if (klant.telefoon) regels.push(`Telefoon: ${klant.telefoon}`);
    if (klant.opmerking) regels.push(`Opmerking: ${klant.opmerking}`);
    regels.push('');
    for (const x of r.regels) {
      if (x.type === 'pakket') {
        regels.push(`${x.aantal}× ${x.naam} – ${euro(x.stukprijs)}${x.aantal > 1 ? ` p/st = ${euro(x.totaal)}` : ''}`);
        regels.push(`    (${onderdelenTekst(km[x.id])})`);
      } else {
        const p = pm[x.id];
        regels.push(`${x.aantal}× ${x.naam}${p && p.inhoudKort ? ` (${p.inhoudKort.toLowerCase()})` : ''} – ${euro(x.stukprijs)}${x.aantal > 1 ? ` p/st = ${euro(x.totaal)}` : ''}`);
      }
    }
    if (r.cadeaus.length) {
      regels.push('', 'Gratis erbij:');
      for (const c of r.cadeaus) regels.push(`${c.aantal}× ${c.naam}`);
    }
    regels.push('', `Totaal: ${euro(r.totaal)}`);
    const voordeel = r.besparing + r.cadeauWaarde;
    if (voordeel > 0) regels.push(`Voordeel: ${euro(voordeel)}${r.cadeauWaarde > 0 ? ` (waarvan ${euro(r.cadeauWaarde)} gratis vuurwerk)` : ''}`);
    regels.push('', `Bestelcode: ${code}`, bestelLink(code));
    return regels.join('\n');
  }

  function renderExport() {
    const r = V.bereken(cat, mand);
    const klant = klantGegevens();
    const code = V.mandNaarCode(cat, mand);
    const tekst = lijstTekst(r, klant, code);
    $('#export-tekst').textContent = tekst;
    $('#export-code').textContent = code;
    const i = cat.instellingen || {};
    const wa = `https://wa.me/${i.whatsapp ? encodeURIComponent(i.whatsapp) : ''}?text=${encodeURIComponent(tekst)}`;
    const onderwerp = `Vuurwerkbestelling${klant.naam ? ' van ' + klant.naam : ''}`;
    const knoppen = [
      `<a class="knop knop-whatsapp" data-vereist-naam href="${esc(wa)}" target="_blank" rel="noopener">${i.whatsapp ? 'Stuur via WhatsApp' : 'Deel via WhatsApp'}</a>`,
      i.email ? `<a class="knop" data-vereist-naam href="mailto:${esc(i.email)}?subject=${encodeURIComponent(onderwerp)}&amp;body=${encodeURIComponent(tekst)}">Stuur per e-mail</a>` : '',
      navigator.share ? '<button class="knop" type="button" data-export="deel" data-vereist-naam>Delen…</button>' : '',
      '<button class="knop" type="button" data-export="kopieer">Kopieer lijst</button>',
      '<button class="knop" type="button" data-export="print">Print / bewaar als PDF</button>',
      '<button class="knop" type="button" data-export="download">Download (.txt)</button>',
    ];
    $('#export-knoppen').innerHTML = knoppen.join('');
    ui.exportTekst = tekst;
    ui.exportResultaat = r;
  }

  function printLijst() {
    const r = ui.exportResultaat;
    const klant = klantGegevens();
    const i = cat.instellingen || {};
    const code = V.mandNaarCode(cat, mand);
    $('#print-lijst').innerHTML = `
      <h1>Vuurwerkbestelling${i.winkelnaam ? ' – ' + esc(i.winkelnaam) : ''}</h1>
      <p>${klant.naam ? `<strong>${esc(klant.naam)}</strong>` : ''}${klant.telefoon ? ' · ' + esc(klant.telefoon) : ''}<br>${esc(new Date().toLocaleDateString('nl-NL', { dateStyle: 'long' }))}</p>
      ${klant.opmerking ? `<p>Opmerking: ${esc(klant.opmerking)}</p>` : ''}
      <table>
        <thead><tr><th>Aantal</th><th>Product</th><th>Prijs p/st</th><th>Totaal</th></tr></thead>
        <tbody>
          ${r.regels.map((x) => `<tr><td>${x.aantal}×</td><td>${esc(x.naam)}${x.type === 'pakket' ? `<br><small>${esc(onderdelenTekst(km[x.id]))}</small>` : `<br><small>${esc((pm[x.id] && pm[x.id].inhoud) || '')}</small>`}</td><td>${euro(x.stukprijs)}</td><td>${euro(x.totaal)}</td></tr>`).join('')}
          ${r.cadeaus.map((c) => `<tr><td>${c.aantal}×</td><td>${esc(c.naam)} <small>(gratis)</small></td><td>—</td><td>€ 0,00</td></tr>`).join('')}
        </tbody>
        <tfoot><tr><th colspan="3">Totaal</th><th>${euro(r.totaal)}</th></tr></tfoot>
      </table>
      <p>Bestelcode: <strong>${esc(code)}</strong><br>${esc(bestelLink(code))}</p>
      ${i.afhaalinfo ? `<p>${esc(i.afhaalinfo)}</p>` : ''}`;
    window.print();
  }

  async function kopieer(tekst) {
    try {
      await navigator.clipboard.writeText(tekst);
      toast('Lijst gekopieerd. Plak hem in een bericht.', 'ok');
    } catch (e) {
      const t = document.createElement('textarea');
      t.value = tekst;
      document.body.appendChild(t);
      t.select();
      let gelukt = false;
      try {
        gelukt = document.execCommand('copy');
      } catch (e2) { /* niet ondersteund */ }
      t.remove();
      toast(gelukt ? 'Lijst gekopieerd.' : 'Kopiëren lukte niet. Selecteer de tekst en kopieer hem zelf.', gelukt ? 'ok' : 'fout');
    }
  }

  function download(naam, tekst) {
    const url = URL.createObjectURL(new Blob([tekst], { type: 'text/plain;charset=utf-8' }));
    const a = Object.assign(document.createElement('a'), { href: url, download: naam });
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }

  function naamOk() {
    const veld = $('#export-form').naam;
    if (veld.value.trim()) return true;
    veld.reportValidity();
    veld.focus();
    return false;
  }

  // ───────────────────────── meldingen ─────────────────────────
  function toast(tekst, soort = '') {
    const el = document.createElement('div');
    el.className = 'toast' + (soort ? ' toast-' + soort : '');
    el.textContent = tekst;
    const vak = $('#toasts');
    const doel = $$('dialog[open]').filter((d) => d.id !== 'bevestig').pop() || document.body; // boven een open venster tonen
    if (vak.parentElement !== doel) doel.appendChild(vak);
    vak.appendChild(el);
    setTimeout(() => el.classList.add('weg'), 3200);
    setTimeout(() => el.remove(), 3700);
  }

  function bevestig(titel, tekst, ja = 'OK') {
    const dlg = $('#bevestig');
    $('#bevestig-titel').textContent = titel;
    $('#bevestig-tekst').textContent = tekst;
    $('#bevestig-ja').textContent = ja;
    dlg.returnValue = '';
    dlg.showModal();
    return new Promise((klaar) => dlg.addEventListener('close', () => klaar(dlg.returnValue === 'ja'), { once: true }));
  }

  // ───────────────────────── events ─────────────────────────
  function openMand() {
    const dlg = $('#mand');
    if (!dlg.open) dlg.showModal();
    renderMand();
    $('#zwevende-mand').hidden = true;
  }

  function koppelEvents() {
    document.addEventListener('click', async (e) => {
      const mandKnop = e.target.closest('[data-mand]');
      if (mandKnop && mandKnop.tagName === 'BUTTON') {
        const { type, id } = mandKnop.dataset;
        const n = inMand(type, id);
        const actie = mandKnop.dataset.mand;
        if (actie === 'plus') zet(type, id, n + 1);
        else if (actie === 'min') zet(type, id, n - 1);
        else if (actie === 'weg') zet(type, id, 0);
        return;
      }
      const detail = e.target.closest('[data-detail]');
      if (detail && !e.target.closest('.stepper, .knop-mand')) {
        openDetail(detail.dataset.detail);
        return;
      }
      const speel = e.target.closest('[data-speel]');
      if (speel) {
        const vak = speel.closest('.video');
        vak.classList.add('speelt');
        vak.innerHTML = `<iframe src="https://www.youtube-nocookie.com/embed/${encodeURIComponent(speel.dataset.speel)}?autoplay=1&rel=0&modestbranding=1&playsinline=1"
          title="Productvideo" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
          referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>`;
        return;
      }
      const vid = e.target.closest('[data-video-idx]');
      if (vid) {
        $('#detail-media').innerHTML = videoSpeler(pm[ui.detailId], Number(vid.dataset.videoIdx));
        return;
      }
      const chip = e.target.closest('[data-categorie]');
      if (chip) {
        ui.categorie = chip.dataset.categorie;
        $$('[data-categorie]').forEach((c) => c.setAttribute('aria-pressed', String(c === chip)));
        renderProducten();
        return;
      }
      const naar = e.target.closest('[data-sluit-naar]');
      if (naar) {
        $('#detail').close();
        return;
      }
      if (e.target.closest('[data-sluit]')) {
        e.target.closest('dialog').close();
        return;
      }
      if (e.target.id === 'naar-export') {
        $('#mand').close();
        openExport();
        return;
      }
      if (e.target.id === 'mand-leeg') {
        if (await bevestig('Winkelmand leegmaken?', 'Alle producten worden uit je winkelmand gehaald.', 'Leegmaken')) {
          mand = { p: {}, k: {} };
          bewaarMand();
          renderNaWijziging();
        }
        return;
      }
      const exp = e.target.closest('[data-export]');
      if (exp) {
        const soort = exp.dataset.export;
        if (soort === 'kopieer') kopieer(ui.exportTekst);
        else if (soort === 'print') printLijst();
        else if (soort === 'download') {
          const naam = (klantGegevens().naam || 'bestelling').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'bestelling';
          download(`vuurwerk-${naam}.txt`, ui.exportTekst);
        } else if (soort === 'deel' && naamOk()) {
          try {
            await navigator.share({ title: 'Vuurwerkbestelling', text: ui.exportTekst });
          } catch (e2) { /* geannuleerd */ }
        }
        return;
      }
      const vereist = e.target.closest('a[data-vereist-naam]');
      if (vereist && !naamOk()) e.preventDefault();
    });

    document.addEventListener('change', (e) => {
      const veld = e.target.closest('input[data-mand="zet"]');
      if (veld) zet(veld.dataset.type, veld.dataset.id, Number(veld.value) || 0);
    });

    // klik op de achtergrond sluit een venster
    $$('dialog').forEach((dlg) => {
      dlg.addEventListener('click', (e) => {
        if (e.target === dlg) dlg.close();
      });
    });
    $('#mand').addEventListener('close', () => renderMandKnop(V.bereken(cat, mand)));
    $('#detail').addEventListener('close', () => {
      ui.detailId = null;
      $('#detail-inhoud').innerHTML = ''; // stopt een spelende video
    });

    $('#mand-knop').addEventListener('click', openMand);
    $('#zwevende-mand').addEventListener('click', openMand);
    $('#zoek').addEventListener('input', (e) => {
      ui.zoek = e.target.value;
      renderProducten();
    });
    $('#sorteer').addEventListener('change', (e) => {
      ui.sorteer = e.target.value;
      renderProducten();
    });
    $('#export-form').addEventListener('input', () => {
      const k = klantGegevens();
      bewaarKlant({ naam: k.naam, telefoon: k.telefoon });
      renderExport();
    });

    // plaatjes die niet laden: nette reserve tonen
    document.addEventListener('error', (e) => {
      if (e.target instanceof HTMLImageElement) {
        const vak = e.target.closest('.beeld, .video');
        if (vak) vak.classList.add('zonder-plaatje');
        e.target.remove();
      }
    }, true);
  }

  function openExport() {
    if (!V.bereken(cat, mand).regels.length) {
      toast('Je winkelmand is nog leeg.');
      return;
    }
    const k = laadKlant();
    const f = $('#export-form');
    if (!f.naam.value && k.naam) f.naam.value = k.naam;
    if (!f.telefoon.value && k.telefoon) f.telefoon.value = k.telefoon;
    renderExport();
    $('#export').showModal();
  }

  async function verwerkLink() {
    const params = new URLSearchParams(location.search);
    const code = params.get('mand');
    if (!code) return;
    history.replaceState(null, '', location.pathname + location.hash);
    const { mand: nieuw, onbekend } = V.codeNaarMand(cat, code);
    const schoon = schoonMand(nieuw);
    const heeftIets = Object.keys(schoon.p).length + Object.keys(schoon.k).length > 0;
    if (!heeftIets) {
      toast('Deze bestellink bevat geen producten die nog te koop zijn.', 'fout');
      return;
    }
    const huidig = Object.keys(mand.p).length + Object.keys(mand.k).length > 0;
    if (huidig && !(await bevestig('Bestelling uit link laden?', 'Je huidige winkelmand wordt vervangen door de bestelling uit de link.', 'Laden'))) return;
    mand = schoon;
    bewaarMand();
    renderNaWijziging();
    openMand();
    if (onbekend.length) toast('Niet alles uit de link is nog te koop.', 'fout');
  }

  // ───────────────────────── start ─────────────────────────
  async function start() {
    koppelEvents();
    try {
      const r = await fetch('/api/winkel', { cache: 'no-store' });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      cat = await r.json();
    } catch (e) {
      $('#producten').innerHTML = '<p class="leeg">Het assortiment kon niet geladen worden. Probeer het later opnieuw.</p>';
      return;
    }
    pm = V.index(cat.producten);
    km = V.index(cat.pakketten);
    laadMand();
    mand = schoonMand(mand);
    bewaarMand();
    renderVast();
    renderNaWijziging();
    verwerkLink();
  }

  start();
})();
