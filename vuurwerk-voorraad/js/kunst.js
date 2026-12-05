/*
 * VuurwerkKunst – kleine deeltjes-engine die per product een eigen,
 * geanimeerde impressie van het vuurwerk tekent op een <canvas>.
 *
 * Stijlen:  fan · ishape · duo · triple · mix · mortar · ground · fountain · duo-fountain
 * Effecten: peony · dahlia · ring · palm · willow · crackling · blink · ghost · salute · mine
 *
 * Eén gedeelde animatielus; alleen zichtbare canvassen worden bijgewerkt.
 */
(function () {
  'use strict';

  const TAU = Math.PI * 2;
  const GOUD = [255, 200, 110];
  const WIT = [255, 250, 240];
  const reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const scenes = new Set();
  let rafId = 0;
  let lastT = 0;

  const rand = (a, b) => a + Math.random() * (b - a);
  const pick = (arr) => arr[(Math.random() * arr.length) | 0];
  const clamp01 = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);

  function hexNaarRgb(hex) {
    let h = String(hex || '').replace('#', '').trim();
    if (h.length === 3) h = h.split('').map((c) => c + c).join('');
    const n = parseInt(h, 16);
    if (Number.isNaN(n) || h.length !== 6) return GOUD.slice();
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }
  function meng(a, b, t) {
    return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
  }

  function lus(t) {
    const dt = Math.min(0.05, lastT ? (t - lastT) / 1000 : 1 / 60);
    lastT = t;
    for (const s of scenes) {
      if (!s.canvas.isConnected || !s.zichtbaar || s.gepauzeerd) continue;
      s.stap(dt);
    }
    rafId = scenes.size ? requestAnimationFrame(lus) : 0;
  }
  function startLus() {
    if (!rafId && !reduceMotion) {
      lastT = 0;
      rafId = requestAnimationFrame(lus);
    }
  }

  class Scene {
    constructor(canvas, show, opties = {}) {
      this.canvas = canvas;
      this.ctx = canvas.getContext('2d');
      this.groot = !!opties.groot;
      this.maxDeeltjes = opties.groot ? 1600 : 460;
      this.zichtbaar = true;
      this.gepauzeerd = false;
      this.tijd = 0;
      this.deeltjes = [];
      this.granaten = [];
      this.flitsen = [];
      this.w = 1;
      this.h = 1;
      this.zetShow(show);
      this.meetOp();

      if ('ResizeObserver' in window) {
        this.ro = new ResizeObserver(() => this.meetOp());
        this.ro.observe(canvas);
      }
      if ('IntersectionObserver' in window) {
        this.io = new IntersectionObserver((items) => {
          for (const it of items) {
            this.zichtbaar = it.isIntersecting;
            if (this.zichtbaar) this.voorverwarm();
          }
        });
        this.io.observe(canvas);
      }
      scenes.add(this);
      if (reduceMotion) this.stilstaand();
      else startLus();
    }

    zetShow(show) {
      this.show = Object.assign({ stijl: 'fan', kleuren: ['#ffd27a'], effecten: ['peony'], tempo: 3, grootte: 1 }, show || {});
      this.kleuren = (this.show.kleuren.length ? this.show.kleuren : ['#ffd27a']).map(hexNaarRgb);
      this.effecten = this.show.effecten.length ? this.show.effecten : ['peony'];
      this.timer = 0.25;
      this.salvo = 0;
      this.salvoLengte = (rand(8, 18)) | 0;
      this.waaier = Math.random() * TAU;
      this.wissel = 0;
    }

    meetOp() {
      const r = this.canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = Math.max(1, r.width);
      const h = Math.max(1, r.height);
      if (Math.abs(w - this.w) < 0.5 && Math.abs(h - this.h) < 0.5 && this.canvas.width) return;
      this.w = w;
      this.h = h;
      this.canvas.width = Math.round(w * dpr);
      this.canvas.height = Math.round(h * dpr);
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      if (reduceMotion && w > 1) this.stilstaand();
      else if (this.groot) this.voorverwarm();
    }

    /** Eerste keer in beeld: alvast ~1 seconde vooruit rekenen, zodat de lucht nooit leeg begint. */
    voorverwarm() {
      if (this.voorgewarmd || reduceMotion || this.w < 2 || this.h < 2 || !this.canvas.isConnected) return;
      this.voorgewarmd = true;
      const stappen = this.groot ? 75 : 50;
      for (let i = 0; i < stappen; i++) this.stap(1 / 60);
    }

    vernietig() {
      scenes.delete(this);
      if (this.ro) this.ro.disconnect();
      if (this.io) this.io.disconnect();
    }

    /** Voor "reduced motion": een paar seconden vooruit rekenen en één stilstaand beeld tonen. */
    stilstaand() {
      this.deeltjes = [];
      this.granaten = [];
      this.flitsen = [];
      for (let i = 0; i < 150; i++) this.stap(1 / 60);
    }

    // ───────── simulatie ─────────
    stap(dt) {
      this.tijd += dt;
      this.planLanceringen(dt);
      this.werkBij(dt);
      this.teken(dt);
    }

    planLanceringen(dt) {
      const s = this.show;
      if (s.stijl === 'fountain') return this.fontein(dt, [0.5]);
      if (s.stijl === 'duo-fountain') return this.fontein(dt, [0.36, 0.64]);
      if (s.fontein) this.fontein(dt, [0.5], 0.45);

      this.timer -= dt;
      if (this.timer > 0) return;

      const tempo = Math.max(0.3, s.tempo || 3);
      this.timer = (1 / tempo) * rand(0.6, 1.4);
      this.salvo++;
      if (this.salvo >= this.salvoLengte) {
        // korte pauze tussen salvo's, zoals bij een echte cake
        this.salvo = 0;
        this.salvoLengte = (rand(8, 20)) | 0;
        this.timer += rand(0.7, 1.6);
      }
      this.lanceer();
    }

    lanceer() {
      const { w } = this;
      const s = this.show;
      const eff = pick(this.effecten);
      const kleur = pick(this.kleuren);

      switch (s.stijl) {
        case 'ishape':
          this.granaat(w * 0.5 + rand(-0.04, 0.04) * w, rand(-0.05, 0.05), eff, kleur);
          break;
        case 'duo': {
          this.wissel ^= 1;
          const kant = this.wissel ? -1 : 1;
          this.waaier += 0.5;
          this.granaat(w * (0.5 + 0.2 * kant), Math.sin(this.waaier) * 0.45, eff, kleur);
          break;
        }
        case 'triple': {
          const hoogte = rand(0.16, 0.36);
          [0.25, 0.5, 0.75].forEach((fx, i) => this.granaat(w * fx, (i - 1) * 0.12, eff, kleur, hoogte));
          break;
        }
        case 'mix': {
          const r = Math.random();
          if (r < 0.18) this.mijn(w * rand(0.25, 0.75), kleur);
          else if (r < 0.55) this.granaat(w * 0.5 + rand(-0.15, 0.15) * w, rand(-0.08, 0.08), eff, kleur);
          else {
            this.waaier += 0.55;
            this.granaat(w * 0.5, Math.sin(this.waaier) * 0.55, eff, kleur);
          }
          break;
        }
        case 'mortar':
          if (Math.random() < 0.3 && this.effecten.includes('mine')) this.mijn(w * rand(0.2, 0.8), kleur);
          else this.granaat(w * rand(0.25, 0.75), rand(-0.03, 0.03), 'salute', kleur, rand(0.12, 0.3), true);
          break;
        case 'ground':
          this.grondKnetter();
          break;
        case 'fan':
        default:
          this.waaier += 0.55;
          this.granaat(w * 0.5, Math.sin(this.waaier) * 0.6, eff, kleur);
      }
    }

    voeg(p) {
      if (this.deeltjes.length >= this.maxDeeltjes) return;
      p.px = p.x;
      p.py = p.y;
      p.max = p.leven;
      p.zaad = Math.random() * 10;
      this.deeltjes.push(p);
    }

    granaat(x, hoek, effect, kleur, hoogte, snel) {
      const h = this.h;
      const g = h * 1.15;
      const doelY = h * (hoogte != null ? hoogte : rand(0.14, 0.42));
      const afstand = Math.max(20, h - doelY);
      const v0 = Math.sqrt(2 * g * afstand) * (snel ? 1.05 : 1);
      this.granaten.push({
        x, y: h, px: x, py: h,
        vx: Math.sin(hoek) * v0,
        vy: -Math.cos(hoek) * v0,
        g, effect, kleur,
        staart: this.effecten.includes('tail') || !snel,
      });
    }

    mijn(x, kleur) {
      const h = this.h;
      const n = this.groot ? 60 : 32;
      for (let i = 0; i < n; i++) {
        const a = -Math.PI / 2 + rand(-0.38, 0.38);
        const sp = h * rand(1.4, 2.6);
        this.voeg({
          x, y: h, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp,
          k: 1.3, g: h * 1.1, leven: rand(0.7, 1.15), dikte: rand(1.2, 2),
          c: Math.random() < 0.3 ? GOUD : kleur, knetter: Math.random() < 0.35,
        });
      }
      this.flitsen.push({ x, y: h - 4, r: h * 0.18, leven: 0.14, max: 0.14, c: kleur });
    }

    grondKnetter() {
      const { w, h } = this;
      const x = w * rand(0.12, 0.88);
      const y = h - rand(4, 16);
      const n = this.groot ? 40 : 22;
      for (let i = 0; i < n; i++) {
        const a = -Math.PI * rand(0.05, 0.95);
        const sp = h * rand(0.15, 0.85);
        this.voeg({
          x, y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp,
          k: 3, g: h * 0.9, leven: rand(0.25, 0.6), dikte: 1.3,
          c: pick(this.kleuren), knetter: true,
        });
      }
      this.flitsen.push({ x, y, r: h * 0.12, leven: 0.1, max: 0.1, c: GOUD });
    }

    fontein(dt, posities, sterkte = 1) {
      const { w, h } = this;
      const groot = this.show.grootte || 1;
      const ademen = 0.8 + 0.25 * Math.sin(this.tijd * 1.7) + 0.08 * Math.sin(this.tijd * 7.3);
      const perSec = (this.groot ? 340 : 150) * sterkte;
      const knetter = this.effecten.includes('crackling');
      posities.forEach((fx, idx) => {
        const fase = idx * 1.3;
        let n = perSec * dt * (0.9 + 0.2 * Math.sin(this.tijd * 3 + fase));
        while (n > 0) {
          if (n < 1 && Math.random() > n) break;
          n -= 1;
          const a = -Math.PI / 2 + rand(-0.3, 0.3);
          const sp = h * rand(1.5, 2.45) * ademen * groot * (sterkte < 1 ? 0.75 : 1);
          const wit = Math.random() < 0.25;
          this.voeg({
            x: w * fx + rand(-2, 2), y: h - 2,
            vx: Math.cos(a) * sp, vy: Math.sin(a) * sp,
            k: 0.9, g: h * 1.55, leven: rand(0.55, 1.05), dikte: rand(1, 1.8),
            c: wit ? WIT : pick(this.kleuren),
            knetter: knetter && Math.random() < 0.4,
          });
        }
      });
    }

    ontplof(x, y, effect, kleur) {
      const h = this.h;
      const groot = (this.show.grootte || 1) * (this.groot ? 1.05 : 1);
      const R = h * 0.26 * groot;
      const schaal = this.groot ? 1.6 : 1;
      const tweede = pick(this.kleuren.filter((c) => c !== kleur).concat([WIT]));

      const ster = (n, opts) => {
        for (let i = 0; i < n; i++) {
          const a = (i / n) * TAU + rand(-0.06, 0.06);
          const f = opts.uniform ? 1 : rand(0.78, 1.05);
          const sp = R * opts.k * f;
          let vx = Math.cos(a) * sp;
          let vy = Math.sin(a) * sp;
          if (opts.plat) vy *= opts.plat;
          this.voeg(Object.assign({ x, y, vx, vy, g: h * 0.32 }, opts, { leven: opts.leven * rand(0.85, 1.15) }));
        }
      };

      switch (effect) {
        case 'dahlia':
          ster(Math.round(26 * schaal), { k: 2.0, leven: 1.6, dikte: 2.8, c: kleur });
          break;
        case 'ring':
          ster(Math.round(42 * schaal), { k: 2.3, leven: 1.2, dikte: 1.6, c: kleur, uniform: true, plat: rand(0.35, 0.7) });
          ster(Math.round(14 * schaal), { k: 1.1, leven: 1.0, dikte: 1.4, c: tweede });
          break;
        case 'palm':
          ster(Math.round(9 * schaal), { k: 1.7, leven: 1.9, dikte: 3.2, c: meng(kleur, GOUD, 0.55), spoor: true, g: h * 0.5 });
          break;
        case 'willow':
          ster(Math.round(48 * schaal), { k: 3.0, leven: 2.6, dikte: 1.3, c: GOUD, spoor: true, twinkel: true, g: h * 0.42 });
          break;
        case 'crackling':
          ster(Math.round(40 * schaal), { k: 2.2, leven: 0.85, dikte: 1.4, c: GOUD, knetter: true });
          break;
        case 'blink':
          ster(Math.round(46 * schaal), { k: 2.2, leven: 1.7, dikte: 1.9, c: Math.random() < 0.5 ? WIT : kleur, knipper: true });
          break;
        case 'ghost':
          ster(Math.round(50 * schaal), { k: 2.3, leven: 1.5, dikte: 1.7, c: kleur, c2: tweede });
          break;
        case 'salute':
          this.flitsen.push({ x, y, r: R * 1.1, leven: 0.18, max: 0.18, c: WIT });
          ster(Math.round(22 * schaal), { k: 2.6, leven: 0.35, dikte: 1.6, c: WIT });
          if (this.effecten.includes('crackling')) ster(Math.round(26 * schaal), { k: 1.7, leven: 0.7, dikte: 1.3, c: GOUD, knetter: true });
          return;
        case 'mine':
          this.mijn(x, kleur);
          return;
        case 'peony':
        default:
          ster(Math.round(58 * schaal), { k: 2.3, leven: 1.25, dikte: 1.7, c: kleur });
          if (Math.random() < 0.35) ster(Math.round(18 * schaal), { k: 1.1, leven: 1.0, dikte: 1.4, c: tweede });
      }
      this.flitsen.push({ x, y, r: R * 0.55, leven: 0.12, max: 0.12, c: kleur });
    }

    werkBij(dt) {
      const h = this.h;

      // opstijgende granaten
      for (let i = this.granaten.length - 1; i >= 0; i--) {
        const s = this.granaten[i];
        s.px = s.x;
        s.py = s.y;
        s.vy += s.g * dt;
        s.x += s.vx * dt;
        s.y += s.vy * dt;
        if (s.staart && Math.random() < 0.9) {
          this.voeg({
            x: s.x, y: s.y, vx: rand(-12, 12), vy: rand(5, 30),
            k: 4, g: h * 0.4, leven: rand(0.2, 0.4), dikte: 1.1, c: GOUD,
          });
        }
        if (s.vy >= -h * 0.06) {
          this.granaten.splice(i, 1);
          this.ontplof(s.x, s.y, s.effect, s.kleur);
        }
      }

      // deeltjes
      const nieuw = [];
      for (let i = this.deeltjes.length - 1; i >= 0; i--) {
        const p = this.deeltjes[i];
        p.leven -= dt;
        if (p.leven <= 0) {
          if (p.knetter) {
            const n = 2 + ((Math.random() * 3) | 0);
            for (let j = 0; j < n; j++) {
              nieuw.push({
                x: p.x + rand(-3, 3), y: p.y + rand(-3, 3), vx: rand(-25, 25), vy: rand(-25, 25),
                k: 6, g: 0, leven: rand(0.05, 0.13), dikte: rand(1.6, 2.4), c: WIT, knal: true,
              });
            }
          }
          this.deeltjes[i] = this.deeltjes[this.deeltjes.length - 1];
          this.deeltjes.pop();
          continue;
        }
        p.px = p.x;
        p.py = p.y;
        const demp = Math.exp(-p.k * dt);
        p.vx *= demp;
        p.vy = p.vy * demp + p.g * dt;
        p.x += p.vx * dt;
        p.y += p.vy * dt;
        if (p.spoor && Math.random() < 0.55) {
          nieuw.push({
            x: p.x, y: p.y, vx: rand(-6, 6), vy: rand(0, 14),
            k: 3, g: h * 0.25, leven: rand(0.25, 0.55) * (p.leven / p.max + 0.3), dikte: 1, c: GOUD, twinkel: p.twinkel,
          });
        }
      }
      for (const p of nieuw) this.voeg(p);

      for (let i = this.flitsen.length - 1; i >= 0; i--) {
        this.flitsen[i].leven -= dt;
        if (this.flitsen[i].leven <= 0) this.flitsen.splice(i, 1);
      }
    }

    teken(dt) {
      const c = this.ctx;
      const { w, h } = this;

      // vorige frame laten uitdoven (laat de CSS-achtergrond doorschijnen)
      c.globalCompositeOperation = 'destination-out';
      c.fillStyle = `rgba(0,0,0,${1 - Math.pow(0.78, dt * 60)})`;
      c.fillRect(0, 0, w, h);

      c.globalCompositeOperation = 'lighter';
      c.lineCap = 'round';

      for (const f of this.flitsen) {
        const a = clamp01(f.leven / f.max);
        const grad = c.createRadialGradient(f.x, f.y, 0, f.x, f.y, f.r);
        grad.addColorStop(0, `rgba(${f.c[0] | 0},${f.c[1] | 0},${f.c[2] | 0},${0.55 * a})`);
        grad.addColorStop(1, 'rgba(0,0,0,0)');
        c.fillStyle = grad;
        c.fillRect(f.x - f.r, f.y - f.r, f.r * 2, f.r * 2);
      }

      for (const s of this.granaten) {
        c.strokeStyle = 'rgba(255,225,170,0.95)';
        c.lineWidth = 2;
        c.beginPath();
        c.moveTo(s.px, s.py);
        c.lineTo(s.x, s.y);
        c.stroke();
      }

      const t = this.tijd;
      for (const p of this.deeltjes) {
        const leeftijd = clamp01(p.leven / p.max);
        if (p.knipper && leeftijd < 0.75 && ((p.zaad + t * 14) | 0) % 2) continue;
        let a = p.knal ? 1 : Math.pow(leeftijd, 0.7);
        if (p.twinkel) a *= 0.55 + 0.45 * Math.sin(p.zaad * 7 + t * 30);
        const kleur = p.c2 ? meng(p.c, p.c2, clamp01((0.75 - leeftijd) * 3)) : p.c;
        c.strokeStyle = `rgba(${kleur[0] | 0},${kleur[1] | 0},${kleur[2] | 0},${a.toFixed(3)})`;
        c.lineWidth = p.dikte * (p.knal ? 1 : 0.6 + 0.4 * leeftijd);
        c.beginPath();
        c.moveTo(p.px, p.py);
        c.lineTo(p.x + 0.01, p.y);
        c.stroke();
      }
      c.globalCompositeOperation = 'source-over';
    }
  }

  window.VuurwerkKunst = {
    maak: (canvas, show, opties) => new Scene(canvas, show, opties),
    reduceMotion,
  };
})();
