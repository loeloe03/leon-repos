"""Hoofddeksels en brillen; bindpose in meters, vast aan het hoofd."""
import os
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage import measure
import human as H, garment as G, people as PP
from raster import smooth, vnoise, fbm
B = H.BI


class Skull:
    def __init__(s, P, h):
        s.P, s.h = P, h; i = np.unique(h.fv0); q = P.V[i]; na = h.notear(P.v[i]) > .95; s.q = q[na & (P.W[i][:, B['head']] > .7)]; s.top = s.q[:, 1].max(); s.eye = P.pose(h.eye[None], np.eye(P.W.shape[1])[[B['head']]])[0]; s.c = np.array([0, 0, (s.q[:, 2][s.q[:, 1] > s.top-.06]).mean()])

    def ring(s, c, n, na=72):
        """schedelstraal rondom punt c in het vlak met normaal n."""
        x = np.array([1., 0, 0]); z = np.cross(x, n); z /= np.linalg.norm(z); d = s.q-c; m = np.abs(d@n) < .007; a, r = np.arctan2(d[m]@x, d[m]@z), np.hypot(d[m]@x, d[m]@z); t = np.linspace(-np.pi, np.pi, na, endpoint=False); o = np.zeros(na)
        for k, tt in enumerate(t):
            w = np.exp(-((np.angle(np.exp(1j*(a-tt))))/.16)**2); o[k] = (r*w).sum()/max(w.sum(), 1e-9)
        return x, z, t, ndi.gaussian_filter1d(o, 2, mode='wrap')


def lathe(s, c, n, prof, grow, na=72, noise=0):
    """prof: [(hoogte, schaal)...] langs n; schaal 0 = dicht."""
    x, z, t, r = s.ring(c, n, na); r = r+grow; V = []
    for hgt, k in prof: V.append(c+n*hgt+(np.sin(t)*r*k)[:, None]*x+(np.cos(t)*r*k)[:, None]*z)
    V = np.array(V); nl = len(prof); i = np.arange(nl*na).reshape(nl, na); j = np.roll(i, -1, 1); F = np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4); return V.reshape(-1, 3), F


def tilt(deg): a = np.radians(deg); return np.array([0, np.cos(a), -np.sin(a)])


def fez(P, h):
    s = Skull(P, h); n = tilt(9); c = np.array([0, s.top-.046, s.c[2]-.004]); hh = .102
    V, F = lathe(s, c, n, [(.010, .93), (-.002, .955), (-.004, .985), (0, 1.0), (.004, 1.0), (.03, .965), (.06, .925), (hh-.006, .865), (hh-.001, .845), (hh, .80), (hh+.0006, .5), (hh+.0012, .12), (hh+.0012, .001)], .0060); C = np.tile(PP.lin('#8c1523'), (len(V), 1))*(1+.10*fbm(V, 60, 3, 3)[:, None]); T, TF, o = [], [], 0; rng = np.random.default_rng(4)
    top = c+n*(hh+.002); side = np.array([-.55, 0, -.83]); x, z, t, r = s.ring(c, n); R = (r.mean()+.008)*.84
    for k in range(46):     # kwast: koordjes van het midden over de rand omlaag
        a = rng.normal(0, .03, 3); e = side*(R+.004)+rng.normal(0, .004, 3); drop = .062+rng.uniform(0, .022); pts = [top, top+side*R*.5+n*.003+a*.05, top+side*R*.96+n*.002, top+e-n*.012, top+e-n*(.03)+a*.08, top+e-np.array([0, drop+.012, 0])+a*.30]; w = .0011 if k else .0022
        pts = np.array(pts); d = np.gradient(pts, axis=0); u = np.cross(d, [.3, .2, 1]); u /= np.linalg.norm(u, axis=1, keepdims=True)
        for q in (u, np.cross(d/np.linalg.norm(d, axis=1, keepdims=True), u)): T.append(np.stack([pts-q*w, pts+q*w], 1).reshape(-1, 3)); i = np.arange(5)[:, None]*2+o; TF.append(np.concatenate([np.c_[i, i+1, i+3, i+2]])); o += 12
    T = np.concatenate(T); TF = np.concatenate(TF)+len(V); N = np.concatenate([H.normals(V, F), H.normals(T, TF-len(V))*.4+[0, .3, -.6]]); return ('fez', np.concatenate([V, T]), np.concatenate([F, TF]), N), dict(color=np.concatenate([C, np.tile(PP.lin('#141216'), (len(T), 1))]), mat='felt'), np.r_[n, c@n+.004]


