"""Zet de personages in elkaar: huid, haar, kleding, schoenen -> <uit>/<naam>.bin + texturen. python people.py marco"""
import os, sys, time
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
import human as H, head as HD, marco, pack, garment as G, shoes
from persons import Person
from raster import bake, pad, fbm, vnoise, smooth, normalmap

OUT = os.environ.get('OUT') or os.environ['SP']+'/build/chars'; SIM = os.environ['SP']+'/sim'; B = H.BI
lin = lambda h: HD.srgb(h)**2.2


def save(a, f, q=88): Image.fromarray((np.clip(a, 0, 1)*255+.5).astype(np.uint8)).save(f'{OUT}/{f}.webp', quality=q, method=5)


def rest_of(P, V, W):
    """bindpose -> A-pose (meters): daar liggen naden en rits recht."""
    T = np.einsum('vb,bij->vij', W, P.M); X = P.back(V)-T[:, :3, 3]; return (np.linalg.solve(T[:, :3, :3], X[..., None])[..., 0]-[0, P.g, 0])/10


def under(X, V, N, gap, reach=.03, it=4):
    """duwt punten X tot onder het oppervlak (V, N): niets prikt er nog doorheen."""
    X = X.copy(); tr = cKDTree(V)
    for _ in range(it):
        d, i = tr.query(X, k=4); w = 1/np.maximum(d, 1e-5); w /= w.sum(1, keepdims=True); n = (N[i]*w[..., None]).sum(1); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); g = (((X[:, None]-V[i])*N[i]).sum(2)).max(1); m = (d[:, 0] < reach) & (g > -gap); X[m] -= n[m]*(g[m]+gap)[:, None]
    return X


def dense(V, F, k=5):
    """punten met normaal over de driehoeken verdeeld."""
    fn = np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]]); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12); b = np.array([[i, j, k-i-j] for i in range(k+1) for j in range(k+1-i)], float)/k; return np.einsum('kb,fbd->fkd', b, V[F]).reshape(-1, 3), np.repeat(fn, len(b), 0)


def hem(V, F, inw=.012, th=.0028, rmin=20):
    """zoom: randen krijgen dikte en slaan naar binnen om."""
    DV, DN = dense(V, F)
    N = G.trinormals(V, F); e, _ = G.edges(F); nb = [[] for _ in V]
    for a, b in e: nb[a].append(b); nb[b].append(a)
    Vs, Fs, src, n = [V], [F], [np.arange(len(V))], len(V)
    for r in G.rings(F):
        if len(r) < rmin: continue
        S = set(r.tolist()); d = np.array([np.mean([V[k]-V[a] for k in nb[a] if k not in S] or [np.zeros(3)], 0) for a in r]); nn = N[r]; d -= nn*(d*nn).sum(1, keepdims=True); d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
        m = len(r); a = r; b = np.roll(r, -1); i1 = n+np.arange(m); j1 = np.roll(i1, -1); i2, j2 = i1+m, j1+m; Vs += [V[r]-nn*th, under(V[r]-nn*(th+.0008)+d*inw, DV, DN, th*.8, .02)]; src += [r, r]; n += 2*m
        Fs += [np.c_[b, a, i1], np.c_[b, i1, j1], np.c_[j1, i1, i2], np.c_[j1, i2, j2]]
    return np.concatenate(Vs), np.concatenate(Fs), np.concatenate(src)


def garment(P, name, pieces, ntri, res, paint, mat, occ, strength=1.0, rays=40, q=88):
    """pieces: [(V,F,W,HQ)] hoge resolutie. bakt normaal + masker naar een zuinig mesh."""
    t = time.time(); LV, LF, n = [], [], 0; tot = sum(len(p[1]) for p in pieces)
    for V, F, W, Q in pieces:
        v, f = G.decimate(V, F, ntri/tot); v, f, _ = hem(v, f); LV.append(v); LF.append(f+n); n += len(v)
    LV, LF = np.concatenate(LV), np.concatenate(LF); HV = np.concatenate([p[0] for p in pieces]); HW = np.concatenate([p[2] for p in pieces]); HQ = np.concatenate([p[3] for p in pieces]); o = np.cumsum([0]+[len(p[0]) for p in pieces]); HF = np.concatenate([p[1]+k for p, k in zip(pieces, o)])
    vm, f, uv = G.unwrap(LV, LF, res); LV = LV[vm]; col, hgt = paint
    N, c, nm = G.bake_lowpoly(LV, f, uv, HV, HF, res, col, hgt, strength, HQ=HQ); W = G.transfer(LV, HV, HW, 4); save(c, name, q); save(nm, name+'_n', 84)
    a = G.ao(LV, N, occ+[(LV, f)], rays, .22, .004); print(' ', name, len(f), 'tris', round(time.time()-t, 1), 's', flush=True)
    return (name, LV, f, N), dict(uv=uv, color=np.repeat(np.clip(.25+.75*a, 0, 1)[:, None], 3, 1), W=W, mat=mat)


