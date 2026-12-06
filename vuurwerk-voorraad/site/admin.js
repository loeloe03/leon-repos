/*
 * Beheer: voorraad, bestellingen samenstellen en doordrukken, aanbiedingen, logboek en instellingen.
 */
(function () {
  'use strict';

  const V = window.Vuurwerk;
  const { euro, esc, r2, index, som, CATEGORIEEN } = V;
  const $ = (sel, el = document) => el.querySelector(sel);
  const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));
  const getalFmt = new Intl.NumberFormat('nl-NL');
  const n0 = (v) => getalFmt.format(v || 0);
  const pct = (v) => (v == null || !Number.isFinite(v) ? '—' : `${Math.round(v * 100)}%`);
  const kopie = (x) => JSON.parse(JSON.stringify(x));
  const BTW = 1.21;
  const TABS = ['overzicht', 'voorraad', 'bestellingen', 'aanbiedingen', 'logboek', 'instellingen'];
  const STATUS = { concept: 'Concept', afgerond: 'Afgerond', geannuleerd: 'Geannuleerd' };
  const REDEN = { bestelling: 'Bestelling', annulering: 'Terug in voorraad', bijboeking: 'Bijboeking', correctie: 'Correctie' };

  let data = null;          // alles van de server (incl. verkocht/beschikbaar per product)
  let pmap = {};
  let gebruiker = '';
  let bestelFilter = 'alle';
  let aanbod = null;        // werkkopie van pakketten + cadeautrappen
  let aanbodGewijzigd = false;
  let editor = null;        // bestelling die bewerkt wordt
  let productId = null;     // product in het bewerkvenster (null = nieuw)
  let voorraadId = null;

  // ───────────────────────── server ─────────────────────────
  async function api(pad, body) {
    const opties = { headers: { 'X-Vuurwerk': '1' }, credentials: 'same-origin', cache: 'no-store' };
    if (body !== undefined) {
      opties.method = 'POST';
      opties.headers['Content-Type'] = 'application/json';
      opties.body = JSON.stringify(body);
    }
    let res;
    try {
      res = await fetch(pad, opties);
    } catch (e) {
      throw Object.assign(new Error('Geen verbinding met de server.'), { status: 0 });
    }
    let json = {};
    try {
      json = await res.json();
    } catch (e) { /* geen json */ }
    if (res.status === 401 && !/\/(login|wachtwoord)$/.test(pad)) toonLogin('Je sessie is verlopen. Log opnieuw in.');
    if (!res.ok) throw Object.assign(new Error(json.fout || `Er ging iets mis (${res.status}).`), { status: res.status, data: json });
    return json;
  }

  function zetData(d) {
    data = d;
    pmap = index(data.producten);
    if (!aanbodGewijzigd) aanbod = kopie({ pakketten: data.pakketten, cadeauTrappen: data.cadeauTrappen });
  }

  async function laadData() {
    zetData(await api('/api/admin/data'));
    renderAlles();
  }

  async function actie(naam, extra = {}) {
    const r = await api('/api/admin/actie', { actie: naam, ...extra });
    zetData(r.data);
    renderAlles();
    return r;
  }

  async function veilig(fn) {
    try {
      await fn();
    } catch (e) {
      if (e.status !== 401) toast(e.message, 'fout');
    }
  }

  // ───────────────────────── rekenhulp ─────────────────────────
  function kostprijs(p) {
    const i = (p && p.inkoop) || {};
    return i.stuksTotaal ? r2(((Number(i.aantal) || 0) * (Number(i.prijs) || 0) * BTW) / i.stuksTotaal) : null;
  }
  const inkoopExcl = (p) => (Number((p.inkoop || {}).aantal) || 0) * (Number((p.inkoop || {}).prijs) || 0);
  const kostVan = (afb) => som(afb || [], (a) => (kostprijs(pmap[a.id]) || 0) * a.aantal);
  const marge = (prijs, kost) => (kost == null || !prijs ? null : (prijs - kost) / prijs);

  function afboekingenVan(regels) {
    const nodig = {};
    for (const r of regels) {
      if (r.type === 'pakket') for (const o of r.onderdelen || []) nodig[o.id] = (nodig[o.id] || 0) + o.aantal * r.aantal;
      else nodig[r.id] = (nodig[r.id] || 0) + r.aantal;
    }
    return Object.entries(nodig).map(([id, aantal]) => ({ id, aantal }));
  }

  const naamVan = (id) => (pmap[id] ? pmap[id].naam : id);
  const onderdelenTekst = (onderdelen) => (onderdelen || []).map((o) => `${o.aantal}× ${naamVan(o.id)}`).join(', ');
  const datum = (iso, lang = false) => (iso
    ? new Date(iso).toLocaleString('nl-NL', lang ? { dateStyle: 'long', timeStyle: 'short' } : { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
    : '');
  const statusLabel = (s) => `<span class="status status-${esc(s)}">${esc(STATUS[s] || s)}</span>`;

  // ───────────────────────── inloggen ─────────────────────────
  function toonLogin(melding = '', geenAccount = false) {
    editor = null;
    $$('dialog[open]').forEach((d) => d.close());
    $('#app').hidden = true;
    $('#login').hidden = false;
    const fout = $('#login-fout');
    fout.textContent = melding;
    fout.hidden = !melding;
    $('#geen-account').hidden = !geenAccount;
    document.title = 'Inloggen · Beheer';
    setTimeout(() => $('#login-form').elements.gebruiker.focus(), 0);
  }

  function toonApp() {
    $('#login').hidden = true;
    $('#app').hidden = false;
    $('#uitloggen').title = gebruiker ? `Uitloggen (${gebruiker})` : 'Uitloggen';
    kiesTab((location.hash || '').slice(1));
  }

  async function login(e) {
    e.preventDefault();
    const f = e.target;
    const knop = $('button[type="submit"]', f);
    knop.disabled = true;
    try {
      const r = await api('/api/admin/login', { gebruiker: f.elements.gebruiker.value.trim(), wachtwoord: f.elements.wachtwoord.value });
      gebruiker = r.gebruiker;
      f.elements.wachtwoord.value = '';
      await laadData();
      toonApp();
    } catch (err) {
      const fout = $('#login-fout');
      fout.textContent = err.message;
      fout.hidden = false;
      if (err.status === 403 && /admin-account/.test(err.message)) $('#geen-account').hidden = false;
      f.elements.wachtwoord.select();
    } finally {
      knop.disabled = false;
    }
  }

  // ───────────────────────── tabs ─────────────────────────
  function kiesTab(naam) {
    if (!TABS.includes(naam)) naam = 'overzicht';
    $$('#tabs [data-tab]').forEach((b) => b.setAttribute('aria-current', b.dataset.tab === naam ? 'page' : 'false'));
    $$('[data-paneel]').forEach((p) => { p.hidden = p.dataset.paneel !== naam; });
    if (location.hash !== '#' + naam) history.replaceState(null, '', '#' + naam);
    if (naam === 'instellingen') vulInstellingen();
    const knop = $(`#tabs [data-tab="${naam}"]`);
    if (knop && knop.scrollIntoView) knop.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    document.title = `${knop ? knop.firstChild.textContent.trim() : 'Beheer'} · Beheer`;
  }

  function renderAlles() {
    if (!data) return;
    const i = data.instellingen || {};
    $('#winkelnaam-klein').textContent = i.winkelnaam || '';
    const concepten = data.bestellingen.filter((b) => b.status === 'concept').length;
    const teller = $('#teller-concepten');
    teller.textContent = concepten;
    teller.hidden = !concepten;
    renderOverzicht();
    renderVoorraad();
    renderBestellingen();
    if (!aanbodGewijzigd) renderAanbiedingen();
    renderLogboek();
  }

  // ───────────────────────── overzicht ─────────────────────────
  function tegel(titel, waarde, sub = '', extra = '') {
    return `<div class="tegel"><span class="tegel-titel">${titel}</span><strong class="tegel-waarde">${waarde}</strong>${sub ? `<span class="tegel-sub">${sub}</span>` : ''}${extra}</div>`;
  }

  function renderOverzicht() {
    const afgerond = data.bestellingen.filter((b) => b.status === 'afgerond');
    const concepten = data.bestellingen.filter((b) => b.status === 'concept');
    const omzet = som(afgerond, (b) => b.totaal);
    const kostVerkocht = som(afgerond, (b) => kostVan(b.afboekingen));
    const winst = r2(omzet - kostVerkocht);
    const inkoopEx = som(data.producten, inkoopExcl);
    const inkoopIn = r2(inkoopEx * BTW);
    const stuks = data.producten.reduce((t, p) => t + (Number(p.voorraad) || 0), 0);
    const teKoop = data.producten.reduce((t, p) => t + (p.beschikbaar || 0), 0);
    const deurUit = data.producten.reduce((t, p) => t + (p.verkocht || 0), 0);
    const waardeTeKoop = som(data.producten, (p) => (p.beschikbaar || 0) * (Number(p.prijs) || 0));
    const terug = inkoopIn ? omzet / inkoopIn : 0;

    const laatste = [...data.bestellingen].sort((a, b) => b.nummer - a.nummer).slice(0, 6);
    const bijnaOp = data.producten.filter((p) => p.verkoopbaar && p.beschikbaar <= 2).sort((a, b) => a.beschikbaar - b.beschikbaar);
    const top = data.producten.filter((p) => p.verkocht > 0).sort((a, b) => b.verkocht - a.verkocht).slice(0, 6);
    const nietTeKoop = data.producten.filter((p) => !p.verkoopbaar);

    $('#paneel-overzicht').innerHTML = `
      <div class="paneel-kop"><h1>Overzicht</h1>
        <div class="paneel-acties"><button class="knop knop-primair" type="button" data-actie="nieuwe-bestelling">+ Nieuwe bestelling</button></div>
      </div>
      <div class="tegels">
        ${tegel('Omzet', euro(omzet), `${afgerond.length} afgeronde bestelling${afgerond.length === 1 ? '' : 'en'}`)}
        ${tegel('Winst', euro(winst), `kostprijs verkocht ${euro(kostVerkocht)}`)}
        ${tegel('Ingekocht', euro(inkoopIn), `${euro(inkoopEx)} excl. btw`)}
        ${tegel('Terugverdiend', pct(terug), `${euro(Math.max(0, inkoopIn - omzet))} te gaan`, `<span class="balk"><i style="width:${Math.min(100, terug * 100).toFixed(1)}%"></i></span>`)}
        ${tegel('Op voorraad', `${n0(stuks)} st.`, `${n0(teKoop)} te koop · ${n0(deurUit)} de deur uit`)}
        ${tegel('Nog te verkopen', euro(waardeTeKoop), 'alles wat te koop is, tegen de stukprijs')}
        ${tegel('Open concepten', n0(concepten.length), euro(som(concepten, (b) => b.totaal)))}
      </div>
      <div class="overzicht-raster">
        <div class="blok">
          <h2>Laatste bestellingen</h2>
          ${laatste.length ? `<ul class="rij-lijst">${laatste.map((b) => `
            <li><button type="button" class="rij-knop" data-actie="bestelling-open" data-id="${esc(b.id)}">
              <span><strong>#${b.nummer}</strong> ${esc((b.klant && b.klant.naam) || 'Zonder naam')}</span>
              <span>${statusLabel(b.status)} ${euro(b.totaal)}</span>
            </button></li>`).join('')}</ul>` : '<p class="klein">Nog geen bestellingen. Maak er een met “Nieuwe bestelling” of plak de lijst die een klant je stuurt.</p>'}
        </div>
        <div class="blok">
          <h2>Bijna op</h2>
          ${bijnaOp.length ? `<ul class="rij-lijst">${bijnaOp.map((p) => `
            <li><button type="button" class="rij-knop" data-actie="product-bewerk" data-id="${esc(p.id)}">
              <span>${esc(p.naam)}</span><span class="${p.beschikbaar ? 'oranje' : 'rood'}">${p.beschikbaar ? `nog ${p.beschikbaar} te koop` : 'uitverkocht'}</span>
            </button></li>`).join('')}</ul>` : '<p class="klein">Van alles is nog genoeg te koop.</p>'}
          ${nietTeKoop.length ? `<p class="klein ruimte-boven">Niet te koop: ${nietTeKoop.map((p) => esc(p.naam)).join(', ')}.</p>` : ''}
        </div>
        <div class="blok">
          <h2>Meest verkocht</h2>
          ${top.length ? `<ul class="rij-lijst">${top.map((p) => `<li class="rij-tekst"><span>${esc(p.naam)}</span><strong>${p.verkocht}×</strong></li>`).join('')}</ul>` : '<p class="klein">Nog niets verkocht.</p>'}
        </div>
      </div>`;
  }

  // ───────────────────────── voorraad ─────────────────────────
  function renderVoorraad() {
    const zoek = $('#voorraad-zoek').value.trim().toLowerCase();
    const filter = $('#voorraad-filter').value;
    const lijst = data.producten.filter((p) => {
      if (zoek && !`${p.naam} ${p.lijstnaam || ''} ${p.code || ''} ${p.merk || ''}`.toLowerCase().includes(zoek)) return false;
      if (filter === 'tekoop') return p.verkoopbaar && p.beschikbaar > 0;
      if (filter === 'niet') return !p.verkoopbaar;
      if (filter === 'op') return p.verkoopbaar && p.beschikbaar === 0;
      return true;
    });
    const status = (p) => {
      const s = [];
      if (!p.verkoopbaar) s.push('<span class="status status-niet">Niet te koop</span>');
      else if (!p.beschikbaar) s.push('<span class="status status-op">Uitverkocht</span>');
      if (p.verkoopLimiet != null) s.push(`<span class="status status-limiet">Max. ${p.verkoopLimiet} verkopen</span>`);
      if (p.aanbieding) s.push('<span class="status status-actie">Aanbieding</span>');
      if ((p.staffels || []).length) s.push('<span class="status">Staffel</span>');
      return s.join(' ');
    };
    const rijen = lijst.map((p) => {
      const kost = kostprijs(p);
      const m = marge(p.prijs, kost);
      return `<tr class="${p.verkoopbaar ? '' : 'gedimd'}">
        <td><button type="button" class="link-knop product-naam" data-actie="product-bewerk" data-id="${esc(p.id)}">${esc(p.naam)}</button>
          <small>${esc(p.code || '')}${p.inhoudKort ? ' · ' + esc(p.inhoudKort) : ''}</small></td>
        <td class="r">${euro(kost)}</td>
        <td class="r">${p.prijs == null ? '—' : euro(p.prijs)}</td>
        <td class="r ${m != null && m < 0.15 ? 'oranje' : ''}">${p.verkoopbaar ? pct(m) : '—'}</td>
        <td class="r"><strong>${p.voorraad}</strong></td>
        <td class="r">${p.reserve || 0}</td>
        <td class="r">${p.verkocht || 0}</td>
        <td class="r"><strong class="${p.verkoopbaar ? (p.beschikbaar ? 'groen' : 'rood') : ''}">${p.beschikbaar}</strong></td>
        <td>${status(p)}</td>
        <td class="acties"><button type="button" class="knop knop-klein" data-actie="voorraad-aanpassen" data-id="${esc(p.id)}">± Voorraad</button></td>
      </tr>`;
    }).join('');
    const tot = (f) => lijst.reduce((t, p) => t + (Number(f(p)) || 0), 0);
    $('#voorraad-tabel').innerHTML = `
      <thead><tr>
        <th>Product</th><th class="r">Kostprijs</th><th class="r">Prijs</th><th class="r">Marge</th>
        <th class="r">Voorraad</th><th class="r">Reserve</th><th class="r">Verkocht</th><th class="r">Te koop</th><th>Status</th><th></th>
      </tr></thead>
      <tbody>${rijen || '<tr><td colspan="10" class="leeg-rij">Geen producten gevonden.</td></tr>'}</tbody>
      <tfoot><tr>
        <th>${lijst.length} producten</th>
        <th class="r" title="Voorraad × kostprijs">${euro(som(lijst, (p) => (kostprijs(p) || 0) * p.voorraad))}</th>
        <th class="r" title="Te koop × prijs">${euro(som(lijst, (p) => (p.beschikbaar || 0) * (Number(p.prijs) || 0)))}</th>
        <th></th>
        <th class="r">${n0(tot((p) => p.voorraad))}</th><th class="r">${n0(tot((p) => p.reserve))}</th>
        <th class="r">${n0(tot((p) => p.verkocht))}</th><th class="r">${n0(tot((p) => p.beschikbaar))}</th><th colspan="2"></th>
      </tr></tfoot>`;
  }

  // product bewerken
  const staffelRij = (s = {}) => `
    <div class="mini-rij" data-staffel>
      <label>Vanaf <input type="number" min="2" step="1" data-s="vanaf" value="${esc(s.vanaf ?? '')}"></label>
      <label>Prijs p/st <input type="number" min="0" step="0.01" data-s="prijs" value="${esc(s.prijs ?? '')}"></label>
      <button type="button" class="knop-icoon" data-actie="rij-weg" aria-label="Staffel verwijderen">✕</button>
    </div>`;

  const videoRij = (v = {}) => `
    <div class="video-rij" data-video>
      <img class="video-mini" alt="" ${v.id ? `src="https://i.ytimg.com/vi/${esc(v.id)}/mqdefault.jpg"` : 'hidden'}>
      <label>YouTube-link of ID <input data-v="id" value="${esc(v.id ? `https://www.youtube.com/watch?v=${v.id}` : '')}" placeholder="https://www.youtube.com/watch?v=…"></label>
      <label>Titel <input data-v="titel" value="${esc(v.titel || '')}" maxlength="200"></label>
      <button type="button" class="knop-icoon" data-actie="rij-weg" aria-label="Video verwijderen">✕</button>
    </div>`;

  function openProduct(id) {
    productId = id || null;
    const p = id ? pmap[id] : {
      categorie: 'cake', eenheid: 'stuk', reserve: 1, verkoopbaar: true, voorraad: 0, staffels: [], videos: [], specs: {}, inkoop: {},
    };
    const f = $('#product-form');
    f.reset();
    const zet = (naam, v) => { f.elements[naam].value = v == null ? '' : v; };
    for (const k of ['naam', 'code', 'categorie', 'merk', 'artikel', 'type', 'eenheid', 'lijstnaam', 'inhoudKort', 'inhoud', 'omschrijving',
      'prijs', 'adviesprijs', 'reserve', 'verkoopLimiet', 'opmerking']) zet(k, p[k]);
    for (const k of ['schoten', 'kruit', 'kaliber', 'duur']) zet(k, (p.specs || {})[k]);
    zet('effecten', (p.effecten || []).join(', '));
    zet('kleuren', (p.kleuren || []).join(', '));
    const ink = p.inkoop || {};
    zet('levering', ink.levering);
    zet('ink_aantal', ink.aantal);
    zet('soort', ink.soort);
    zet('ink_prijs', ink.prijs);
    zet('stuksTotaal', ink.stuksTotaal);
    f.elements.verkoopbaar.checked = !!p.verkoopbaar;
    f.elements.aanbieding.checked = !!p.aanbieding;
    zet('voorraad', id ? '' : 0);
    $('#start-voorraad-veld').hidden = !!id;
    const huidig = $('#huidige-voorraad');
    huidig.hidden = !id;
    huidig.innerHTML = id
      ? `Voorraad nu <strong>${p.voorraad}</strong> · verkocht ${p.verkocht || 0} · te koop ${p.beschikbaar}. <button type="button" class="link-knop" data-actie="naar-voorraad">Voorraad aanpassen</button>`
      : '';
    $('#product-titel').textContent = id ? p.naam : 'Nieuw product';
    $('#product-verwijderen').hidden = !id;
    $('#staffels').innerHTML = (p.staffels || []).map(staffelRij).join('');
    $('#videos').innerHTML = (p.videos || []).map(videoRij).join('');
    $('#product-fout').hidden = true;
    kostUitleg();
    $('#product-venster').showModal();
    $('#product-venster').scrollTop = 0;
  }

  function kostUitleg() {
    const f = $('#product-form');
    const w = (k) => f.elements[k].value;
    const kost = kostprijs({ inkoop: { aantal: w('ink_aantal'), prijs: w('ink_prijs'), stuksTotaal: Number(w('stuksTotaal')) } });
    const prijs = Number(w('prijs'));
    $('#kost-uitleg').innerHTML = kost == null
      ? 'Vul aantal, prijs en stuks totaal in om de kostprijs te zien.'
      : `Kostprijs <strong>${euro(kost)}</strong> per stuk incl. btw${prijs ? ` · marge <strong>${pct(marge(prijs, kost))}</strong> (${euro(prijs - kost)} per stuk)` : ''}`;
  }

  function productFout(tekst) {
    const el = $('#product-fout');
    el.textContent = tekst;
    el.hidden = false;
    el.scrollIntoView({ block: 'nearest' });
  }

  async function bewaarProduct(e) {
    e.preventDefault();
    const f = $('#product-form');
    const w = (k) => f.elements[k].value.trim();
    const lijstVan = (s) => s.split(',').map((x) => x.trim()).filter(Boolean);
    const videos = [];
    for (const rij of $$('#videos [data-video]')) {
      const ruw = $('[data-v="id"]', rij).value.trim();
      if (!ruw) continue;
      const id = V.youtubeId(ruw);
      if (!id) return productFout(`“${ruw}” is geen geldige YouTube-link.`);
      videos.push({ id, titel: $('[data-v="titel"]', rij).value.trim() });
    }
    const staffels = $$('#staffels [data-staffel]')
      .map((rij) => ({ vanaf: $('[data-s="vanaf"]', rij).value, prijs: $('[data-s="prijs"]', rij).value }))
      .filter((s) => s.vanaf !== '' || s.prijs !== '');
    if (!w('naam')) return productFout('Geef het product een naam.');
    const product = {
      id: productId,
      naam: w('naam'),
      code: w('code').toUpperCase(),
      categorie: w('categorie'),
      merk: w('merk'),
      artikel: w('artikel'),
      type: w('type'),
      eenheid: w('eenheid'),
      lijstnaam: w('lijstnaam'),
      inhoudKort: w('inhoudKort'),
      inhoud: w('inhoud'),
      omschrijving: w('omschrijving'),
      specs: { schoten: w('schoten'), kruit: w('kruit'), kaliber: w('kaliber'), duur: w('duur') },
      effecten: lijstVan(w('effecten')),
      kleuren: lijstVan(w('kleuren')),
      prijs: w('prijs'),
      adviesprijs: w('adviesprijs'),
      staffels,
      verkoopbaar: f.elements.verkoopbaar.checked,
      aanbieding: f.elements.aanbieding.checked,
      reserve: w('reserve') || 0,
      verkoopLimiet: w('verkoopLimiet'),
      inkoop: { levering: w('levering'), aantal: w('ink_aantal'), soort: w('soort'), prijs: w('ink_prijs'), stuksTotaal: w('stuksTotaal') },
      videos,
      opmerking: w('opmerking'),
    };
    if (!productId) product.voorraad = w('voorraad') || 0;
    const knop = $('button[type="submit"]', f);
    knop.disabled = true;
    try {
      await actie('product-opslaan', { product });
      $('#product-venster').close();
      toast(`${product.naam} is opgeslagen.`, 'ok');
    } catch (err) {
      if (err.status !== 401) productFout(err.message);
    } finally {
      knop.disabled = false;
    }
  }

  async function verwijderProduct() {
    const p = pmap[productId];
    if (!p || !(await bevestig('Product verwijderen?', `<p><strong>${esc(p.naam)}</strong> verdwijnt uit de voorraad en de winkel. Wil je het alleen uit de winkel halen? Zet het dan op ‘niet te koop’.</p>`, 'Verwijderen'))) return;
    try {
      await actie('product-verwijderen', { id: p.id });
      $('#product-venster').close();
      toast(`${p.naam} is verwijderd.`, 'ok');
    } catch (e) {
      if (e.status !== 401) productFout(e.message);
    }
  }

  // voorraad aanpassen
  function openVoorraad(id) {
    const p = pmap[id];
    if (!p) return;
    voorraadId = id;
    const f = $('#voorraad-form');
    f.reset();
    $('#voorraad-titel').textContent = p.naam;
    $('#voorraad-huidig').innerHTML = `Nu op voorraad: <strong>${p.voorraad}</strong> · reserve ${p.reserve || 0} · te koop ${p.beschikbaar}`;
    voorraadUitleg();
    $('#voorraad-venster').showModal();
    f.elements.aantal.focus();
  }

  function voorraadNieuw() {
    const f = $('#voorraad-form');
    const n = parseInt(f.elements.aantal.value, 10);
    if (Number.isNaN(n)) return null;
    return f.elements.soort.value === 'bijboeking' ? Number(pmap[voorraadId].voorraad) + n : n;
  }

  function voorraadUitleg() {
    const f = $('#voorraad-form');
    const bij = f.elements.soort.value === 'bijboeking';
    $('#voorraad-label').firstChild.textContent = bij ? 'Aantal erbij ' : 'Getelde voorraad ';
    const nieuw = voorraadNieuw();
    const oud = Number(pmap[voorraadId].voorraad);
    $('#voorraad-uitkomst').textContent = nieuw == null ? '' : nieuw < 0
      ? 'De voorraad kan niet onder 0 komen.'
      : `Nieuwe voorraad: ${nieuw} (${nieuw - oud >= 0 ? '+' : ''}${nieuw - oud})`;
  }

  async function bewaarVoorraad(e) {
    e.preventDefault();
    const nieuw = voorraadNieuw();
    if (nieuw == null || nieuw < 0) return toast('Vul een geldig aantal in.', 'fout');
    const f = $('#voorraad-form');
    await veilig(async () => {
      await actie('voorraad', { id: voorraadId, voorraad: nieuw, soort: f.elements.soort.value, notitie: f.elements.notitie.value });
      $('#voorraad-venster').close();
      toast(`Voorraad van ${naamVan(voorraadId)} is nu ${nieuw}.`, 'ok');
    });
  }

  // ───────────────────────── bestellingen ─────────────────────────
  function bestellingSamenvatting(b) {
    const delen = (b.regels || []).filter((r) => r.type !== 'cadeau').map((r) => `${r.aantal}× ${r.naam}`);
    const cadeaus = (b.regels || []).filter((r) => r.type === 'cadeau').reduce((t, r) => t + r.aantal, 0);
    return delen.slice(0, 3).join(', ') + (delen.length > 3 ? ` +${delen.length - 3} meer` : '') + (cadeaus ? ` · ${cadeaus} gratis` : '');
  }

  function renderBestellingen() {
    const zoek = $('#bestelling-zoek').value.trim().toLowerCase();
    const lijst = [...data.bestellingen]
      .filter((b) => bestelFilter === 'alle' || b.status === bestelFilter)
      .filter((b) => !zoek || `#${b.nummer} ${b.nummer} ${(b.klant && b.klant.naam) || ''} ${(b.klant && b.klant.telefoon) || ''} ${b.notitie || ''}`.toLowerCase().includes(zoek))
      .sort((a, b) => b.nummer - a.nummer);
    $$('#bestelling-filter [data-status]').forEach((c) => c.setAttribute('aria-pressed', String(c.dataset.status === bestelFilter)));
    $('#bestellingen-tabel').innerHTML = `
      <thead><tr><th>#</th><th>Datum</th><th>Klant</th><th>Inhoud</th><th class="r">Totaal</th><th>Status</th></tr></thead>
      <tbody>${lijst.map((b) => `
        <tr class="klikbaar" data-actie="bestelling-open" data-id="${esc(b.id)}" tabindex="0">
          <td><strong>${b.nummer}</strong></td>
          <td>${esc(datum(b.afgerond || b.aangemaakt))}</td>
          <td>${esc((b.klant && b.klant.naam) || '—')}${b.klant && b.klant.telefoon ? `<small>${esc(b.klant.telefoon)}</small>` : ''}</td>
          <td class="inhoud-cel">${esc(bestellingSamenvatting(b))}</td>
          <td class="r"><strong>${euro(b.totaal)}</strong></td>
          <td>${statusLabel(b.status)}</td>
        </tr>`).join('') || `<tr><td colspan="6" class="leeg-rij">${data.bestellingen.length ? 'Geen bestellingen gevonden.' : 'Nog geen bestellingen. Klik op “Nieuwe bestelling”.'}</td></tr>`}
      </tbody>
      ${lijst.length ? `<tfoot><tr><th colspan="4">${lijst.length} bestelling${lijst.length === 1 ? '' : 'en'}</th><th class="r">${euro(som(lijst.filter((b) => b.status !== 'geannuleerd'), (b) => b.totaal))}</th><th></th></tr></tfoot>` : ''}`;
  }

  function openBestelling(id) {
    const b = id ? data.bestellingen.find((x) => x.id === id) : null;
    if (id && !b) return toast('Bestelling niet gevonden.', 'fout');
    if (b && b.status !== 'concept') {
      editor = null;
      renderBekijken(b);
    } else {
      editor = nieuweEditor(b);
      renderEditor();
    }
    const dlg = $('#bestelling-venster');
    if (!dlg.open) dlg.showModal();
    dlg.scrollTop = 0;
  }

  async function sluitBestelling() {
    if (editor && editor.gewijzigd && !(await bevestig('Wijzigingen weggooien?', '<p>Je hebt deze bestelling aangepast maar nog niet opgeslagen.</p>', 'Weggooien'))) return;
    editor = null;
    $('#bestelling-venster').close();
  }

  // ── bestelling bewerken (concept) ──
  function nieuweEditor(b) {
    const e = {
      id: null, nummer: null, klant: { naam: '', telefoon: '', email: '' }, notitie: '', code: '',
      mand: { p: {}, k: {} }, prijzen: {}, cadeausAutomatisch: true, handCadeaus: {}, korting: 0, pakketDefs: {}, melding: null, gewijzigd: false,
    };
    if (!b) return e;
    Object.assign(e, {
      id: b.id, nummer: b.nummer, notitie: b.notitie || '', code: b.code || '', korting: b.korting || 0,
      klant: { naam: '', telefoon: '', email: '', ...(b.klant || {}) },
      cadeausAutomatisch: b.cadeausAutomatisch !== false,
    });
    for (const r of b.regels || []) {
      if (r.type === 'product' && pmap[r.id]) {
        e.mand.p[r.id] = (e.mand.p[r.id] || 0) + r.aantal;
        if (Math.abs(V.stukprijs(pmap[r.id], e.mand.p[r.id]) - r.stukprijs) > 0.001) e.prijzen[r.id] = r.stukprijs;
      } else if (r.type === 'pakket') {
        const huidig = data.pakketten.find((k) => k.id === r.id);
        e.mand.k[r.id] = (e.mand.k[r.id] || 0) + r.aantal;
        e.pakketDefs[r.id] = { id: r.id, code: huidig ? huidig.code : '', naam: r.naam, prijs: r.stukprijs, onderdelen: r.onderdelen, actief: true };
      } else if (r.type === 'cadeau' && !e.cadeausAutomatisch && pmap[r.id]) {
        e.handCadeaus[r.id] = (e.handCadeaus[r.id] || 0) + r.aantal;
      }
    }
    return e;
  }

  function editorCat() {
    const pakketten = data.pakketten.map((k) => editor.pakketDefs[k.id] || k);
    for (const def of Object.values(editor.pakketDefs)) if (!pakketten.some((k) => k.id === def.id)) pakketten.push(def);
    return { producten: data.producten, pakketten, cadeauTrappen: data.cadeauTrappen };
  }

  function editorBerekening() {
    const cat = editorCat();
    const km = index(cat.pakketten);
    const b = V.bereken(cat, editor.mand, { cadeaus: editor.cadeausAutomatisch, prijzen: editor.prijzen });
    for (const r of b.regels) r.auto = r.type === 'pakket' ? Number(km[r.id].prijs) : V.stukprijs(pmap[r.id], r.aantal);
    let cadeaus = b.cadeaus;
    if (!editor.cadeausAutomatisch) {
      cadeaus = Object.entries(editor.handCadeaus)
        .filter(([id, n]) => n > 0 && pmap[id])
        .map(([id, n]) => ({ type: 'cadeau', id, naam: pmap[id].naam, aantal: n, gevraagd: n, stukprijs: 0, totaal: 0, waarde: r2((Number(pmap[id].prijs) || 0) * n) }));
    }
    const alleRegels = [...b.regels, ...cadeaus];
    const afb = afboekingenVan(alleRegels);
    const korting = r2(Math.min(Math.max(0, Number(editor.korting) || 0), b.subtotaal));
    const totaal = r2(b.subtotaal - korting);
    const kost = kostVan(afb);
    return { ...b, cadeaus, alleRegels, afb, korting, totaal, kost, winst: r2(totaal - kost) };
  }

  function keyVan(r) {
    return (r.type === 'pakket' ? 'k:' : 'p:') + r.id;
  }

  function regelOpties() {
    const groepen = [];
    const pk = editorCat().pakketten;
    if (pk.length) {
      groepen.push(`<optgroup label="Voordeelpakketten">${pk.map((k) => `<option value="k:${esc(k.id)}">${esc(k.naam)} – ${euro(k.prijs)}${k.actief === false ? ' (niet actief)' : ''}</option>`).join('')}</optgroup>`);
    }
    for (const [c, label] of Object.entries(CATEGORIEEN)) {
      const ps = data.producten.filter((p) => p.categorie === c);
      if (ps.length) {
        groepen.push(`<optgroup label="${esc(label)}">${ps.map((p) => `<option value="p:${esc(p.id)}">${esc(p.naam)} – ${p.prijs == null ? 'geen prijs' : euro(p.prijs)} · ${p.verkoopbaar ? `${p.beschikbaar} te koop` : 'niet te koop'}</option>`).join('')}</optgroup>`);
      }
    }
    return groepen.join('');
  }

  const productOpties = (gekozen) => data.producten.map((p) => `<option value="${esc(p.id)}"${p.id === gekozen ? ' selected' : ''}>${esc(p.naam)}${p.verkoopbaar ? ` (${p.beschikbaar} te koop)` : ' (niet te koop)'}</option>`).join('');

  function renderEditor() {
    const e = editor;
    const b = editorBerekening();
    const km = index(editorCat().pakketten);
    const leeg = !b.regels.length;
    const regels = b.regels.map((r) => {
      const key = keyVan(r);
      const sub = r.type === 'pakket' ? onderdelenTekst(km[r.id].onderdelen) : ((pmap[r.id] && pmap[r.id].inhoudKort) || '');
      return `<tr>
        <td><strong>${esc(r.naam)}</strong>${r.type === 'pakket' ? ' <span class="label">pakket</span>' : ''}<small>${esc(sub)}</small></td>
        <td><input class="aantal-veld" type="number" min="0" step="1" inputmode="numeric" value="${r.aantal}" data-aantal="${esc(key)}" aria-label="Aantal ${esc(r.naam)}"></td>
        <td><input class="prijs-veld" type="number" min="0" step="0.01" inputmode="decimal" value="${r.handmatig ? r.stukprijs : ''}" placeholder="${esc(euro(r.auto))}" data-prijs="${esc(key)}" aria-label="Prijs per stuk ${esc(r.naam)}" title="Leeg = normale prijs/staffelprijs"></td>
        <td class="r" data-totaal="${esc(key)}">${euro(r.totaal)}</td>
        <td><button type="button" class="knop-icoon" data-actie="regel-weg" data-key="${esc(key)}" aria-label="${esc(r.naam)} verwijderen">✕</button></td>
      </tr>`;
    }).join('');

    $('#bestelling-inhoud').innerHTML = `
      <div class="venster-kop">
        <h2 id="bestelling-titel">${e.nummer ? `Bestelling #${e.nummer}` : 'Nieuwe bestelling'}</h2>
        ${statusLabel('concept')}
        <button class="sluit" type="button" data-sluit aria-label="Sluiten">✕</button>
      </div>
      <div class="bestel-raster">
        <div class="bestel-links">
          <details class="import-vak"${leeg ? ' open' : ''}>
            <summary>Bestellijst van een klant overnemen</summary>
            <p class="klein">Plak het WhatsApp-bericht, de link of alleen de bestelcode (bijv. <code>3SM-10CS-1KP</code>).</p>
            <textarea id="be-import" rows="3" placeholder="Plak hier het bericht van de klant…"></textarea>
            <button class="knop knop-klein" type="button" data-actie="importeer">Overnemen</button>
          </details>
          ${e.melding ? `<p class="melding melding-${e.melding.soort}">${esc(e.melding.tekst)}</p>` : ''}
          <div class="tabel-vak"><table class="tabel bestel-regels">
            <thead><tr><th>Artikel</th><th>Aantal</th><th>Prijs p/st</th><th class="r">Totaal</th><th></th></tr></thead>
            <tbody>${regels || '<tr><td colspan="5" class="leeg-rij">Nog geen artikelen. Voeg ze hieronder toe of neem de lijst van de klant over.</td></tr>'}</tbody>
          </table></div>
          <div class="regel-toevoegen">
            <select id="be-keuze" aria-label="Artikel kiezen">${regelOpties()}</select>
            <input id="be-aantal" type="number" min="1" step="1" value="1" aria-label="Aantal" inputmode="numeric">
            <button class="knop" type="button" data-actie="regel-erbij">Toevoegen</button>
          </div>
          <div class="cadeau-vak">
            <label class="vinkje"><input type="checkbox" id="be-auto"${e.cadeausAutomatisch ? ' checked' : ''}> Gratis cadeaus automatisch volgens de actie</label>
            <div id="be-cadeau-info"></div>
            <div id="be-handcadeaus"${e.cadeausAutomatisch ? ' hidden' : ''}></div>
          </div>
        </div>
        <div class="bestel-rechts">
          <fieldset class="formulier">
            <legend>Klant</legend>
            <label class="breed">Naam <input data-klant="naam" value="${esc(e.klant.naam)}" maxlength="120" autocomplete="off"></label>
            <label>Telefoon <input data-klant="telefoon" value="${esc(e.klant.telefoon)}" maxlength="40" inputmode="tel" autocomplete="off"></label>
            <label>E-mail <input data-klant="email" value="${esc(e.klant.email)}" maxlength="120" autocomplete="off"></label>
            <label class="breed">Notitie <textarea id="be-notitie" rows="2" maxlength="1000">${esc(e.notitie)}</textarea></label>
            <label class="breed">Extra korting (€) <input id="be-korting" type="number" min="0" step="0.01" inputmode="decimal" value="${e.korting || ''}" placeholder="0,00"></label>
          </fieldset>
          <div id="be-samenvatting"></div>
          <div id="be-waarsch"></div>
          <div class="bestel-knoppen">
            <button class="knop knop-primair knop-breed" type="button" data-actie="doordrukken">Doordrukken &amp; voorraad afboeken</button>
            <button class="knop knop-breed" type="button" data-actie="bestelling-opslaan">Opslaan als concept</button>
            <div class="knoppen-rij">
              ${e.id ? '<button class="knop knop-klein" type="button" data-actie="bestelling-print">Print</button>' : ''}
              ${e.id ? '<button class="knop knop-klein knop-gevaar" type="button" data-actie="concept-weg">Verwijderen</button>' : ''}
            </div>
          </div>
        </div>
      </div>`;
    renderHandCadeaus();
    verversEditor(b);
  }

  function renderHandCadeaus() {
    const vak = $('#be-handcadeaus');
    if (!vak) return;
    const rijen = Object.entries(editor.handCadeaus).filter(([id]) => pmap[id]).map(([id, n]) => `
      <div class="mini-rij">
        <span class="mini-naam">${esc(pmap[id].naam)}</span>
        <input type="number" min="0" step="1" value="${n}" data-handcadeau="${esc(id)}" aria-label="Aantal gratis ${esc(pmap[id].naam)}">
        <button type="button" class="knop-icoon" data-actie="handcadeau-weg" data-id="${esc(id)}" aria-label="Verwijderen">✕</button>
      </div>`).join('');
    vak.innerHTML = `${rijen || '<p class="klein">Geen cadeaus.</p>'}
      <div class="regel-toevoegen">
        <select id="be-cadeau-keuze" aria-label="Cadeau kiezen">${productOpties()}</select>
        <input id="be-cadeau-aantal" type="number" min="1" step="1" value="1" aria-label="Aantal">
        <button class="knop knop-klein" type="button" data-actie="handcadeau-erbij">Cadeau toevoegen</button>
      </div>`;
  }

  function verversEditor(b = editorBerekening()) {
    const zichtbaar = new Set();
    for (const r of b.regels) {
      const key = keyVan(r);
      zichtbaar.add(key);
      const cel = $(`[data-totaal="${CSS.escape(key)}"]`);
      if (cel) cel.textContent = euro(r.totaal);
      const prijs = $(`[data-prijs="${CSS.escape(key)}"]`);
      if (prijs) prijs.placeholder = euro(r.auto);
    }
    $$('[data-totaal]').forEach((cel) => { if (!zichtbaar.has(cel.dataset.totaal)) cel.textContent = euro(0); });

    let info;
    if (!editor.cadeausAutomatisch) {
      info = `<p class="klein">Handmatige cadeaus${b.cadeaus.length ? ` · winkelwaarde ${euro(som(b.cadeaus, (c) => c.waarde))}` : ''}${b.trap ? ` · volgens de actie zou de klant de trap van ${euro(b.trap.vanaf)} krijgen` : ''}.</p>`;
    } else if (!data.cadeauTrappen.length) {
      info = '<p class="klein">Er zijn geen cadeau-acties ingesteld.</p>';
    } else {
      const lijst = b.cadeaus.length
        ? `<ul class="cadeau-lijst">${b.cadeaus.map((c) => `<li><span>${c.aantal}× ${esc(c.naam)}${c.aantal < c.gevraagd ? ` <small class="oranje">(${c.gevraagd} in de actie)</small>` : ''}</span><span class="groen">gratis</span></li>`).join('')}</ul>`
        : '';
      const kop = b.trap ? `<p><strong>Cadeautrap vanaf ${euro(b.trap.vanaf)}</strong></p>` : '';
      const volgende = b.volgende ? `<p class="klein">Nog ${euro(b.nogTeGaan)} tot de trap van ${euro(b.volgende.vanaf)}.</p>` : '';
      info = kop + lijst + volgende;
    }
    $('#be-cadeau-info').innerHTML = info;

    const voordeel = r2(b.besparing + b.cadeauWaarde + b.korting);
    $('#be-samenvatting').innerHTML = `
      <dl class="totalen">
        <div><dt>Subtotaal (${b.aantal} art.)</dt><dd>${euro(b.subtotaal)}</dd></div>
        ${b.korting ? `<div><dt>Extra korting</dt><dd>− ${euro(b.korting)}</dd></div>` : ''}
        <div class="totaal"><dt>Totaal</dt><dd>${euro(b.totaal)}</dd></div>
      </dl>
      <dl class="totalen klein-totalen">
        ${voordeel > 0 ? `<div><dt>Voordeel klant</dt><dd class="groen">${euro(voordeel)}</dd></div>` : ''}
        <div><dt>Kostprijs (incl. cadeaus)</dt><dd>${euro(b.kost)}</dd></div>
        <div><dt>Winst</dt><dd class="${b.winst < 0 ? 'rood' : ''}">${euro(b.winst)} <small>(${pct(marge(b.totaal, b.kost))})</small></dd></div>
      </dl>`;

    const w = [];
    for (const x of editorWaarschuwingen(b)) w.push(`<li class="${x.hard ? 'rood' : x.info ? '' : 'oranje'}">${esc(x.tekst)}</li>`);
    $('#be-waarsch').innerHTML = w.length ? `<ul class="waarschuwingen">${w.join('')}</ul>` : '';
  }

  function editorWaarschuwingen(b) {
    const uit = [];
    for (const a of b.afb) {
      const p = pmap[a.id];
      if (!p) continue;
      if (a.aantal > p.voorraad) uit.push({ hard: true, tekst: `${p.naam}: ${a.aantal} nodig, maar er ${p.voorraad === 1 ? 'is' : 'zijn'} er maar ${p.voorraad} op voorraad.` });
      else if (!p.verkoopbaar) uit.push({ tekst: `${p.naam} staat op ‘niet te koop’.` });
      else if (a.aantal > p.beschikbaar) {
        uit.push({ tekst: `${p.naam}: ${a.aantal} nodig, maar er ${p.beschikbaar === 1 ? 'is' : 'zijn'} er maar ${p.beschikbaar} te koop${p.verkoopLimiet != null ? ` (max. ${p.verkoopLimiet} verkopen)` : ` (reserve ${p.reserve})`}.` });
      }
    }
    for (const c of b.cadeaus) if (c.aantal < c.gevraagd) uit.push({ info: true, tekst: `Cadeau ${c.naam}: ${c.aantal} in plaats van ${c.gevraagd}, er is niet meer te koop.` });
    return uit;
  }

  function editorGewijzigd() {
    editor.gewijzigd = true;
    editor.melding = null;
  }

  function voegRegelToe() {
    const [type, id] = ($('#be-keuze').value || '').split(':');
    const n = parseInt($('#be-aantal').value, 10);
    if (!id || !(n > 0)) return toast('Kies een artikel en een aantal.', 'fout');
    editor.mand[type][id] = (editor.mand[type][id] || 0) + n;
    editorGewijzigd();
    renderEditor();
    const keuze = $('#be-keuze');
    keuze.value = `${type}:${id}`;
    keuze.focus();
  }

  async function importeer() {
    const tekst = $('#be-import').value;
    const code = V.vindCode(tekst);
    const { mand, onbekend } = code ? V.codeNaarMand(editorCat(), code) : { mand: { p: {}, k: {} }, onbekend: [] };
    if (!Object.keys(mand.p).length && !Object.keys(mand.k).length) {
      editor.melding = { soort: 'fout', tekst: 'Geen bestelcode gevonden. Plak het hele bericht van de klant, de link of de code zoals 3SM-10CS-1KP.' };
      renderEditor();
      return;
    }
    const heeftRegels = Object.keys(editor.mand.p).length || Object.keys(editor.mand.k).length;
    if (heeftRegels && !(await bevestig('Bestelling vervangen?', '<p>De artikelen die er nu in staan worden vervangen door de lijst van de klant.</p>', 'Vervangen'))) return;
    editor.mand = mand;
    editor.prijzen = {};
    editor.code = code;
    const veld = (naam) => ((tekst.match(new RegExp(`^\\s*${naam}\\s*:\\s*(.+)$`, 'im')) || [])[1] || '').trim();
    if (!editor.klant.naam && veld('Naam')) editor.klant.naam = veld('Naam').slice(0, 120);
    if (!editor.klant.telefoon && veld('Telefoon')) editor.klant.telefoon = veld('Telefoon').slice(0, 40);
    const opm = veld('Opmerking');
    if (opm && !editor.notitie.includes(opm)) editor.notitie = (editor.notitie ? editor.notitie + '\n' : '') + opm;
    editor.gewijzigd = true;
    editor.melding = onbekend.length
      ? { soort: 'fout', tekst: `Overgenomen, maar deze codes ken ik niet: ${onbekend.join(', ')}. Controleer de lijst.` }
      : { soort: 'ok', tekst: `Bestellijst overgenomen (${code}). Controleer de aantallen en druk door.` };
    renderEditor();
  }

  function regelsVoorServer(b) {
    return b.alleRegels.map((r) => (r.type === 'pakket'
      ? { type: 'pakket', id: r.id, naam: r.naam, aantal: r.aantal, stukprijs: r.stukprijs, onderdelen: r.onderdelen }
      : { type: r.type, id: r.id, aantal: r.aantal, stukprijs: r.type === 'cadeau' ? 0 : r.stukprijs }));
  }

  async function bewaarEditor() {
    const b = editorBerekening();
    if (!b.alleRegels.length) throw new Error('Voeg eerst artikelen toe aan de bestelling.');
    const r = await actie('bestelling-opslaan', {
      bestelling: {
        id: editor.id, klant: editor.klant, notitie: editor.notitie, code: editor.code,
        cadeausAutomatisch: editor.cadeausAutomatisch, korting: b.korting, regels: regelsVoorServer(b),
      },
    });
    editor.id = r.bestellingId;
    const opgeslagen = data.bestellingen.find((x) => x.id === editor.id);
    if (opgeslagen) editor.nummer = opgeslagen.nummer;
    editor.gewijzigd = false;
    return opgeslagen;
  }

  function probleemLijst(e) {
    return `<ul class="probleem-lijst">${e.data.problemen.map((p) => `<li><strong>${esc(p.naam)}</strong>: ${p.nodig} nodig · ${p.voorraad} op voorraad · ${p.beschikbaar} te koop${p.nietTeKoop ? ' · <em>niet te koop</em>' : ''}</li>`).join('')}</ul>`;
  }

  async function drukDoor(forceer) {
    try {
      await actie('bestelling-doordrukken', { id: editor.id, forceer });
    } catch (e) {
      if (e.status === 409 && e.data && e.data.problemen) {
        const lijst = probleemLijst(e);
        if (e.data.forceerbaar) {
          const ja = await bevestig('Toch doordrukken?', `<p>${esc(e.message)} De bestelling is als concept bewaard.</p>${lijst}<p>Weet je zeker dat je deze artikelen wilt verkopen?</p>`, 'Toch doordrukken');
          if (ja) return drukDoor(true);
        } else {
          await bevestig('Niet genoeg voorraad', `<p>De bestelling is als concept bewaard, maar kan niet worden doorgedrukt:</p>${lijst}`, 'OK', true);
        }
        renderEditor();
        return;
      }
      throw e;
    }
    const nr = editor.nummer;
    editor = null;
    $('#bestelling-venster').close();
    toast(`Bestelling #${nr} is doorgedrukt. De voorraad is bijgewerkt.`, 'ok');
  }

  // ── afgeronde/geannuleerde bestelling bekijken ──
  function renderBekijken(b) {
    const afb = b.afboekingen && b.afboekingen.length ? b.afboekingen : afboekingenVan(b.regels || []);
    const kost = kostVan(afb);
    const k = b.klant || {};
    $('#bestelling-inhoud').innerHTML = `
      <div class="venster-kop">
        <h2 id="bestelling-titel">Bestelling #${b.nummer}</h2>
        ${statusLabel(b.status)}
        <button class="sluit" type="button" data-sluit aria-label="Sluiten">✕</button>
      </div>
      <p class="klein">Aangemaakt ${esc(datum(b.aangemaakt, true))}${b.afgerond ? ` · doorgedrukt ${esc(datum(b.afgerond, true))}` : ''}${b.geannuleerd ? ` · geannuleerd ${esc(datum(b.geannuleerd, true))}` : ''}</p>
      <div class="bestel-raster">
        <div class="bestel-links">
          <div class="tabel-vak"><table class="tabel">
            <thead><tr><th>Artikel</th><th class="r">Aantal</th><th class="r">Prijs p/st</th><th class="r">Totaal</th></tr></thead>
            <tbody>${(b.regels || []).map((r) => `<tr>
              <td><strong>${esc(r.naam)}</strong>${r.type === 'cadeau' ? ' <span class="label label-actie">gratis</span>' : ''}${r.type === 'pakket' ? `<small>${esc(onderdelenTekst(r.onderdelen))}</small>` : ''}</td>
              <td class="r">${r.aantal}</td><td class="r">${r.type === 'cadeau' ? '—' : euro(r.stukprijs)}</td><td class="r">${euro(r.totaal)}</td>
            </tr>`).join('')}</tbody>
          </table></div>
          <h3>${b.status === 'afgerond' ? 'Afgeboekt van de voorraad' : 'Producten'}</h3>
          <ul class="afboek-lijst">${afb.map((a) => `<li><strong>${a.aantal}×</strong> ${esc(naamVan(a.id))}</li>`).join('')}</ul>
        </div>
        <div class="bestel-rechts">
          <div class="blok">
            <h3>Klant</h3>
            <p>${esc(k.naam || '—')}${k.telefoon ? `<br>${esc(k.telefoon)}` : ''}${k.email ? `<br>${esc(k.email)}` : ''}</p>
            ${b.notitie ? `<p class="klein notitie">${esc(b.notitie)}</p>` : ''}
            ${b.code ? `<p class="klein">Bestelcode: <code>${esc(b.code)}</code></p>` : ''}
          </div>
          <dl class="totalen">
            <div><dt>Subtotaal</dt><dd>${euro(b.subtotaal)}</dd></div>
            ${b.korting ? `<div><dt>Extra korting</dt><dd>− ${euro(b.korting)}</dd></div>` : ''}
            <div class="totaal"><dt>Totaal</dt><dd>${euro(b.totaal)}</dd></div>
          </dl>
          <dl class="totalen klein-totalen">
            <div><dt>Kostprijs</dt><dd>${euro(kost)}</dd></div>
            <div><dt>Winst</dt><dd>${euro(b.totaal - kost)} <small>(${pct(marge(b.totaal, kost))})</small></dd></div>
          </dl>
          <div class="bestel-knoppen">
            <button class="knop knop-breed" type="button" data-actie="bestelling-print">Print pakbon</button>
            ${b.status === 'afgerond' ? `
              <button class="knop knop-breed" type="button" data-actie="naar-concept" data-id="${esc(b.id)}">Terugzetten naar concept om aan te passen</button>
              <button class="knop knop-breed knop-gevaar" type="button" data-actie="bestelling-annuleren" data-id="${esc(b.id)}">Annuleren (voorraad terugboeken)</button>` : ''}
          </div>
        </div>
      </div>`;
    $('#bestelling-venster').dataset.bekijk = b.id;
  }

  function printBestelling(b) {
    const i = data.instellingen || {};
    const afb = b.afboekingen && b.afboekingen.length ? b.afboekingen : afboekingenVan(b.regels || []);
    const k = b.klant || {};
    $('#print-vak').innerHTML = `
      <h1>Bestelling #${b.nummer}${i.winkelnaam ? ' – ' + esc(i.winkelnaam) : ''}</h1>
      <p><strong>${esc(k.naam || '')}</strong>${k.telefoon ? ' · ' + esc(k.telefoon) : ''}${k.email ? ' · ' + esc(k.email) : ''}<br>
        ${esc(datum(b.afgerond || b.aangemaakt, true))} · ${esc(STATUS[b.status] || b.status)}</p>
      ${b.notitie ? `<p>${esc(b.notitie)}</p>` : ''}
      <table>
        <thead><tr><th>Aantal</th><th>Artikel</th><th>Prijs p/st</th><th>Totaal</th></tr></thead>
        <tbody>${(b.regels || []).map((r) => `<tr><td>${r.aantal}×</td><td>${esc(r.naam)}${r.type === 'cadeau' ? ' (gratis)' : ''}${r.type === 'pakket' ? `<br><small>${esc(onderdelenTekst(r.onderdelen))}</small>` : ''}</td><td>${r.type === 'cadeau' ? '—' : euro(r.stukprijs)}</td><td>${euro(r.totaal)}</td></tr>`).join('')}</tbody>
        <tfoot>
          ${b.korting ? `<tr><td colspan="3">Subtotaal</td><td>${euro(b.subtotaal)}</td></tr><tr><td colspan="3">Korting</td><td>− ${euro(b.korting)}</td></tr>` : ''}
          <tr><th colspan="3">Totaal</th><th>${euro(b.totaal)}</th></tr>
        </tfoot>
      </table>
      <h2>Paklijst</h2>
      <table><tbody>${afb.map((a) => `<tr><td class="vinkvak">☐</td><td>${a.aantal}×</td><td>${esc(naamVan(a.id))}</td></tr>`).join('')}</tbody></table>
      ${i.afhaalinfo ? `<p>${esc(i.afhaalinfo)}</p>` : ''}
      ${i.voettekst ? `<p><small>${esc(i.voettekst)}</small></p>` : ''}`;
    window.print();
  }

  // ───────────────────────── aanbiedingen ─────────────────────────
  function pakketInfo(k) {
    const los = V.losprijs(k, pmap);
    const kost = kostVan(k.onderdelen);
    const prijs = Number(k.prijs) || 0;
    return `Los <strong>${euro(los)}</strong> · klant bespaart <strong>${euro(los - prijs)}</strong> (${pct(los ? (los - prijs) / los : null)})
      · kostprijs ${euro(kost)} · winst <strong class="${prijs - kost < 0 ? 'rood' : ''}">${euro(prijs - kost)}</strong> (${pct(marge(prijs, kost))})
      · nog <strong>${V.pakketBeschikbaar(k, pmap)}×</strong> te maken`;
  }

  function trapInfo(t) {
    const waarde = V.trapWaarde(t, pmap);
    const kost = kostVan(t.items);
    const vanaf = Number(t.vanaf) || 0;
    return `Winkelwaarde <strong>${euro(waarde)}</strong> (${pct(vanaf ? waarde / vanaf : null)} van het bedrag) · kostprijs <strong>${euro(kost)}</strong> (${pct(vanaf ? kost / vanaf : null)})`;
  }

  function renderAanbiedingen() {
    if (!aanbod) return;
    $('#aanbiedingen-status').hidden = !aanbodGewijzigd;
    $('#pakket-editor').innerHTML = aanbod.pakketten.map((k, i) => `
      <div class="aanbod-kaart${k.actief ? '' : ' inactief'}" data-pakket="${i}">
        <div class="formulier">
          <label class="breed">Naam <input data-veld="naam" value="${esc(k.naam)}" maxlength="80"></label>
          <label>Bestelcode <input data-veld="code" value="${esc(k.code)}" maxlength="5" class="hoofdletters"></label>
          <label>Prijs (€) <input data-veld="prijs" type="number" min="0" step="0.01" value="${esc(k.prijs)}"></label>
          <label class="vinkje"><input data-veld="actief" type="checkbox"${k.actief ? ' checked' : ''}> In de winkel</label>
          <label class="breed">Omschrijving <textarea data-veld="omschrijving" rows="2" maxlength="500">${esc(k.omschrijving)}</textarea></label>
        </div>
        <div class="onderdelen">
          <span class="veld-kop">Inhoud</span>
          ${k.onderdelen.map((o, j) => `
            <div class="mini-rij">
              <input type="number" min="1" step="1" value="${esc(o.aantal)}" data-onderdeel="${j}" data-veld="aantal" aria-label="Aantal">
              <select data-onderdeel="${j}" data-veld="id" aria-label="Product">${productOpties(o.id)}</select>
              <button type="button" class="knop-icoon" data-actie="onderdeel-weg" data-j="${j}" aria-label="Verwijderen">✕</button>
            </div>`).join('')}
          <button type="button" class="knop knop-klein" data-actie="onderdeel-erbij">+ Product</button>
        </div>
        <p class="aanbod-info" data-info>${pakketInfo(k)}</p>
        <button type="button" class="knop knop-klein knop-gevaar" data-actie="pakket-weg">Pakket verwijderen</button>
      </div>`).join('') || '<p class="klein">Nog geen pakketten.</p>';

    $('#trap-editor').innerHTML = aanbod.cadeauTrappen.map((t, i) => `
      <div class="aanbod-kaart" data-trap="${i}">
        <label class="trap-vanaf">Vanaf (€) <input data-veld="vanaf" type="number" min="1" step="1" value="${esc(t.vanaf)}"></label>
        <div class="onderdelen">
          <span class="veld-kop">Gratis</span>
          ${t.items.map((o, j) => `
            <div class="mini-rij">
              <input type="number" min="1" step="1" value="${esc(o.aantal)}" data-onderdeel="${j}" data-veld="aantal" aria-label="Aantal">
              <select data-onderdeel="${j}" data-veld="id" aria-label="Product">${productOpties(o.id)}</select>
              <button type="button" class="knop-icoon" data-actie="item-weg" data-j="${j}" aria-label="Verwijderen">✕</button>
            </div>`).join('')}
          <button type="button" class="knop knop-klein" data-actie="item-erbij">+ Cadeau</button>
        </div>
        <p class="aanbod-info" data-info>${trapInfo(t)}</p>
        <button type="button" class="knop knop-klein knop-gevaar" data-actie="trap-weg">Trap verwijderen</button>
      </div>`).join('') || '<p class="klein">Nog geen cadeau-acties.</p>';
  }

  function aanbodInvoer(el) {
    const kaart = el.closest('[data-pakket],[data-trap]');
    if (!kaart || !el.dataset.veld) return;
    const isPakket = 'pakket' in kaart.dataset;
    const obj = isPakket ? aanbod.pakketten[kaart.dataset.pakket] : aanbod.cadeauTrappen[kaart.dataset.trap];
    const veld = el.dataset.veld;
    const waarde = el.type === 'checkbox' ? el.checked : el.value;
    if (el.dataset.onderdeel != null) {
      const rij = (isPakket ? obj.onderdelen : obj.items)[el.dataset.onderdeel];
      rij[veld] = veld === 'aantal' ? Math.max(0, parseInt(waarde, 10) || 0) : waarde;
    } else if (veld === 'prijs' || veld === 'vanaf') {
      obj[veld] = waarde === '' ? '' : Number(waarde);
    } else if (veld === 'code') {
      obj.code = waarde.toUpperCase();
    } else {
      obj[veld] = waarde;
    }
    if (veld === 'actief') kaart.classList.toggle('inactief', !waarde);
    $('[data-info]', kaart).innerHTML = isPakket ? pakketInfo(obj) : trapInfo(obj);
    aanbodGewijzigd = true;
    $('#aanbiedingen-status').hidden = false;
  }

  function aanbodStructuur(actieNaam, el) {
    const kaart = el.closest('[data-pakket],[data-trap]');
    const eerste = (data.producten.find((p) => p.verkoopbaar) || data.producten[0] || {}).id;
    if (!eerste) return toast('Voeg eerst producten toe.', 'fout');
    switch (actieNaam) {
      case 'pakket-toevoegen':
        aanbod.pakketten.push({ id: '', code: '', naam: 'Nieuw pakket', omschrijving: '', prijs: 0, actief: false, onderdelen: [{ id: eerste, aantal: 1 }] });
        break;
      case 'trap-toevoegen': {
        const hoogste = aanbod.cadeauTrappen.reduce((m, t) => Math.max(m, Number(t.vanaf) || 0), 0);
        aanbod.cadeauTrappen.push({ vanaf: hoogste + 100, items: [{ id: eerste, aantal: 1 }] });
        break;
      }
      case 'pakket-weg':
        aanbod.pakketten.splice(Number(kaart.dataset.pakket), 1);
        break;
      case 'trap-weg':
        aanbod.cadeauTrappen.splice(Number(kaart.dataset.trap), 1);
        break;
      case 'onderdeel-erbij':
        aanbod.pakketten[kaart.dataset.pakket].onderdelen.push({ id: eerste, aantal: 1 });
        break;
      case 'onderdeel-weg':
        aanbod.pakketten[kaart.dataset.pakket].onderdelen.splice(Number(el.dataset.j), 1);
        break;
      case 'item-erbij':
        aanbod.cadeauTrappen[kaart.dataset.trap].items.push({ id: eerste, aantal: 1 });
        break;
      case 'item-weg':
        aanbod.cadeauTrappen[kaart.dataset.trap].items.splice(Number(el.dataset.j), 1);
        break;
      default:
        return;
    }
    aanbodGewijzigd = true;
    renderAanbiedingen();
  }

  async function bewaarAanbod() {
    await actie('aanbiedingen-opslaan', { pakketten: aanbod.pakketten, cadeauTrappen: aanbod.cadeauTrappen });
    aanbodGewijzigd = false;
    aanbod = kopie({ pakketten: data.pakketten, cadeauTrappen: data.cadeauTrappen });
    renderAanbiedingen();
    toast('Aanbiedingen opgeslagen. Ze staan direct in de winkel.', 'ok');
  }

  // ───────────────────────── logboek ─────────────────────────
  function renderLogboek() {
    const keuze = $('#logboek-product');
    const gekozen = keuze.value;
    keuze.innerHTML = '<option value="">Alle producten</option>' + data.producten.map((p) => `<option value="${esc(p.id)}">${esc(p.naam)}</option>`).join('');
    keuze.value = gekozen && pmap[gekozen] ? gekozen : '';
    const reden = $('#logboek-reden').value;
    const nummers = Object.fromEntries(data.bestellingen.map((b) => [b.id, b.nummer]));
    const lijst = data.mutaties
      .filter((m) => (!keuze.value || m.productId === keuze.value) && (!reden || m.reden === reden))
      .slice(-500)
      .reverse();
    $('#logboek-tabel').innerHTML = `
      <thead><tr><th>Datum</th><th>Product</th><th class="r">Aantal</th><th>Soort</th><th>Notitie</th></tr></thead>
      <tbody>${lijst.map((m) => `<tr>
        <td>${esc(datum(m.datum))}</td>
        <td>${esc(naamVan(m.productId))}</td>
        <td class="r"><strong class="${m.aantal < 0 ? 'rood' : 'groen'}">${m.aantal > 0 ? '+' : ''}${m.aantal}</strong></td>
        <td>${esc(REDEN[m.reden] || m.reden)}</td>
        <td>${m.bestellingId && nummers[m.bestellingId] ? `<button type="button" class="link-knop" data-actie="bestelling-open" data-id="${esc(m.bestellingId)}">${esc(m.notitie || `Bestelling #${nummers[m.bestellingId]}`)}</button>` : esc(m.notitie || '')}</td>
      </tr>`).join('') || '<tr><td colspan="5" class="leeg-rij">Nog geen voorraadmutaties.</td></tr>'}</tbody>`;
  }

  // ───────────────────────── instellingen ─────────────────────────
  function vulInstellingen() {
    if (!data) return;
    const f = $('#instellingen-form');
    const i = data.instellingen || {};
    for (const k of ['winkelnaam', 'ondertitel', 'intro', 'whatsapp', 'email', 'afhaalinfo', 'voettekst']) f.elements[k].value = i[k] || '';
    const a = $('#account-form');
    if (!a.elements.gebruiker.value) a.elements.gebruiker.value = gebruiker;
  }

  async function bewaarInstellingen(e) {
    e.preventDefault();
    const f = e.target;
    const instellingen = {};
    for (const k of ['winkelnaam', 'ondertitel', 'intro', 'whatsapp', 'email', 'afhaalinfo', 'voettekst']) instellingen[k] = f.elements[k].value;
    await veilig(async () => {
      await actie('instellingen-opslaan', { instellingen });
      vulInstellingen();
      toast('Instellingen opgeslagen.', 'ok');
    });
  }

  async function bewaarAccount(e) {
    e.preventDefault();
    const f = e.target;
    const nieuw = f.elements.nieuw.value;
    if (nieuw.length < 10) return toast('Kies een wachtwoord van minstens 10 tekens.', 'fout');
    if (nieuw !== f.elements.herhaal.value) return toast('De nieuwe wachtwoorden zijn niet gelijk.', 'fout');
    await veilig(async () => {
      const r = await api('/api/admin/wachtwoord', { huidig: f.elements.huidig.value, gebruiker: f.elements.gebruiker.value.trim(), nieuw });
      gebruiker = r.gebruiker;
      f.reset();
      f.elements.gebruiker.value = gebruiker;
      $('#uitloggen').title = `Uitloggen (${gebruiker})`;
      toast('Je login is gewijzigd.', 'ok');
    });
  }

  async function zetBackupTerug(e) {
    const bestand = e.target.files[0];
    e.target.value = '';
    if (!bestand) return;
    let state;
    try {
      state = JSON.parse(await bestand.text());
    } catch (err) {
      return toast('Dit bestand is geen geldige back-up.', 'fout');
    }
    const n = Array.isArray(state.producten) ? state.producten.length : 0;
    const b = Array.isArray(state.bestellingen) ? state.bestellingen.length : 0;
    if (!(await bevestig('Back-up terugzetten?', `<p>Alle huidige gegevens worden vervangen door <strong>${esc(bestand.name)}</strong> (${n} producten, ${b} bestellingen). Dit kun je niet ongedaan maken, behalve met een andere back-up.</p>`, 'Terugzetten'))) return;
    await veilig(async () => {
      aanbodGewijzigd = false;
      await actie('backup-terugzetten', { state });
      vulInstellingen();
      toast('Back-up is teruggezet.', 'ok');
    });
  }

  // ───────────────────────── meldingen ─────────────────────────
  function toast(tekst, soort = '') {
    const el = document.createElement('div');
    el.className = 'toast' + (soort ? ' toast-' + soort : '');
    el.setAttribute('role', soort === 'fout' ? 'alert' : 'status');
    el.textContent = tekst;
    const vak = $('#toasts');
    const doel = $$('dialog[open]').filter((d) => d.id !== 'bevestig').pop() || document.body; // boven een open venster tonen
    if (vak.parentElement !== doel) doel.appendChild(vak);
    vak.appendChild(el);
    setTimeout(() => el.classList.add('weg'), soort === 'fout' ? 6000 : 3500);
    setTimeout(() => el.remove(), soort === 'fout' ? 6500 : 4000);
  }

  function bevestig(titel, html, ja = 'OK', alleenOk = false) {
    const dlg = $('#bevestig');
    $('#bevestig-titel').textContent = titel;
    $('#bevestig-tekst').innerHTML = html;
    $('#bevestig-ja').textContent = ja;
    $('#bevestig-ja').classList.toggle('knop-gevaar', /verwijder|weggooien|annuleren|terugzetten|vervangen/i.test(ja));
    $('#bevestig-ja').classList.toggle('knop-primair', !/verwijder|weggooien|annuleren|terugzetten|vervangen/i.test(ja));
    $('#bevestig-ja').previousElementSibling.hidden = alleenOk;
    dlg.returnValue = '';
    dlg.showModal();
    return new Promise((klaar) => dlg.addEventListener('close', () => klaar(dlg.returnValue === 'ja'), { once: true }));
  }

  // ───────────────────────── events ─────────────────────────
  async function klik(e) {
    const sluit = e.target.closest('[data-sluit]');
    if (sluit) {
      const dlg = sluit.closest('dialog');
      if (dlg && dlg.id === 'bestelling-venster') return sluitBestelling();
      if (dlg) dlg.close();
      return;
    }
    const tabKnop = e.target.closest('[data-tab]');
    if (tabKnop) return kiesTab(tabKnop.dataset.tab);
    const filter = e.target.closest('#bestelling-filter [data-status]');
    if (filter) {
      bestelFilter = filter.dataset.status;
      return renderBestellingen();
    }
    const el = e.target.closest('[data-actie]');
    if (!el) return;
    const id = el.dataset.id;
    switch (el.dataset.actie) {
      case 'nieuw-product': return openProduct(null);
      case 'product-bewerk': return openProduct(id);
      case 'voorraad-aanpassen': return openVoorraad(id);
      case 'naar-voorraad': {
        const pid = productId;
        $('#product-venster').close();
        return openVoorraad(pid);
      }
      case 'product-verwijderen': return verwijderProduct();
      case 'staffel-erbij': $('#staffels').insertAdjacentHTML('beforeend', staffelRij()); return $('#staffels [data-staffel]:last-child input').focus();
      case 'video-erbij': $('#videos').insertAdjacentHTML('beforeend', videoRij()); return $('#videos [data-video]:last-child input').focus();
      case 'rij-weg': return el.parentElement.remove();

      case 'nieuwe-bestelling': return openBestelling(null);
      case 'bestelling-open': return openBestelling(id);
      case 'regel-erbij': return voegRegelToe();
      case 'regel-weg': {
        const [type, rid] = el.dataset.key.split(':');
        delete editor.mand[type][rid];
        delete editor.prijzen[rid];
        editorGewijzigd();
        return renderEditor();
      }
      case 'importeer': return veilig(importeer);
      case 'handcadeau-erbij': {
        const cid = $('#be-cadeau-keuze').value;
        const n = parseInt($('#be-cadeau-aantal').value, 10);
        if (!cid || !(n > 0)) return;
        editor.handCadeaus[cid] = (editor.handCadeaus[cid] || 0) + n;
        editorGewijzigd();
        renderHandCadeaus();
        return verversEditor();
      }
      case 'handcadeau-weg':
        delete editor.handCadeaus[id];
        editorGewijzigd();
        renderHandCadeaus();
        return verversEditor();
      case 'bestelling-opslaan':
        return veilig(async () => {
          await bewaarEditor();
          renderEditor();
          toast(`Bestelling #${editor.nummer} is als concept opgeslagen.`, 'ok');
        });
      case 'doordrukken':
        return veilig(async () => {
          const b = editorBerekening();
          if (!b.alleRegels.length) throw new Error('Voeg eerst artikelen toe aan de bestelling.');
          if (!(await bevestig(`Bestelling ${editor.nummer ? '#' + editor.nummer + ' ' : ''}doordrukken?`,
            `<p>${b.aantal} artikel${b.aantal === 1 ? '' : 'en'}${b.cadeaus.length ? ` + ${b.cadeaus.reduce((t, c) => t + c.aantal, 0)} gratis` : ''} voor <strong>${euro(b.totaal)}</strong>${editor.klant.naam ? ` aan ${esc(editor.klant.naam)}` : ''}. De voorraad wordt direct afgeboekt.</p>`,
            'Doordrukken'))) return;
          await bewaarEditor();
          await drukDoor(false);
        });
      case 'concept-weg':
        if (!(await bevestig('Concept verwijderen?', `<p>Bestelling #${editor.nummer} wordt verwijderd. De voorraad verandert niet.</p>`, 'Verwijderen'))) return;
        return veilig(async () => {
          await actie('bestelling-annuleren', { id: editor.id });
          editor = null;
          $('#bestelling-venster').close();
          toast('Concept verwijderd.', 'ok');
        });
      case 'bestelling-print':
        return veilig(async () => {
          let b;
          if (editor) b = editor.gewijzigd || !editor.id ? await bewaarEditor() : data.bestellingen.find((x) => x.id === editor.id);
          else b = data.bestellingen.find((x) => x.id === $('#bestelling-venster').dataset.bekijk);
          if (editor) renderEditor();
          if (b) printBestelling(b);
        });
      case 'naar-concept':
        if (!(await bevestig('Terug naar concept?', '<p>De afgeboekte voorraad komt terug. Daarna kun je de bestelling aanpassen en opnieuw doordrukken.</p>', 'OK'))) return;
        return veilig(async () => {
          await actie('bestelling-naar-concept', { id });
          openBestelling(id);
          toast('De bestelling is weer een concept. De voorraad is teruggeboekt.', 'ok');
        });
      case 'bestelling-annuleren':
        if (!(await bevestig('Bestelling annuleren?', '<p>Alle artikelen (ook de cadeaus) gaan terug in de voorraad. De bestelling blijft zichtbaar als geannuleerd.</p>', 'Annuleren'))) return;
        return veilig(async () => {
          await actie('bestelling-annuleren', { id });
          openBestelling(id);
          toast('Bestelling geannuleerd, voorraad teruggeboekt.', 'ok');
        });

      case 'aanbiedingen-opslaan': return veilig(bewaarAanbod);
      case 'aanbiedingen-herstel':
        aanbodGewijzigd = false;
        aanbod = kopie({ pakketten: data.pakketten, cadeauTrappen: data.cadeauTrappen });
        return renderAanbiedingen();
      default:
        return aanbodStructuur(el.dataset.actie, el);
    }
  }

  function invoer(e) {
    const el = e.target;
    if (el.id === 'voorraad-zoek' || el.id === 'voorraad-filter') return renderVoorraad();
    if (el.id === 'bestelling-zoek') return renderBestellingen();
    if (el.id === 'logboek-product' || el.id === 'logboek-reden') return renderLogboek();
    if (el.closest('#pakket-editor, #trap-editor')) return aanbodInvoer(el);
    if (el.closest('#product-form')) {
      if (el.dataset.v === 'id') {
        const img = $('img', el.closest('[data-video]'));
        const vid = V.youtubeId(el.value);
        img.hidden = !vid;
        if (vid) img.src = `https://i.ytimg.com/vi/${vid}/mqdefault.jpg`;
      }
      if (el.classList.contains('hoofdletters')) {
        const pos = el.selectionStart;
        el.value = el.value.toUpperCase();
        el.setSelectionRange(pos, pos);
      }
      return kostUitleg();
    }
    if (el.closest('#voorraad-form')) return voorraadUitleg();
    if (!editor || !el.closest('#bestelling-venster')) return;
    if (el.dataset.aantal) {
      const [type, id] = el.dataset.aantal.split(':');
      const n = parseInt(el.value, 10);
      if (n > 0) editor.mand[type][id] = n;
      else if (el.value !== '') editor.mand[type][id] = 0;
    } else if (el.dataset.prijs) {
      const id = el.dataset.prijs.split(':')[1];
      if (el.value === '') delete editor.prijzen[id];
      else editor.prijzen[id] = Math.max(0, Number(el.value) || 0);
    } else if (el.dataset.klant) {
      editor.klant[el.dataset.klant] = el.value;
      editor.gewijzigd = true;
      return;
    } else if (el.id === 'be-notitie') {
      editor.notitie = el.value;
      editor.gewijzigd = true;
      return;
    } else if (el.id === 'be-korting') {
      editor.korting = el.value;
    } else if (el.dataset.handcadeau) {
      editor.handCadeaus[el.dataset.handcadeau] = Math.max(0, parseInt(el.value, 10) || 0);
    } else if (el.id === 'be-auto') {
      return;
    } else {
      return;
    }
    editor.gewijzigd = true;
    verversEditor();
  }

  function wijziging(e) {
    const el = e.target;
    if (!editor || !el.closest('#bestelling-venster')) return;
    if (el.id === 'be-auto') {
      if (!el.checked) {
        // overstappen op handmatig: neem de huidige automatische cadeaus over
        const b = editorBerekening();
        editor.handCadeaus = Object.fromEntries(b.cadeaus.map((c) => [c.id, c.aantal]));
      }
      editor.cadeausAutomatisch = el.checked;
      editorGewijzigd();
      $('#be-handcadeaus').hidden = el.checked;
      renderHandCadeaus();
      return verversEditor();
    }
    if (el.dataset.aantal) {
      const [type, id] = el.dataset.aantal.split(':');
      if (!(parseInt(el.value, 10) > 0)) {
        delete editor.mand[type][id];
        delete editor.prijzen[id];
        renderEditor();
      }
    }
  }

  function koppelEvents() {
    $('#login-form').addEventListener('submit', login);
    $('#uitloggen').addEventListener('click', async () => {
      try {
        await api('/api/admin/logout', {});
      } catch (e) { /* toch uitloggen */ }
      data = null;
      toonLogin('Je bent uitgelogd.');
    });
    document.addEventListener('click', (e) => { klik(e); });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && e.target.matches('tr.klikbaar')) e.target.click();
      if (e.key === 'Enter' && e.target.id === 'be-aantal') voegRegelToe();
    });
    document.addEventListener('input', invoer);
    document.addEventListener('change', wijziging);
    $('#product-form').addEventListener('submit', bewaarProduct);
    $('#voorraad-form').addEventListener('submit', bewaarVoorraad);
    $('#voorraad-form').addEventListener('change', voorraadUitleg);
    $('#instellingen-form').addEventListener('submit', bewaarInstellingen);
    $('#account-form').addEventListener('submit', bewaarAccount);
    $('#backup-bestand').addEventListener('change', zetBackupTerug);
    $('#bestelling-venster').addEventListener('cancel', (e) => {
      e.preventDefault();
      sluitBestelling();
    });
    window.addEventListener('hashchange', () => { if (data) kiesTab(location.hash.slice(1)); });
    window.addEventListener('beforeunload', (e) => {
      if ((editor && editor.gewijzigd) || aanbodGewijzigd) {
        e.preventDefault();
        e.returnValue = '';
      }
    });
    // gegevens verversen als je terugkomt in het tabblad (bijv. na een bestelling op je telefoon)
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible' && data && !$('dialog[open]')) laadData().catch(() => {});
    });
  }

  async function start() {
    koppelEvents();
    try {
      const s = await api('/api/admin/sessie');
      if (s.ingelogd) {
        gebruiker = s.gebruiker || '';
        await laadData();
        toonApp();
      } else {
        toonLogin('', !s.accountIngesteld);
      }
    } catch (e) {
      toonLogin(e.message);
    }
  }

  start();
})();