def cap(P, h, name='cap', col='#e9e4d6', drop=.062, height=.074):
    """gebreid taqiyah-mutsje."""
    s = Skull(P, h); n = tilt(10); c = np.array([0, s.top-drop, s.c[2]]); a = np.linspace(0, np.pi/2, 9); prof = [(.012, .95), (0, .975), (0, 1.0)]+[(.022, 1.0), (.034, .985)]+[(.034+(height-.034)*np.sin(t), .985*np.cos(t)+.001) for t in a[1:]]; V, F = lathe(s, c, n, prof, .0065, 96); d = V-c; an = np.arctan2(d[:, 0], d[:, 2]); hh = d@n; k = 1-.16*(np.sin(an*28) > .3)*(np.abs(hh % .012-.006) < .004); return (name, V, F, H.normals(V, F)), dict(color=np.clip(PP.lin(col)*k[:, None], 0, 1), mat='felt'), np.r_[n, c@n+.003]


def turban(P, h):
    """cheche: gewikkelde banen als afstandsveld, plooien via de normaalmap."""
    s = Skull(P, h); lo, hi = np.array([-.15, s.eye[1]-.09, s.c[2]-.17]), np.array([.15, s.top+.085, s.c[2]+.17]); st = .0042; n = np.ceil((hi-lo)/st).astype(int); g = np.stack(np.meshgrid(*[lo[i]+st*np.arange(n[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3); f = np.full(len(g), .2); L = np.full(len(g), 0.)
    base = s.eye[1]+.062; wraps = [(-.004, 14, .4, .026), (.016, -9, 2.6, .027), (.032, 16, 4.0, .026), (.050, -14, 5.4, .025), (.062, 6, 1.6, .026), (.022, 24, 3.2, .021)]
    for k, (y, til, ph, rad) in enumerate(wraps):
        x, z, t, r = s.ring(np.array([0, min(base+y, s.top-.045), s.c[2]]), np.array([0, 1., 0]), 96); rr = r+.014+.010*(k > 2)-max(y-.03, 0)*.75; yy = base+y-.030*np.cos(t)*(-1)+np.tan(np.radians(til))*.075*np.cos(t-ph); C = np.stack([np.sin(t)*rr, yy, s.c[2]+np.cos(t)*rr], 1); d, i = cKDTree(C).query(g, distance_upper_bound=.08); ok = np.isfinite(d); dv = np.full(len(g), .2); q = g[ok]-C[i[ok]]; e = np.stack([np.sin(t), 0*t, np.cos(t)], 1)[i[ok]]; a = (q*e).sum(1); b = q-a[:, None]*e; dv[ok] = (np.sqrt((a/.62)**2+(b*b).sum(1))-rad)*.75; f = np.where(np.minimum(f, dv) < .19, -.006*np.log(np.exp(-f/.006)+np.exp(-dv/.006)), .2)
    d, i = cKDTree(s.q).query(g); above = np.maximum(d-.022, (s.top-.05)-g[:, 1]); f = np.minimum(f, above); V, F, _, _ = measure.marching_cubes(ndi.gaussian_filter(f.reshape(n), .6), 0, spacing=(st,)*3); V = V+lo; F = F[:, ::-1]; V = G.relax(V, F, 3); V, F, _ = G.keep(V, F, np.ones(len(V), bool)); F = F[:, ::-1]; W = np.zeros((len(V), P.W.shape[1])); W[:, B['head']] = 1; Q = np.c_[V, 0*V[:, 0]]
    def fold(p): d = p-s.c; a = np.arctan2(p[:, 0], d[:, 2]); w = p[:, 1]+.030*np.cos(a)+.016*np.sin(a+1); return vnoise(np.c_[a*1.1, w*105, 0*a], 1., 3)+.6*vnoise(np.c_[a*1.8, w*210, 0*a], 1., 4)
    col = lambda p, n_, q: np.stack([.80*(1+.10*fold(p)+.03*vnoise(p, 300, 5)), 0*p[:, 0], 0*p[:, 0]], 1); hgt = lambda p, q: .0016*fold(p)+.00010*vnoise(p, 300, 6); (a, kw) = PP.garment(P, 'turban', [(V, F, W, Q)], 3400, 512, (col, hgt), 'turban', [(P.V, P.bF)], q=85); kw.pop('W'); nn = tilt(12); return a, kw, np.r_[nn, nn@np.array([0, s.eye[1]+.052, s.c[2]+.02])]


def glasses(P, h):
    p = H.proxy(f"{os.environ['MH_ASSETS']}/proxies/clothes/glasses/glasses.json"); v = P.pose(H.fit(p, P.v), H.proxy_weights(p, P.W)); f = p['fv']; import scipy.sparse as sp, scipy.sparse.csgraph as cg; e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 3]]]); _, l = cg.connected_components(sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(v),)*2), False); C = np.tile(PP.lin('#15110f'), (len(v), 1)); sz = np.bincount(l[f[:, 0]])
    print('  bril onderdelen', [(int(k), int(sz[k]), (v[l == k].max(0)-v[l == k].min(0)).round(3).tolist()) for k in np.nonzero(sz)[0]][:12]); return ('glasses', v, f, H.normals(v, f)), dict(color=C, mat='glass'), None