def load(P, n):
    z = np.load(f'{SIM}/{P.name}_{n}.npz'); return soften(z['V'], z['F'].astype(int)), z['F'].astype(int), z['W'], z


def soften(V, F, it=14):
    """dichtgeknepen plooien openen: alleen waar het oppervlak scherp omslaat."""
    e, _ = G.edges(F); n = len(V); deg = np.maximum(np.bincount(e.ravel(), minlength=n), 1)[:, None]; bd = np.unique(np.concatenate([r for r in G.rings(F)])); V = V.copy(); fn = np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]]); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    for k in range(it):
        N = G.trinormals(V, F); fn = np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]]); fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12); m = np.ones(n)
        for a in range(3): np.minimum.at(m, F[:, a], (fn*N[F[:, a]]).sum(1))
        w = np.clip((.80-m)/.35, 0, 1); ww = w.copy(); np.maximum.at(ww, e[:, 0], w[e[:, 1]]*.7); np.maximum.at(ww, e[:, 1], w[e[:, 0]]*.7); ww[bd] = 0
        s = np.zeros_like(V); np.add.at(s, e[:, 0], V[e[:, 1]]); np.add.at(s, e[:, 1], V[e[:, 0]]); V += (s/deg-V)*np.maximum(ww, .10)[:, None]*(np.arange(n)[:, None]*0+1)*.6*np.where(np.isin(np.arange(n), bd), 0, 1)[:, None]
    return V


def armfn(P):
    j = P.jr(); e, h, s = j[B['loarmL']], j[B['handL']], j[B['uparmL']]; La = np.linalg.norm(h-e); f = (h-e)/La; Lu = np.linalg.norm(e-s); u = (e-s)/Lu
    def fn(q):
        p = np.c_[np.abs(q[:, 0]), q[:, 1:3]]; d = p-e; t = (d@f); r = d-t[:, None]*f; ax = np.cross(f, [0, 0, 1.]); ax /= np.linalg.norm(ax); ang = np.arctan2(r@ax, r@np.cross(ax, f)); ta = (p-s)@u; rd = np.minimum(np.linalg.norm(p-s-ta[:, None]*u, axis=1), np.where(t > 0, np.linalg.norm(r, axis=1), 9))
        return t, ang, ta, rd, (p[:, 0] > s[0]+.035) & (rd < .16) & (p[:, 1] > h[1]-.05)
    return fn, La, Lu, s, u


rib = lambda x, per: .5+.5*np.sin(x*2*np.pi/per)
line = lambda d, w: smooth(w, w*.35, np.abs(d))


