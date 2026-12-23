"""python bake_world.py <medina|riad> <uitmap> <texturen> [grootte] [kwaliteit]: bouwt, bakt en verpakt een wereld."""
import os, sys, time
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
import shapely, shapely.geometry as sg, shapely.ops as so
import bake, export
from kit import nz

LK = 6.
enc = lambda E: np.sqrt(np.clip(E/LK, 0, 1))
D6 = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1.]])


def sdf(poly, x0, z0, nx, nz_, st=.10, k=2):
    """afstand (m) tot de rand; positief binnen."""
    h = st/k; X, Z = np.meshgrid(x0+h*np.arange(nx*k), z0+h*np.arange(nz_*k)); m = shapely.contains_xy(poly, X.ravel(), Z.ravel()).reshape(X.shape); d = np.where(m, ndi.distance_transform_edt(m)-.5, -(ndi.distance_transform_edt(~m)-.5))*h; return d[::k, ::k]


def medina(out, tex, size, q):
    import medina as M
    K, obs, at = M.build(); K.layout(size); SD = nz([-.50, .66, .56]); SC = np.array([1.0, .80, .56]); ES = 4.6; spp = lambda n: max(int(n*q), 4); t0 = time.time()
    x0, z0, st = -14.2, -22.2, .10; nx, nz_ = 274, 484; walk = M.OPEN.difference(so.unary_union(obs)); s1, s2 = sdf(walk, x0, z0, nx, nz_), sdf(M.OPEN.union(M.CAFE), x0, z0, nx, nz_)
    reach = M.OPEN.union(M.CAFE); gx, gz = np.meshgrid(np.arange(x0, x0+27.5, 1.), np.arange(z0, z0+48.5, 1.)); ok = shapely.dwithin(reach, shapely.points(gx.ravel(), gz.ravel()), .45); pp = np.stack([gx.ravel(), gz.ravel()], 1); gi = np.nonzero(ok)[0]; gy = lambda a: M.ground_y(a[:, 0], a[:, 1]); hs = (.35, 1.45); P = np.concatenate([np.c_[pp[gi, 0], gy(pp[gi])+h, pp[gi, 1]] for h in hs]); PP = np.repeat(P, 6, 0); PD = np.tile(D6, (len(P), 1))
    sx, sz = np.meshgrid(np.arange(x0, x0+27.3, .25), np.arange(z0, z0+48.3, .25)); sp = np.stack([sx.ravel(), sz.ravel()], 1); so_ = shapely.dwithin(reach, shapely.points(sp[:, 0], sp[:, 1]), .30); si = np.nonzero(so_)[0]; sh = (.06, .55, 1.05, 1.5, 1.95); SP = np.concatenate([np.c_[sp[si, 0], gy(sp[si])+h, sp[si, 1]] for h in sh]); print('peilpunten', len(P), len(SP))
    B = bake.Baker(K, size, tex, (np.concatenate([PP, SP]), np.concatenate([PD, np.repeat(SD[None], len(SP), 0)])), SD); bg = bake.world((0, 0, 0), (0, 0, 0), (0, 0, 0)); sun = bake.sun(SD, ES, 1.3); R = {}
    for k in 'kvp': R['sun', k] = B.run(k, ['DIRECT'], spp(24))
    import bpy
    sun.data.color = SC; W = bake.world((.20, .40, .95), (.84, .92, 1.05), (.34, .28, .20)); W.inputs[1].default_value = 1.05
    for k in 'kvp': R['ind', k] = B.run(k, ['INDIRECT'], spp(80 if k == 'k' else 110))
    sun.hide_render = True
    for k in 'kvp': R['sky', k] = B.run(k, ['DIRECT'], spp(48 if k == 'k' else 80))
    W.inputs[1].default_value = 0; lamps = [bake.point(p, (75 if p[0] > 7 or p[0] < -8 else 45)*s*s, .09, c*.45+np.array([.66, .40, .17])) for p, c, s in K.lights]
    for k in 'kvp': R['lamp', k] = B.run(k, ['DIRECT', 'INDIRECT'], spp(40))
    print('gebakken', round(time.time()-t0), 's'); I = bake.idmap(K, size)
    n = B.nk; dens = R['sun', 'k'].sum(-1); m = (R['sky', 'k']+R['ind', 'k']+R['sun', 'k']).sum(-1) > 0; E = R['ind', 'k']+R['sky', 'k']+R['lamp', 'k']; E = bake.fill(E, m, I); E = bake.blur(E, I, 1.2); NL = ndl(K, size, SD); V = np.clip(R['sun', 'k'].mean(-1)/(ES*np.maximum(NL, .04)), 0, 1); V = bake.fill(V[..., None], m & (NL > .04), I); V = bake.blur(V, I, .6)[..., 0]
    im = lambda a, f, q_: Image.fromarray((np.clip(a, 0, 1)*255+.5).astype(np.uint8)).save(f'{out}/{f}', quality=q_, method=6); im(enc(E), 'lm.webp', 86); im(V, 'sv.webp', 82)
    lf = B.leaf; nl_ = int(lf.sum()); a0 = len(PP)+len(SP)
    for k in ('ind', 'sky', 'lamp'): R[k, 'v'][lf] = R[k, 'p'][a0:a0+nl_]
    nv = B.nv@SD; vv = np.clip(R['sun', 'v'].mean(-1)/(ES*np.maximum(nv, .05)), 0, 1); vv[nv < .05] = .5; vv[lf] = np.clip(R['sun', 'p'].mean(-1)[a0+nl_:]/ES, 0, 1); L = np.c_[enc(R['ind', 'v']+R['sky', 'v']+R['lamp', 'v']), vv]; o = 0
    for p, k in B.partsv: p['l'] = L[o:o+k]; o += k
    np_ = len(PP); pe = (R['ind', 'p']+R['sky', 'p']+R['lamp', 'p'])[:np_].reshape(len(hs), len(gi), 6, 3); nr = cKDTree(pp[gi]).query(pp)[1]; pr = enc(pe[:, nr].reshape(len(hs), *gx.shape, 6, 3)); sv = np.clip(R['sun', 'p'].mean(-1)[np_:a0]/ES, 0, 1).reshape(len(sh), len(si)); n2 = cKDTree(sp[si]).query(sp)[1]; sv = sv[:, n2].reshape(len(sh), *sx.shape); sv = np.stack([ndi.gaussian_filter(a, .5) for a in sv]); u8 = lambda a: np.clip(np.round(a*255), 0, 255).astype(np.uint8); d8 = lambda d: np.clip(np.round(d*100)+128, 0, 255).astype(np.uint8)
    raw = dict(probe=(u8(pr), dict(o=[x0, z0], st=1., h=list(hs))), sun=(u8(sv), dict(o=[x0, z0], st=.25, h=list(sh))), walk=(d8(s1), dict(o=[x0, z0], st=st)), cam=(d8(s2), dict(o=[x0, z0], st=st))); fl = lambda v: [round(float(x), 3) for x in v]
    export.write(K, f'{out}/pack.bin', dict(at={k: fl(v) for k, v in at.items()}, sun=fl(SD), lamps=[[*fl(p), *fl(c), round(float(s), 2)] for p, c, s in K.lights], stair=M.STAIR), raw)