def scarf(P, h, col='#7a2f45'):
    """hoofddoek: strak om gezicht en hals, valt over de schouders."""
    s = Skull(P, h); j = P.J; nk = j[B['neck']]; ez = s.eye[2]; cy = s.eye[1]-.028; ax, ay = .066, .088
    op = lambda p: np.where(p[:, 2] > ez-.075, np.sqrt((p[:, 0]/ax)**2+((p[:, 1]-cy)/np.where(p[:, 1] > cy, ay, ay*1.02))**2)-1, 2.)     # < 0 = gezichtsopening
    def off(p): e = smooth(.0, .55, op(p)); y = p[:, 1]; return .003+.009*e+.006*smooth(nk[1]+.10, nk[1]-.02, y)*e
    lo, hi = [-.26, nk[1]-.16, -.22], [.26, s.top+.05, .24]; v, f = P.V, P.bF
    def fill(p, f0):     # hals opvullen tot een vloeiende plooi van kaak naar schouder
        y = p[:, 1]; t = np.clip((y-(nk[1]-.03))/(.17), 0, 1); r = .094-.024*np.sin(t*np.pi)*.6-.014*t; d = np.hypot(p[:, 0]/1.05, p[:, 2]-(nk[2]+.022+.020*t))-r; d = np.where((y > nk[1]-.06) & (y < nk[1]+.15), d, .05); return -.018*np.log(np.exp(-np.clip(f0, -.2, .3)/.018)+np.exp(-np.clip(d, -.2, .3)/.018))
    V, F = G.shell(v, f, lo, hi, off, h=.0058, blur=1.5, extra=fill); V = G.relax(V, F, 8); V, F, _ = G.clip(V, F, op)[:3]; hem_ = lambda p: p[:, 1]-(nk[1]-.075-.035*np.cos(np.arctan2(p[:, 0], p[:, 2]-nk[2]))-.10*np.exp(-(p[:, 0]/.10)**2)*(p[:, 2] < nk[2])*.4); V, F, _ = G.clip(V, F, hem_)[:3]
    F = F if (G.trinormals(V, F)*(V-[0, s.eye[1], nk[2]])).sum(1).mean() > 0 else F[:, ::-1]
    W = G.transfer(V, P.V, P.W); W = G.smooth_weights(W, F, 6); Q = np.c_[V, 0*V[:, 0]]
    def fold(p): a = np.arctan2(p[:, 0], p[:, 2]-nk[2]); y = p[:, 1]-nk[1]; dn = smooth(.17, .05, y); w = y+.12*np.abs(np.sin(a*.5))*dn+.035*np.sin(a+.6); return (vnoise(np.c_[a*1.2, w*52, 0*a], 1., 3)+.6*vnoise(np.c_[a*2., w*110, 0*a], 1., 4))*(.35+.65*dn)
    c = lambda p, n, q: np.stack([.80*(1+.09*fold(p)+.02*vnoise(p, 300, 5)), 0*p[:, 0], smooth(.10, .07, op(p))*.0], 1); g = lambda p, q: .0052*fold(p)+.00008*vnoise(p, 300, 6)
    a, kw = PP.garment(P, 'scarf', [(V, F, W, Q)], 3600, 512, (c, g), 'scarf', [(P.V, P.bF)], q=85); return a, kw