def jacket_paint(P, hemy):
    arm, La, Lu, s0, u = armfn(P); j = P.jr(); nk = j[B['neck']]; bc = s0+u*.165; od = np.array([1., .35, 0]); od -= u*(od@u); od /= np.linalg.norm(od); bd = np.cross(u, od)
    def parts(q):
        hd = q[:, 3] > .5; x, y, z = q[:, 0], q[:, 1], q[:, 2]; t, ang, ta, rd, ia = arm(q); ia &= ~hd; bo = ~ia & ~hd; fr = z > nk[2]-.02
        zipw = np.where(hd, np.minimum(x, 1-x)*.62, np.where(fr & bo, np.abs(x), 1)); az = np.degrees(np.arctan2(np.abs(x), z)); band = bo & (y < hemy+.046); cuff = ia & (t > La-.050)
        ribz = (band & (az > 38)) | cuff; px = .112+.10*np.clip(hemy+.26-y, 0, .3)*.9; pock = np.where(bo & fr & (y > hemy+.085) & (y < hemy+.262), np.abs(np.abs(x)-px), 1)
        d = q[:, :3]-bc; bad = np.where(ia & (x > 0) & ((d@od) > 0), np.hypot(d@u, d@bd), 1); return hd, x, y, z, t, ang, ta, ia, bo, fr, zipw, az, band, cuff, ribz, pock, bad
    def seams(q):
        hd, x, y, z, t, ang, ta, ia, bo, fr, zipw, az, band, cuff, ribz, pock, bad = parts(q); s = np.zeros(len(q))
        yk = nk[1]-.105-.22*np.abs(x)**2*4; s = np.maximum(s, line(y-yk, .0022)*(bo & ~fr)); s = np.maximum(s, line(y-hemy-.047, .0022)*bo); s = np.maximum(s, line(t-La+.051, .0022)*ia); s = np.maximum(s, line(np.abs(x)-.030, .0014)*(bo & fr)*.7)
        s = np.maximum(s, line(np.abs(x)-(s0[0]+.012-.35*np.clip(s0[1]-y, 0, .1)), .0022)*(~hd & (y > s0[1]-.13))); s = np.maximum(s, line(ang-1.55, .035)*ia*.8); s = np.maximum(s, line(pock-.011, .0014)*.7); s = np.maximum(s, hd*line(q[:, 1]-.955, .012)*.8); s = np.maximum(s, hd*line(np.abs(x-.5)-.13, .0022)*.8*smooth(.95, .9, q[:, 1])); return s
    def col(p, n, q):
        hd, x, y, z, t, ang, ta, ia, bo, fr, zipw, az, band, cuff, ribz, pock, bad = parts(q); nn = fbm(p, 14, 4, 2); fi = vnoise(p, 330, 5); R = .80*(1+.030*nn+.018*fi)*(1-.30*seams(q))
        zp = np.maximum(smooth(.0088, .0076, zipw), smooth(.0062, .0052, pock)); M = np.maximum(np.maximum(ribz*1.0, zp), smooth(.0205, .0195, bad)); teeth = smooth(.0024, .0016, zipw)*rib(y+q[:, 1]*hd*.06, .0042); R = np.where(ribz, .80*(1-.35*(1-rib(np.where(cuff, ang*.032, np.arctan2(x, z)*.17), .0052))), R)
        ring = line(bad-.0165, .0016)*.8; T = np.clip(teeth*.7+ring+smooth(.0022, .0014, pock)*rib(y, .0042)*.5, 0, 1); return np.stack([R, M, T], 1)
    def hgt(p, q):
        hd, x, y, z, t, ang, ta, ia, bo, fr, zipw, az, band, cuff, ribz, pock, bad = parts(q); r = rib(np.where(cuff, ang*.032, np.arctan2(x, z)*.17), .0052); return -.0011*seams(q)+ribz*.0011*r-.0007*smooth(.0098, .0078, zipw)+.0011*smooth(.0024, .0014, zipw)-.0008*smooth(.0070, .0050, pock)+.0012*smooth(.021, .0185, bad)+.00005*vnoise(p, 300, 5)+.00035*fbm(p, 60, 2, 9)
    return col, hgt


def puffer_paint(P, hemy):
    """gewatteerde jas: horizontale banen met rimpels langs de stiksels, open rits, opstaande kraag."""
    arm, La, Lu, s0, u = armfn(P); j = P.jr(); nk = j[B['neck']]; per = .050
    def pr(q):
        kr = q[:, 3] > .5; x, y, z = q[:, 0], q[:, 1], q[:, 2]; t, ang, ta, rd, ia = arm(q); ia &= ~kr; k = np.where(ia, np.where(t > 0, t, t), y-hemy)/per; e = np.abs(k-np.round(k))*per; r = np.where(z > 0, np.abs(x)-(.052+.045*np.clip((nk[1]-y)/.55, 0, 1)), 1); r = np.where(kr, np.minimum(q[:, 0], 1-q[:, 0])*.5, np.where(ia, 1, r)); return kr, x, y, z, t, ang, ia, e, r
    def col(p, n, q):
        kr, x, y, z, t, ang, ia, e, r = pr(q); st = np.where(kr, 0, smooth(.0030, .0010, e)); rim = np.exp(-(e/.008)**2)*(.5+.5*vnoise(p*[1, .25, 1], 150, 3))*~kr; R = .80*(1+.03*fbm(p, 14, 4, 2)+.012*vnoise(p, 330, 5))*(1-.30*st)*(1-.10*rim); zp = smooth(.0100, .0085, r); knop = kr & (np.hypot((q[:, 0]-.035)*.5, (q[:, 1]-.5)*.046) < .0055); return np.stack([R, np.maximum(zp, 0)*(1-knop), knop*1.+smooth(.0022, .0014, r)*rib(np.where(kr, q[:, 1]*.046, y), .0042)*.5], 1).clip(0, 1)
    def hgt(p, q):
        kr, x, y, z, t, ang, ia, e, r = pr(q); b = np.where(kr, .3, np.sqrt(np.clip(e/(per/2), 0, 1))); w = np.exp(-(e/.011)**2)*~kr; pl = vnoise(np.c_[np.where(ia, ang*.055, np.arctan2(x, z)*.17)*150, np.round(y*20)*3.1, 0*x], 1., 6); return .0068*b*smooth(.009, .02, r)+.0011*pl*w+.0005*fbm(p, 45, 3, 9)-.0010*smooth(.011, .009, r)+.0010*smooth(.0024, .0014, r)
    return col, hgt


