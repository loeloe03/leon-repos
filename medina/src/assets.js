// Alles zit in dit ene bestand: gecomprimeerde pakketten in <script>-blokken
import * as THREE from 'three';

const b64 = Uint8Array.fromBase64 ? s => Uint8Array.fromBase64(s) : s => { const t = atob(s), o = new Uint8Array(t.length); for (let i = 0; i < t.length; i++) o[i] = t.charCodeAt(i); return o; };
// Safari (iPhone, iPad) gaat anders om met de opties van createImageBitmap: daar een gewoon plaatje
const SAFARI = /iPhone|iPad|iPod/.test(navigator.userAgent) || /^((?!chrome|android).)*safari/i.test(navigator.userAgent);
const tick = () => new Promise(f => setTimeout(f, 0));

export class Assets {
  constructor() { this.files = new Map(); this.tx = new Map(); this.done = {}; }
  // pakket uitpakken: [u32 lengte kop][kop json {naam: [begin, lengte]}][data]
  bundle(id, prog = () => {}) { return this.done[id] ||= this.load(id, prog); }
  async load(id, prog) {
    const el = document.getElementById('pak-' + id); if (!el) throw new Error('pakket ' + id + ' ontbreekt'); const s = el.textContent.trim(), size = +el.dataset.size, out = new Uint8Array(size), N = 1 << 20; el.remove();
    const ds = new DecompressionStream('gzip'), w = ds.writable.getWriter(), rd = ds.readable.getReader(); let o = 0;
    const read = (async () => { for (;;) { const { done, value } = await rd.read(); if (done) break; out.set(value, o); o += value.length; prog(o / size * .7); } })();
    for (let i = 0; i < s.length; i += N) { await w.ready; w.write(b64(s.slice(i, i + N))); if (i % (N * 4) === 0) await tick(); } w.close(); await read;
    const hl = new DataView(out.buffer).getUint32(0, true), h = JSON.parse(new TextDecoder().decode(out.subarray(4, 4 + hl))), im = [];
    for (const [n, [a, l]] of Object.entries(h)) { const d = out.subarray(4 + hl + a, 4 + hl + a + l); if (n.endsWith('.webp')) im.push([n.slice(0, -5), d]); else this.files.set(n, d.slice().buffer); }
    let k = 0; const q = im.slice(), work = async () => { while (q.length) { const [n, d] = q.shift(); this.tx.set(n, await this.image(n, d)); prog(.7 + .3 * ++k / im.length); } }; await Promise.all([work(), work(), work()]);
  }
  async image(n, d) {
    const flat = /\/(lm|sv)$/.test(n), b = new Blob([d], { type: 'image/webp' }); let t;
    try { if (SAFARI) throw 0; const m = await createImageBitmap(b, { imageOrientation: flat ? 'none' : 'flipY', premultiplyAlpha: 'none', colorSpaceConversion: 'none' }); t = new THREE.Texture(m); t.flipY = false; }
    catch { const m = new Image(); m.src = URL.createObjectURL(b); await m.decode(); t = new THREE.Texture(m); t.flipY = !flat; t.onUpdate = () => { URL.revokeObjectURL(m.src); t.onUpdate = null; }; }
    if (flat) { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; } else { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = this.aniso || 4; } t.needsUpdate = true; return t;
  }
  buf(n) { const f = this.files.get(n); if (!f) throw new Error('mist ' + n); return f; }
  drop(n) { this.files.delete(n); }
  // zelfde plaatje, eventueel als kleur (sRGB)
  tex(n, srgb = 1) { const t = this.tx.get(n); if (!t) throw new Error('mist plaatje ' + n); if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t; }
  from(dir) { return (n, s = 1) => this.tex(dir + '/' + n, s); }
}