def nightcap(P, h):
    """slaapmuts met kwast, voor Hendrik Jan."""
    s = Skull(P, h); n = tilt(8); c = np.array([0, s.top-.058, s.c[2]-.004]); x, z, t, r0 = s.ring(c, n, 56); r0 = r0+.008; L = np.linspace(0, 1, 26); C, R = [], []
    for u in L: k = smooth(.30, 1, u); C.append(c+n*(.016+.150*u*(1-.42*k))+np.array([.095, -.055, .012])*k**1.4*1.35); R.append((1-smooth(.0, .30, u)*.12)*(1-u)**.62+.085)
    C = np.array(C); T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); V = []
    for k, (q, tt, rr) in enumerate(zip(C, T, R)):
        a = x-tt*(x@tt); a /= np.linalg.norm(a); b = np.cross(a, tt); wr = 1+.035*np.sin(t*5+k*.9)*smooth(.15, .5, L[k]); V.append(q+(np.sin(t)*r0*rr*wr)[:, None]*a+(np.cos(t)*r0*rr*wr)[:, None]*b)
    band = [c+n*y+(np.sin(t)*r0*k)[:, None]*x+(np.cos(t)*r0*k)[:, None]*z for y, k in ((.018, .94), (-.004, .96), (-.006, 1.03), (.0, 1.075), (.022, 1.075), (.026, 1.02))]; nb = len(band); V = np.concatenate(band+V); nl = len(V)//56; i = np.arange(nl*56).reshape(nl, 56); jn = np.roll(i, -1, 1); F = np.stack([i[:-1], jn[:-1], jn[1:], i[1:]], -1).reshape(-1, 4)
    l = np.repeat(np.arange(nl), 56); C1 = np.where((l < nb)[:, None], PP.lin('#efe9dc'), np.where(((l-nb)//3 % 2 == 0)[:, None], PP.lin('#29466f'), PP.lin('#e8e2d4'))); e = C[-1]+T[-1]*.012; u, w = np.meshgrid(np.linspace(0, np.pi, 9), np.linspace(0, 2*np.pi, 14, endpoint=False), indexing='ij'); rr = .021*(1+.10*np.sin(w*7+u*9)); PB = e+np.stack([np.sin(u)*np.cos(w)*rr, np.cos(u)*rr, np.sin(u)*np.sin(w)*rr], -1).reshape(-1, 3); q = np.arange(9*14).reshape(9, 14); qj = np.roll(q, -1, 1); PF = np.stack([q[:-1], qj[:-1], qj[1:], q[1:]], -1).reshape(-1, 4)
    N = np.concatenate([H.normals(V, F), (PB-e)/.021]); return ('nightcap', np.concatenate([V, PB]), np.concatenate([F, PF+len(V)]), N), dict(color=np.concatenate([C1, np.tile(PP.lin('#f1ecdf'), (len(PB), 1))]), mat='felt'), np.r_[n, c@n+.004]


def strohoed(P, h):
    """gevlochten strohoed met lint."""
    s = Skull(P, h); n = tilt(6); c = np.array([0, s.top-.060, s.c[2]-.002]); x, z, t, r0 = s.ring(c, n, 96); r0 = r0+.009; bol = [(.004, .96, 0), (.0, 1.0, 0), (.03, 1.0, 0), (.055, .975, 0), (.074, .90, 0), (.084, .72, 0), (.082, .45, 0), (.079, .2, 0), (.078, .01, 0)]; rand = [(.004, .96, 0), (-.001, 1.0, .0), (-.004, 1.0, .02), (-.009, 1.0, .045), (-.011, 1.0, .070), (-.006, 1.0, .086), (-.0025, 1.0, .087), (-.0075, 1.0, .070), (-.0055, 1.0, .045), (-.0005, 1.0, .02), (.003, 1.004, .0)]
    V, F, C, o = [], [], [], 0
    for prof, w in ((bol, 0), (rand, 1)):
        q = np.array([c+n*(y+w*e*(.10*np.cos(2*t)))[..., None]+(np.sin(t)*(r0*k+e))[:, None]*x+(np.cos(t)*(r0*k+e))[:, None]*z for y, k, e in prof]); m = len(prof); i = np.arange(m*96).reshape(m, 96)+o; j = np.roll(i, -1, 1); V.append(q.reshape(-1, 3)); F.append(np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4)); o += m*96
        hh = ((q.reshape(-1, 3)-c)@n); lint = (w == 0) & (hh < .024); tt = np.tile(t, m); vl = 1+.10*np.sin(tt*96/2)*np.sign(np.sin(hh*900+np.repeat(np.arange(m), 96)*2.2)); C.append(np.where(np.asarray(lint)[:, None] if w == 0 else np.zeros((m*96, 1), bool), PP.lin('#2a2f3a'), PP.lin('#d9bd84')*vl[:, None]))
    V, F = np.concatenate(V), np.concatenate(F); return ('strohoed', V, F, H.normals(V, F)), dict(color=np.clip(np.concatenate(C), 0, 1), mat='felt'), np.r_[n, c@n+.003]


def sjaal(P, h, kleding):
    """omslagdoek: twee losse slagen om de hals en twee einden over de borst; valt over jas, shirt en djellaba."""
    j = P.J; nk = j[B['neck']]; bv, bn = P.V[:13380], H.normals(P.V, P.bF)[:13380]; t = np.linspace(-np.pi, np.pi, 120, endpoint=False); q = bv[np.abs(bv[:, 1]-nk[1]-.045) < .012]; q = q[(np.hypot(q[:, 0], q[:, 2]-nk[2]) < .11)]; cz = (q[:, 2].min()+q[:, 2].max())/2; a, r = np.arctan2(q[:, 0], q[:, 2]-cz), np.hypot(q[:, 0], q[:, 2]-cz)
    R = np.array([np.max(r[np.abs(np.angle(np.exp(1j*(a-k)))) < .22], initial=.055) for k in t]); R = ndi.gaussian_filter1d(R, 5, mode='wrap'); lo, hi = np.array([-.20, nk[1]-.12, cz-.18]), np.array([.20, nk[1]+.16, cz+.21]); st = .0042; n = np.ceil((hi-lo)/st).astype(int); g = np.stack(np.meshgrid(*[lo[i]+st*np.arange(n[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3); f = np.full(len(g), .2)
    for dy, dr, til, rad, ph in ((.012, .030, .030, .027, .0), (.044, .024, .020, .024, .9), (-.012, .040, .040, .022, -.8)):
        rr = R+dr+.008*np.cos(t*3+ph); y = nk[1]+.028+dy-til*np.cos(t-.12*ph)-.012*np.cos(t)**2; C = np.stack([np.sin(t)*rr, y, cz+np.cos(t)*rr*1.04], 1); d, i = cKDTree(C).query(g, distance_upper_bound=.08); ok = np.isfinite(d); dv = np.full(len(g), .2); p = g[ok]-C[i[ok]]; e = np.stack([np.sin(t), 0*t, np.cos(t)], 1)[i[ok]]; u = (p*e).sum(1); b = p-u[:, None]*e; dv[ok] = (np.sqrt((u/.66)**2+(b*b).sum(1))-rad)*.75; f = np.where(np.minimum(f, dv) < .19, -.005*np.log(np.exp(-f/.005)+np.exp(-dv/.005)), .2)
    V, F, _, _ = measure.marching_cubes(ndi.gaussian_filter(f.reshape(n), .7), 0, spacing=(st,)*3); V = G.relax(V+lo, F, 3); F = F if (G.trinormals(V, F)*(V-[0, nk[1], cz])).sum(1).mean() > 0 else F[:, ::-1]
    # einden: volgen de voorkant van de dikste kleding eronder
    K = np.concatenate([k[:, :3] for k in kleding]+[bv]); pcs = [(V, F, np.c_[V, 0*V[:, 0]])]
    for sx, L, wd in ((-.040, .36, .050), (.046, .29, .046)):
        nu, nv = 25, 60; u, v = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv)); y = nk[1]+.012-L*v; w = wd*(.62+.38*smooth(0, .35, v)); x = sx*(1+.25*v)+u*w; near = lambda X, Y: np.array([K[(np.abs(K[:, 0]-xx) < .016) & (np.abs(K[:, 1]-yy) < .016)][:, 2].max(initial=cz+.05) for xx, yy in zip(X.ravel(), Y.ravel())]).reshape(X.shape); z = ndi.gaussian_filter(near(x, y), (3, 2), mode='nearest'); z = z+.011+.022*smooth(.16, 0, v)+.0045*np.sin(u*7+sx*40)*(1-.4*v)+.004*(sx > 0)
        E = np.stack([x, y, z], -1).reshape(-1, 3); i = np.arange(nu*nv).reshape(nv, nu); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4); T = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); T = T if G.trinormals(E, T)[:, 2].mean() > 0 else T[:, ::-1]; pcs.append((E, T, np.c_[(u*wd).ravel(), (L*(1-v)).ravel(), 0*u.ravel(), 1+0*u.ravel()]))
    out = []
    for V, F, Q in pcs: W = G.smooth_weights(G.transfer(V, bv, P.W[:13380], 8), F, 14); out.append((V, F, W, Q))
    def co(q): e = q[:, 3] > .5; a = np.arctan2(q[:, 0], q[:, 2]-cz); s = q[:, 1]+.030*np.cos(a)-nk[1]; return e, np.where(e, q[:, 0], s*1.3), np.where(e, q[:, 1], a*.11)
    def fold(p, q): e, u, v = co(q); return np.where(e, vnoise(np.c_[u*70, v*7, 0*u], 1., 3), vnoise(np.c_[v*10, u*95, 0*u], 1., 3)+.6*vnoise(np.c_[v*16, u*190, 0*u], 1., 4))
    def col(p, n_, q): e, u, v = co(q); ruit = (((u+5) % .026 < .013) ^ ((v+5) % .026 < .013)); fr = e & (v < .030) & ((u+5) % .007 < .0022); return np.stack([.80*(1+.09*fold(p, q)+.03*vnoise(p, 300, 5))*(1-.55*fr), ruit*1., (e & (np.abs(v-.045) < .006) | e & (np.abs(v-.062) < .003))*1.], 1)
    hgt = lambda p, q: .0016*fold(p, q)+.00010*vnoise(p, 300, 6); a, kw = PP.garment(P, 'sjaal', out, 4200, 512, (col, hgt), 'sjaal', [(P.V, P.bF)], q=85); return a, kw