def polo_paint(P):
    j = P.jr(); nk = j[B['neck']]
    def col(p, n, q):
        kr = q[:, 3] > .5; x, y = q[:, 0], q[:, 1]; d = nk[1]+.01-y; pat = ~kr & (np.abs(x-.004) < .017) & (d < .15); s = np.maximum(line(np.abs(x-.004)-.017, .0016)*(d < .15), line(d-.15, .0016)*(np.abs(x-.004) < .017))*~kr; kn = ~kr & (np.minimum.reduce([np.hypot(x-.004, d-a) for a in (.062, .098, .134)]) < .0058); R = .82*(1+.02*vnoise(p, 340, 4)+.03*fbm(p, 12, 4, 3))*(1-.4*s)*(1-.25*(kr*smooth(.93, .97, q[:, 1]))); return np.stack([R, pat*.6, kn*1.], 1)
    def hgt(p, q): kr = q[:, 3] > .5; x, y = q[:, 0], q[:, 1]; d = nk[1]+.01-y; pat = ~kr & (np.abs(x-.004) < .017) & (d < .15); return .0007*pat+.00035*rib(p[:, 1]+p[:, 0], .0024)*.4+.0003*fbm(p, 50, 3, 7)
    return col, hgt


def _woord(t, g=64):
    from PIL import ImageDraw, ImageFont
    f = next((f for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',) if os.path.exists(f)), None); f = ImageFont.truetype(f, g) if f else ImageFont.load_default(); w = int(ImageDraw.Draw(Image.new('L', (9, 9))).textlength(t, font=f))+8; im = Image.new('L', (w, int(g*1.3)), 0); ImageDraw.Draw(im).text((4, 2), t, 255, font=f); return np.asarray(im)/255.


def hoodie_paint(P, hemy):
    """dikke witte hoodie: geribde boorden, buidelzak, klein woordmerk en een knoopfiguur op de borst."""
    arm, La, Lu, s0, u = armfn(P); j = P.jr(); nk = j[B['neck']]; W = _woord('MEDINA'); yb = s0[1]-.10
    def pr(q):
        hd = q[:, 3] > .5; x, y, z = q[:, 0], q[:, 1], q[:, 2]; t, ang, ta, rd, ia = arm(q); ia &= ~hd; bo = ~ia & ~hd; ribz = (bo & (y < hemy+.052)) | (ia & (t > La-.052)); ax, h_ = np.abs(x), y-hemy-.055; zak = np.maximum(np.abs(h_-.095)-.095, ax-np.interp(h_, [0, .06, .19], [.150, .150, .085])); return hd, x, y, z, t, ang, ia, bo, ribz, np.where(bo & (z > 0), zak, 1)
    def merk(x, y):
        u, v = (-x-.055)/.052, (yb-y)/.0145; i, k = (v*W.shape[0]).astype(int), ((u+.06*(1-v))*W.shape[1]).astype(int); m = (i >= 0) & (i < W.shape[0]) & (k >= 0) & (k < W.shape[1]); o = np.zeros(len(x)); o[m] = W[i[m], k[m]]; c = np.array([.092, yb-.012]); a, b = x-c[0], y-c[1]
        for dx, dy in ((0, .021), (0, -.021), (.021, 0), (-.021, 0)):
            for ex, ey in ((0, .0062), (0, -.0062), (.0062, 0), (-.0062, 0)): o = np.maximum(o, smooth(.0014, .0007, np.abs(np.hypot(a-dx-ex, b-dy-ey)-.0062)))
        return o
    def seam(q):
        hd, x, y, z, t, ang, ia, bo, ribz, zak = pr(q); s = np.maximum(line(zak, .0020), line(zak+.007, .0013)*.6*(y < hemy+.235)); s = np.maximum(s, line(y-hemy-.053, .0022)*bo); s = np.maximum(s, line(t-La+.053, .0022)*ia); s = np.maximum(s, line(np.abs(x)-(s0[0]+.030-.30*np.clip(s0[1]-y, 0, .1)), .0024)*(~hd & (y > s0[1]-.14))); return np.maximum(s, hd*line(q[:, 1]-.95, .010)*.8)
    def col(p, n, q):
        hd, x, y, z, t, ang, ia, bo, ribz, zak = pr(q); rb = rib(np.where(ia, ang*.032, np.arctan2(x, z)*.17), .0055); R = .84*(1+.022*fbm(p, 12, 4, 2)+.015*vnoise(p, 330, 5))*(1-.28*seam(q)); R = np.where(ribz, .82*(1-.18*(1-rb)), R); return np.stack([R, merk(x, y)*(bo & (z > 0)), 0*R], 1)
    def hgt(p, q):
        hd, x, y, z, t, ang, ia, bo, ribz, zak = pr(q); return -.0012*seam(q)+.0011*ribz*rib(np.where(ia, ang*.032, np.arctan2(x, z)*.17), .0055)+.0016*smooth(.002, -.002, zak)+.00006*vnoise(p, 300, 5)+.0004*fbm(p, 55, 3, 9)
    return col, hgt


def jeans_paint(P):
    j = P.jr(); hip, th, kn, an = j[B['hips']], j[B['thighL']], j[B['shinL']], j[B['footL']]; top = hip[1]+.085
    def pr(q):
        x, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]; cx = np.interp(y, [an[1], kn[1], th[1]], [an[0], kn[0], th[0]]); cz = np.interp(y, [an[1], kn[1], th[1]], [an[2], kn[2], th[2]]); return x, y, z, np.arctan2(x-cx, z-cz), cx, cz
    def seam(q):
        x, y, z, a, cx, cz = pr(q); s = np.maximum(line(a-1.62, .022), line(a+1.62, .022)*(y < th[1]-.06)); s = np.maximum(s, line(q[:, 0], .0018)*(y > th[1]-.02)); fp = top-.045-.085*smooth(.055, .135, x)**1.5; s = np.maximum(s, line(y-fp, .0022)*(z > 0)*(x > .05)); yb = top-.055-.25*(.12-x)*.3; s = np.maximum(s, line(y-yb, .0022)*(z < 0))
        bx, by = np.abs(x-.088), y-(top-.155); box = np.maximum(bx-.066+.10*np.clip(-by-.045, 0, 1)*.6, np.abs(by)-.075+.2*np.clip(.0-bx, 0, 1)); s = np.maximum(s, line(box, .0022)*(z < -.02)); arc = line(by-.028-.018*np.cos(bx*48), .0014)*(box < 0)*(z < -.02)*.8; return np.maximum(s, arc), np.maximum(line(np.abs(a-1.62)-.045, .012)*.5, np.maximum(line(box+.006, .0010), arc)*(z < -.02))
    def col(p, n, q):
        x, y, z, a, cx, cz = pr(q); s, st = seam(q); nn, fi, tw = fbm(p, 9, 5, 4), vnoise(p, 300, 5), rib((q[:, 0]+q[:, 1])*1.0, .0021); fr = np.cos(a)
        fade = .95*np.exp(-((y-(th[1]-.17))/.15)**2)*smooth(.25, .95, fr)+.75*np.exp(-((y-kn[1]-.01)/.07)**2)*smooth(.3, .95, fr)+.75*np.exp(-((y-(th[1]-.03))/.10)**2)*smooth(-.2, -.9, fr)+.25*np.exp(-((y-kn[1])/.09)**2)*smooth(-.3, -.9, fr)
        wh = sum(np.exp(-((y-(th[1]-.055-.035*k)-(.20-.25*0)*(x-.05)*(1 if k < 3 else .4))/.0045)**2) for k in range(4))*(fr > .1)*smooth(.02, .05, x)*smooth(.17, .12, x)*.07*(1+.8*vnoise(p, 40, 21)); hc = sum(np.exp(-((y-(kn[1]+.05-.028*k)+.25*np.abs(x-cx))/.0045)**2) for k in range(4))*(fr < -.1)*.05
        R = .46+.30*np.clip(fade*(1+.45*nn), 0, 1.2)+wh+hc; R *= (1+.10*nn+.07*fi+.06*(tw-.5)); R = R*(1-.38*s); pk = np.exp(-(np.abs(np.abs(a)-1.62)/.05)**2)*.10*(1+vnoise(p, 60, 8)); return np.stack([np.clip(R+pk, .1, 1), 0*R, np.clip(st*.6*rib(q[:, 1]+q[:, 0], .0055), 0, 1)], 1)
    def hgt(p, q): s, st = seam(q); return -.0012*s+.0004*st+.00016*rib((q[:, 0]+q[:, 1]), .0021)+.0005*fbm(p, 70, 2, 5)
    return col, hgt


def broek_paint(P):
    """wijde pyjamabroek met dezelfde streepjes als het hemd."""
    j = P.jr(); th = j[B['thighL']]
    def ax(q): x = np.abs(q[:, 0]); return np.arctan2(x-th[0], q[:, 2]-th[2])*.085
    def col(p, n, q): a = ax(q); s = np.maximum(line(np.abs(ax(q))-.085*1.6, .003), line(q[:, 1]-.095, .003)); R = .80*(1+.05*fbm(p, 9, 4, 4)+.02*vnoise(p, 300, 5))*(1-.25*s); return np.stack([R, smooth(.0032, .0022, np.abs((a+.5) % .024-.012))*.9, 0*R], 1)
    def hgt(p, q): return .0006*fbm(p, 40, 3, 5)
    return col, hgt


def star(x, y, r, w):
    """vijfpuntige sterlijn."""
    P_ = [(r*np.sin(k*4*np.pi/5), r*np.cos(k*4*np.pi/5)) for k in range(5)]; m = np.ones(len(x))*9
    for k in range(5):
        a, b = np.array(P_[k]), np.array(P_[(k+1) % 5]); d = b-a; t = np.clip(((x-a[0])*d[0]+(y-a[1])*d[1])/(d@d), 0, 1); m = np.minimum(m, np.hypot(x-a[0]-t*d[0], y-a[1]-t*d[1]))
    return smooth(w, w*.6, m)


def tee_paint(P, neckd, long=False):
    arm, La, Lu, s0, u = armfn(P); j = P.jr(); nk = j[B['neck']]; ln = P.name == 'hendrik'
    def pr(q):
        t, ang, ta, rd, ia = arm(q); d = neckd(q[:, :3]); cu = np.where(ia, (La-.01-t) if long else (Lu*.55-ta), 1); return t, ang, ta, ia, d, cu
    def col(p, n, q):
        t, ang, ta, ia, d, cu = pr(q); x, y, z = q[:, 0], q[:, 1], q[:, 2]; nn, fi = fbm(p, 12, 4, 3), vnoise(p, 350, 4); R = .82*(1+.03*nn+.02*fi); tr = np.maximum(smooth(.017, .0155, d), smooth(.019, .0175, cu)*ia); se = np.maximum(line(d-.018, .0012), line(cu-.0205, .0012)*ia); R *= 1-.3*se
        if ln:       # pyjama met streepjes
            w = np.where(ia, ang*.05, np.where(z > 0, x, x)); return np.stack([R, smooth(.0030, .0022, np.abs((w+.5) % .024-.012)), smooth(.0045, .0035, np.hypot(x-.012, (y % .085)-.04))*(z > 0)*~ia], 1)
        g = np.maximum(tr, star(-(x-.085), y-(s0[1]-.105), .030, .0042)*(z > 0)*~ia); fr = rib(y+.3*np.abs(x), .05)*.035*(z > 0); R = R*(1-fr); bx, by = -x, y-(s0[1]-.20); one = (np.abs(bx+.062) < .017) & (np.abs(by) < .105) | (np.abs(bx+.088+(.08-by)*.6) < .016) & (by > .055) & (by < .105) & (bx < -.05); ze = np.hypot((bx-.042)/.056, by/.105)**1; ze = (ze < 1) & (np.hypot((bx-.042)/.026, by/.072) > 1); return np.stack([R, g, (one | ze)*(z < 0)*~ia*.95], 1)
    def hgt(p, q): t, ang, ta, ia, d, cu = pr(q); return -.0008*np.maximum(line(d-.018, .0016), line(cu-.0205, .0016)*ia)+.0006*smooth(.018, .015, d)+.00006*vnoise(p, 330, 5)+.0003*fbm(p, 55, 3, 7)
    return col, hgt


def djel_paint(P, hemh=.10, woman=False):
    arm, La, Lu, s0, u = armfn(P); j = P.jr(); nk = j[B['neck']]; perp = np.cross(u, [0, 0, 1.])
    def pr(q):
        hd = q[:, 3] > .5; x, y, z = q[:, 0], q[:, 1], q[:, 2]; t, ang, ta, rd, ia = arm(q); ia &= ~hd; bo = ~ia & ~hd; ex = np.where(hd, np.minimum(np.minimum(x, 1-x)*.9, (1-y)*.35), np.where(ia, La-.015-t, np.where(bo & (z > .0), np.abs(x)*1.0, 1))); w = np.where(ia, (np.c_[np.abs(x), y, z]-s0)@perp, np.where(hd, (x-.5)*.62, x)); return hd, x, y, z, ia, bo, ex, w
    def tr(q):
        hd, x, y, z, ia, bo, ex, w = pr(q); return np.where(hd | ia, smooth(.0085, .0075, ex), smooth(.0105, .0095, ex)*(y > hemh+.32)), hd, x, y, z, ia, bo, ex, w
    def col(p, n, q):
        T, hd, x, y, z, ia, bo, ex, w = tr(q); nn, fi = fbm(p, 11, 5, 6), vnoise(p, 240, 5); sl = vnoise(np.c_[w*260, y*18, z*18], 1., 9); R = .80*(1+.045*nn+.030*fi+.05*sl); k = (w+5) % .034; S = np.maximum(smooth(.0032, .0024, np.abs(k-.010)), smooth(.0018, .0012, np.abs(k-.021))*.8); br = rib(y+np.abs(x)*.8, .008); R = np.where(T > .5, .82*(.80+.25*br), R)
        kn = smooth(.0052, .0042, np.hypot(np.abs(x)-.0145, (y % .019)-.0095))*(bo & (z > 0) & (y > hemh+.34)); return np.stack([R, S*(1-T), np.maximum(T, kn)], 1)
    def hgt(p, q):
        T, hd, x, y, z, ia, bo, ex, w = tr(q); kn = smooth(.0056, .0030, np.hypot(np.abs(x)-.0145, (y % .019)-.0095))*(bo & (z > 0) & (y > hemh+.34)); return .0009*T*(1+.5*rib(y+np.abs(x)*.8, .008))+.0018*kn+.00012*vnoise(p, 260, 5)+.00010*vnoise(np.c_[w*260, y*18, z*18], 1., 9)+.0004*fbm(p, 45, 3, 7)
    return col, hgt


def rgb(c):   # kleurtexturen (schoenen): sRGB
    return c


def skin_body(P, v, tint, sat, h, res=1024, skinfile='young_caucasian_male/textures/young_lightskinned_male_diffuse2.png', dark=1.0):
    """huid van hals, armen, handen en voeten; zelfde kleurbewerking en ruis als het hoofd, dus geen naad."""
    b = P.b; im = np.asarray(Image.open(f'{HD.A}/skins/{skinfile}').convert('RGB')).astype(np.float32)/255; body = b.groups == 'body'; sel = body & ~h.sel; key, vi, ti = pack.weld_uv(b.fv[sel], b.ft[sel]); T = pack.tri(key); A, m = bake(b.vt[ti], T, v[vi], res); p = A[m]; Y, X = np.nonzero(m); uv = np.stack([(X+.5)/res, 1-(Y+.5)/res], 1)
    c = np.clip(HD.sample(im, uv), 0, 1); g = c.mean(-1, keepdims=True); c = np.clip(g+(c-g)*sat, 0, 1)*np.array(tint); mo, mo2, pore = fbm(p, 2.2, 5, 11), fbm(p, 6, 4, 23), fbm(p, 60, 2, 31); c = c*(1+.05*mo[:, None]*np.array([.6, 1.1, 1.1])+.03*mo2[:, None])*(1+.035*pore[:, None])
    o = np.zeros((res, res, 3)); o[m] = c; return pad(o, m)


def parts(P):
    """welke lichaamsvlakken bij welke kleding zichtbaar zijn."""
    W, F, V = P.W, P.bF, P.V; w = lambda *n: W[:, [B[k+s] for k in n for s in 'LR']].sum(1); j = P.J; fw = lambda x, t=.5: (x[F].mean(1) > t); hand = w('hand', 'fing', 'thumb'); jr = P.jr(); R = P.rest(); e, hd = jr[B['loarmL']], jr[B['handL']]; La = np.linalg.norm(hd-e); f = (hd-e)/La; t = ((np.c_[np.abs(R[:, 0]), R[:, 1:]]-e)@f); armw = w('uparm', 'loarm', 'hand', 'fing', 'thumb')
    hands = fw(armw, .9) & (t[F].mean(1) > La-.065); arms = fw(armw, .25) & ~hands; hv = np.zeros(len(V), bool); nk = jr[B['neck']][1]
    bust = ~hands & ~arms & (R[F][:, :, 1].mean(1) > nk-.17); foot = w('foot', 'toe', 'shin'); feet = fw(foot, .6) & (R[F][:, :, 1].mean(1) < .34); nape = bust & (R[F][:, :, 1].mean(1) > nk-.055); return hands, arms, bust & ~nape, feet, nape


def base_person(P, K, h, prt, guides, tint, sat, skinfile=None, eyes=True):
    b, v = P.b, P.v; g = P.g; N = H.normals(P.V, P.bF); idx = np.unique(h.fv0); tr = cKDTree(v[idx]); M, D = marco.head_morphs(b, h); HV, HN = h.lift(P.V, N); hi = np.unique(h.fv); th = cKDTree(h.v[hi])
    wt = lambda p: (lambda d, i: (lambda w: (P.W[idx[i]]*w[..., None]).sum(1))((1/(d+.01)**2)/(1/(d+.01)**2).sum(1, keepdims=True)))(*tr.query(p, k=3))
    def mor(p, src=None):
        if src is None: d, i = th.query(p, k=3); w = 1/(d+.01)**2; w /= w.sum(1, keepdims=True); return {k: (x[hi[i]]*w[..., None]).sum(1)/10 for k, (x, _) in M.items()}
        return {k: x[src]/10 for k, x in D.items()}
    headW = np.zeros((1, P.W.shape[1])); headW[0, B['head']] = 1; tf = lambda a: (a-[0, g, 0])/10
    aoN = N; ao = np.ones(len(v)); ao[idx] = G.ao(P.V[idx], N[idx], [(P.V, P.bF)], 56, .09, .0025)
    for n, m, mat in prt:
        if n == 'head':
            c = h.sheen(m['v'], h.hairline, h.beardp); c[:, :3] *= h.innermouth(m['src']); a = np.clip((h.L@ao)[m['src']], 0, 1)[:, None]; c[:, :3] *= np.power(np.repeat(a, 3, 1), [.75, .95, 1.0]); K.mesh('head', HV[m['src']], m['f'], HN[m['src']], uv=m['uv'], color=c, W=(h.L@P.W)[m['src']], morphs={k: (x[m['src']]/10, y[m['src']]) for k, (x, y) in M.items()}, mat=mat)
        else: W = wt(m['v']); K.mesh(n, P.pose(m['v'], W), m['f'], m['n'], tg=m['tg'], color=m['c'], W=W, morphs=mor(m['v']), mat=mat)
    for n, (X, NN, o) in guides.items(): K.guides(n, tf(X), NN, None, **o)
    save(skin_body(P, v, tint, sat, h, **({'skinfile': skinfile} if skinfile else {})), 'body'); hands, arms, bust, feet, nape = parts(P); F, T = b.fv[P.body], b.ft[P.body]; hsel = h.sel[P.body]; aob = np.ones(len(v)); u = np.unique(F[(hands | arms | bust | feet | nape) & ~hsel]); aob[u] = G.ao(P.V[u], N[u], [(P.V, P.bF)], 32, .10, .003)
    for n, m in (('hands', hands), ('arms', arms), ('bust', bust), ('feet', feet), ('nape', nape)):
        m = m & ~hsel; k, vi, ti = pack.weld_uv(F[m], T[m]); a = np.clip(aob[vi], 0, 1)[:, None]; K.mesh(n, P.V[vi], k, N[vi], uv=b.vt[ti], color=np.c_[np.power(np.repeat(a, 3, 1), [.75, .95, 1.0]), np.ones(len(vi))], W=P.W[vi], mat='body')
    class Q:     # extras() schrijft via deze doorgeefluik met gewichten
        def mesh(s, n, vv, f, nn=None, **kw): K.mesh(n, vv, f, nn, W=np.repeat(headW, len(vv), 0) if n not in ('mouth', 'teethL') else (P.W if n == 'mouth' else np.repeat(np.eye(P.W.shape[1])[B['jaw']][None]*0+headW, len(vv), 0)), **kw)
    marco.extras(b, v, h, Q(), tf, OUT, mor); return N


def skeleton(P, K):
    K.h['data']['bones'] = [dict(n=n, p=-1 if H.PARENT[n] is None else B[H.PARENT[n]], at=P.J[B[n]].round(5).tolist()) for n in H.BONES]; K.h['data']['height'] = float(P.H)


def shoe_pair(P, name, fn, paint, ntri, res=512):
    V, F, Ft = fn(P); v, f = G.decimate(V, F, ntri/len(F)); vm, f, uv = G.unwrap(v, f, res); v = v[vm]; col, hgt = paint(Ft); N, c, nm = G.bake_lowpoly(v, f, uv, V, F, res, col, hgt, 1.0); save(c, name, 90); save(nm, name+'_n', 86); W = G.transfer(v, P.V[:13380], P.W[:13380], 8); W = G.smooth_weights(W, f, 6); a = np.clip(.3+.7*G.ao(v, N, [(v, f), (P.V, Ft.fv)], 32, .08, .003), 0, 1)
    sw = np.arange(W.shape[1]); 
    for k in ('clav', 'uparm', 'loarm', 'hand', 'fing', 'thumb', 'thigh', 'shin', 'foot', 'toe'): sw[B[k+'L']], sw[B[k+'R']] = B[k+'R'], B[k+'L']
    n = len(v); mv = [-1, 1, 1]; return (name, np.concatenate([v, v*mv]), np.concatenate([f, f[:, ::-1]+n]), np.concatenate([N, N*mv])), dict(uv=np.concatenate([uv, uv]), color=np.repeat(np.concatenate([a, a])[:, None], 3, 1), W=np.concatenate([W, W[:, sw]]), mat=name)


def together(K, main, jobs, n=3):
    """kledingstukken naast elkaar bakken (ieder in een eigen proces) terwijl het lichaam wordt gebouwd."""
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    global _J; _J = jobs
    with ProcessPoolExecutor(n, mp_context=mp.get_context('fork')) as e:
        fs = [e.submit(_run, i) for i in range(len(jobs))]; main()
        for f in fs: a, kw = f.result(); K.mesh(*a, **kw)


def _run(i): return _J[i]()


def ringdist(V, F, sel):
    """afstand tot een randlus in A-pose."""
    r = next(r for r in G.rings(F) if sel(V[r])); p = V[r]; a, b = p, np.roll(p, -1, 0); s = np.concatenate([a+(b-a)*t for t in np.linspace(0, 1, 6)]); t = cKDTree(s); return lambda q: t.query(q, workers=4)[0]


if __name__ == '__main__':
    import casts; os.makedirs(OUT, exist_ok=True); t = time.time(); OUT = f'{OUT}/{sys.argv[1]}'; os.makedirs(OUT, exist_ok=True); casts.OUT = OUT; import people as _p; _p.OUT = OUT; getattr(casts, sys.argv[1])(); print(sys.argv[1], round(time.time()-t, 1), 's')
