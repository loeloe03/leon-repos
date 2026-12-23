// Fotostand: pose kiezen, afdrukken en bewaren
import * as THREE from 'three';
import { el, knop, ico } from './ui.js';
import { POSES } from './person.js';

const LIJST = [['Gewoon', null], ['Zakken', 'zakken'], ['Denker', 'denk'], ['Zwaai', 'zwaai'], ['Armen over elkaar', 'armen'], ['Hand op hart', 'hart']];
export async function photo(m, zee) {
  const { ui, audio } = m.app, p = m.marco; if (zee) { await m.walkTo(3.35, 24.05, -1.95); p.pose = POSES.zakken; m.orbit({ yaw: -1.78, pitch: .03, d: 2.3, h: 1.32, fov: 34, min: .55, max: 4, track: d => 1.62 - Math.max(0, d - .9) * .22 }); } else m.orbit({ yaw: m.P.yaw + .15, pitch: .03, d: 1.9, h: 1.4, fov: 34, min: .5, max: 4, track: d => 1.62 - Math.max(0, d - .9) * .22 }); p.want.smile = .6;
  const e = ui.add(el('div', 'lens')), poses = el('div', 'poses'), on = el('div', 'on'), btn = []; LIJST.forEach(([n, k], i) => { const b = knop(n, 'klein', () => { p.pose = k ? POSES[k] : null; btn.forEach(x => x.classList.toggle('goud', x === b)); }); btn.push(b); poses.append(b); }); btn[zee ? 1 : 0].classList.add('goud'); let lach = 1;
  await new Promise(f => {
    on.append(el('button', 'rond', ico('dicht'), f), el('button', 'sluiter', '', async () => {
      if (e.dataset.b) return; e.dataset.b = 1; const r = m.app.r, c = m.app.cv; m.render(r); const s = document.createElement('canvas'), W = c.width, H = c.height, k = Math.min(W, H * .82), hh = Math.min(H, k * 1.2); s.width = k; s.height = hh; s.getContext('2d').drawImage(c, (W - k) / 2, (H - hh) / 2, k, hh, 0, 0, k, hh); audio.shutter(); const fl = ui.add(el('div', 'flits')); setTimeout(() => fl.remove(), 600);
      const blob = await new Promise(g => s.toBlob(g, 'image/jpeg', .92)), url = URL.createObjectURL(blob), pol = ui.add(el('div', 'polaroid', `<img alt="foto van Marco" src="${url}"><span>${m.noem(zee ? 'Marco aan zee' : 'Marco in de medina')}</span>`)); e.style.visibility = 'hidden'; const k2 = ui.add(el('div', 'lens')), o2 = el('div', 'on'); k2.append(o2); await new Promise(g => o2.append(knop('Bewaren', 'hoofd', () => { const app = window.MedinaApp; if (app) { const f = new FileReader(); f.onload = () => ui.toast(app.foto(String(f.result).split(',')[1]) ? 'Foto staat in je galerij (map Medina)' : 'Bewaren lukt niet op deze telefoon. Maak een schermafdruk.'); f.readAsDataURL(blob); } else { const a = el('a'); a.href = url; a.download = 'marco-medina.jpg'; document.body.append(a); a.click(); a.remove(); ui.toast('Foto bewaard bij je downloads'); } g(); }, 'opslaan'), knop('Nog een', '', g, 'draai'))); pol.remove(); k2.remove(); setTimeout(() => URL.revokeObjectURL(url), 9000); e.style.visibility = ''; delete e.dataset.b; if (zee) m.done('foto');
    }), el('button', 'rond', '😄', ev => { lach = !lach; p.want.smile = lach ? .9 : .05; }));
    e.append(poses, on);
  }); e.remove(); p.pose = null;
}