def riad(out, tex, size, q):
    """nacht: maanlicht + lantaarns staan vast in lm.webp, drie schakelbare lampen (kamer, galerij, terras) in sv.webp."""
    import riad as M
    K, at = M.build(); dyn = ('deur', 'luik', 'theeblad'); spp = lambda n: max(int(n*q), 4); t0 = time.time(); from kit import roty; put = dict(deur=(roty(-np.pi/2), np.array([-2.50, 0, -1.28])), luik=(roty(-np.pi/2), np.array([2.46, .74, -.75])), theeblad=(np.eye(3), np.array([-3.4, 1.1, -.75])))
    for p in K.p:
        if p['chunk'] in dyn: p['lm'] = None; R, t = put[p['chunk']]; p['v'], p['n'] = p['v']@R.T+t, p['n']@R.T
    K.layout(size); box = sg.box; reach = so.unary_union([box(-2.3, -2.2, 2.3, 2.2), box(-4.6, -8.5, -2.8, 2.2), box(2.85, -5.5, 7.3, 2.2), *[box(a+M.VER, b, c+M.VER, d) for a, b, c, d in ((15, -5, 25, 5), (31.8, -1.9, 36.2, 1.9), (43.4, -2.2, 48.6, 2.2), (57.2, -4.1, 58.8, 2.9))]]); x0, z0 = -5.2, -9.2; gx, gz = np.meshgrid(np.arange(x0, x0+65+M.VER, 1.), np.arange(z0, z0+15, 1.)); pp = np.stack([gx.ravel(), gz.ravel()], 1); gi = np.nonzero(shapely.dwithin(reach, shapely.points(pp[:, 0], pp[:, 1]), .3))[0]; hs = (.35, 1.45); P = np.concatenate([np.c_[pp[gi, 0], np.full(len(gi), h), pp[gi, 1]] for h in hs]); PP = np.repeat(P, 6, 0); PD = np.tile(D6, (len(P), 1)); print('peilpunten', len(P))
    B = bake.Baker(K, size, tex, (PP, PD), nz([.62, .60, .30]), dyn); W = bake.world((.030, .045, .110), (.055, .070, .125), (.030, .026, .022)); moon = bake.sun(nz([.70, .62, .34]), .42, .6); moon.data.color = (.62, .74, 1.0); keys = 'kvdp'; R = {}; L = [(g, bake.point(p, w*7.5, r, c, pat)) for p, c, w, g, pat, r in K.night]; only = lambda g: [setattr(o, 'hide_render', h != g) for h, o in L]
    only(0)
    for k in keys: R[0, k] = B.run(k, ['DIRECT'], spp(70 if k == 'k' else 90))+B.run(k, ['INDIRECT'], spp(70 if k == 'k' else 90))
    W.inputs[1].default_value = 0; moon.hide_render = True
    for g in (1, 2, 3):
        only(g)
        for k in keys: R[g, k] = B.run(k, ['DIRECT', 'INDIRECT'], spp(60 if k == 'k' else 80))
    print('gebakken', round(time.time()-t0), 's'); I = bake.idmap(K, size); m = sum(R[g, 'k'].sum(-1) for g in range(4)) > 0; fx = lambda a, s: bake.blur(bake.fill(a, m, I), I, s); lamp = lambda E, g: np.clip(E@[.2126, .7152, .0722]/LAMPK[g], 0, 1)**.5
    im = lambda a, f, q_: Image.fromarray((np.clip(a, 0, 1)*255+.5).astype(np.uint8)).save(f'{out}/{f}', quality=q_, method=6); im(enc(fx(R[0, 'k'], .75)*NK), 'lm.webp', 88); im(np.stack([lamp(fx(R[g, 'k'], .55), g-1) for g in (1, 2, 3)], -1), 'sv.webp', 88)
    for k, parts in (('v', B.partsv), ('d', B.partsd)):
        a = np.c_[enc(R[0, k]*NK), np.ones(len(R[0, k]))]; b = np.c_[np.stack([lamp(R[g, k], g-1) for g in (1, 2, 3)], 1), np.ones(len(a))]
        if k == 'v': lf = B.leaf; n0, n1 = len(PP), len(PP)+int(lf.sum()); a[lf, :3] = enc(R[0, 'p'][n0:n1]*NK); b[lf, :3] = np.stack([lamp(R[g, 'p'][n0:n1], g-1) for g in (1, 2, 3)], 1)
        o = 0
        for p, n in parts: p['l'], p['l2'] = a[o:o+n], b[o:o+n]; o += n
    for p in K.p:
        if p['chunk'] in dyn: R_, t = put[p['chunk']]; p['v'], p['n'] = (p['v']-t)@R_, p['n']@R_
    nr = cKDTree(pp[gi]).query(pp)[1]; u8 = lambda a: np.clip(np.round(a*255), 0, 255).astype(np.uint8); pr = lambda E: E[:len(PP)].reshape(len(hs), len(gi), 6, -1)[:, nr].reshape(len(hs), *gx.shape, 6, -1); raw = dict(probe=(u8(enc(pr(R[0, 'p'])*NK)), dict(o=[x0, z0], st=1., h=list(hs))), probel=(u8(np.concatenate([lamp(pr(R[g, 'p']), g-1)[..., None] for g in (1, 2, 3)], -1)), dict(o=[x0, z0], st=1., h=list(hs)))); fl = lambda v: [round(float(x), 3) for x in v]
    col = [np.mean([c for _, c, w, g, _, _ in K.night if g == k], 0) for k in (1, 2, 3)]; mean = lambda c: c/(c@[.2126, .7152, .0722]); export.write(K, f'{out}/pack.bin', dict(at={k: fl(v) for k, v in at.items()}, lampk=[fl(mean(c)*k) for c, k in zip(col, LAMPK)], lamps=[[*fl(p), *fl(c), w, g] for p, c, w, g, _, _ in K.night]), raw)


LAMPK = (4., 6., 6.); NK = 4.          # schaal van de lampen; nachtlicht krijgt meer precisie (het spel deelt door NK)


def ndl(K, size, sd):
    """n.l per texel: vlakken zijn (bijna) plat, dus per driehoek interpoleren."""
    from raster import bake as ras
    vs = [p for p in K.p if p.get('uv2') is not None]; n = np.cumsum([0]+[len(p['v']) for p in vs]); uv = np.concatenate([p['uv2'] for p in vs]); f = np.concatenate([p['f']+k for p, k in zip(vs, n)]); return ras(uv, f, (np.concatenate([p['n'] for p in vs])@sd)[:, None], size)[0][::-1, :, 0]


if __name__ == '__main__': os.makedirs(sys.argv[2], exist_ok=True); globals()[sys.argv[1]](sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 2048, float(sys.argv[5]) if len(sys.argv) > 5 else 1.)
