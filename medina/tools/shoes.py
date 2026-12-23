"""Schoeisel als afstandsveld rond de voet: sneaker met cupzool, babouche. Meters, bindpose, linkervoet; rechts wordt gespiegeld."""
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage import measure
import human as H, garment as G
from raster import smooth, vnoise, fbm


class Foot:
    def __init__(s, P):
        B = H.BI; s.P = P; w = P.W[:, [B['footL'], B['toeL'], B['shinL']]].sum(1); s.fv = P.bF[(w[P.bF] > .5).all(1) & (P.V[P.bF][:, :, 1] < .20).all(1)]
        q = P.V[np.unique(s.fv)]; low = q[q[:, 1] < .06]; c = low.mean(0); u, _, vt = np.linalg.svd((low-c)[:, [0, 2]], full_matrices=False); d = vt[0]*np.sign(vt[0][1]); s.d = np.array([d[0], 0, d[1]]); s.e = np.array([d[1], 0, -d[0]])
        a = low@s.d; s.o = c - s.d*(c@s.d) + s.d*a.min(); s.o[1] = 0; s.L = a.max()-a.min(); low2 = s.loc(low); s.low = low2; s.m = np.array([np.median(low2[:, 1])])

    def loc(s, p): q = p-s.o; return np.stack([q@s.d, q@s.e, p[:, 1]], 1)      # langs, dwars, hoogte
    def wor(s, q): return s.o + q[:, :1]*s.d + q[:, 1:2]*s.e + q[:, 2:]*np.array([0, 1., 0])

    def outline(s, grow, n=60, toe=0.):
        """halve breedtes links/rechts als functie van de lengte."""
        x = np.linspace(-.02, s.L+.05, n); l, r = [], []
        for a in x:
            m = np.abs(s.low[:, 0]-a) < .016; y = s.low[m, 1] if m.any() else np.array([np.nan]); l.append(np.nanmin(y) if m.any() else np.nan); r.append(np.nanmax(y) if m.any() else np.nan)
        l, r = np.array(l), np.array(r); ok = np.isfinite(l); l, r = np.interp(x, x[ok], l[ok]), np.interp(x, x[ok], r[ok]); g = lambda a: ndi.gaussian_filter1d(a, 3); return x, g(l)-grow, g(r)+grow


def sdf_foot(F, h, lo, hi, n):
    P, N = G.dense(F.P.V, F.fv, 120000); t = cKDTree(P); g = np.stack(np.meshgrid(*[lo[i]+h*np.arange(n[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3); d, i = t.query(g, k=3, workers=4); sg = np.sign(((g[:, None]-P[i])*N[i]).sum(2)).sum(1)
    return g, np.where(sg < 0, -d[:, 0], d[:, 0])


def smin(a, b, k): h = np.clip(.5+.5*(b-a)/k, 0, 1); return b*(1-h)+a*h-k*h*(1-h)


def smax(a, b, k): return -smin(-a, -b, k)


def plan(F, q, grow, tip=.012, pw=2.4, toe=0.):
    """2D-afstand (benaderd) tot de zoolomtrek in lokale coordinaten."""
    x, l, r = F.outline(grow); a = q[:, 0]; L = F.L+tip; ll, rr = np.interp(a, x, l), np.interp(a, x, r); mid, hw = (ll+rr)/2, (rr-ll)/2
    e0 = np.clip((.045-a)/(.045+grow), 0, 1); t0 = L-.085; e1 = np.clip((a-t0)/(L-t0), 0, 1.4); mid = mid + toe*e1**1.5
    k = np.sqrt(np.clip(1-np.minimum(e0, 1)**2, 0, 1))*np.clip(1-np.minimum(e1, 1)**pw, 0, 1)**(1/pw if pw > 1.5 else .9); d = np.abs(q[:, 1]-mid)-hw*np.maximum(k, .02); return np.maximum(d, np.maximum(-grow-a, a-L))


def sneaker(P, h=.0032):
    F = Foot(P); q = P.V[np.unique(F.fv)]; lo, hi = np.array([q[:, 0].min()-.03, -.035, q[:, 2].min()-.035]), np.array([q[:, 0].max()+.03, .125, q[:, 2].max()+.05]); n = np.ceil((hi-lo)/h).astype(int)
    g, d = sdf_foot(F, h, lo, hi, n); c = F.loc(g); a = c[:, 0]; y = c[:, 2]; L = F.L+.012
    f = ndi.gaussian_filter(d.reshape(n), 2.4).ravel()-.0065                       # voet met samengevloeide tenen
    # neus: ronde hoge kap; bovenlijn loopt af naar de punt
    pl = plan(F, c, .0045); top = np.interp(a, [0, .06, .10, .16, .20, L-.045, L-.012, L], [.115, .115, .105, .078, .062, .050, .036, .024]); sx, sl, sr = F.outline(.0045); sm = (c[:, 1]-np.interp(a, sx, (sl+sr)/2))/np.interp(a, sx, (sr-sl)/2); dome = top*(1-.34*np.clip(np.abs(sm), 0, 1.2)**2.4); box = smax(pl+.10*np.maximum(y-.022, 0), y-dome, .012)+.03*smooth(.135, .085, a); up = smin(f, np.maximum(box, .006-y), .012); up = np.maximum(up, pl-.002)
    x = np.clip((a-.10)/(L-.10), 0, 1); up = np.maximum(up, y-top-.002)
    ps = plan(F, c, .0085, .018); yb = -.022+.010*smooth(L-.06, L+.012, a)**2; slab = np.maximum(ps, np.maximum(yb-y, y-(.007+.004*smooth(L-.05, L, a)+.003*smooth(.05, .0, a)))); sole = slab-.0
    U = ndi.gaussian_filter(np.minimum(up, sole).reshape(n), .75)
    V, T, _, _ = measure.marching_cubes(U, 0, spacing=(h,)*3); V = V+lo; T = T[:, ::-1]; V = G.relax(V, T, 3)
    cut = lambda p: np.interp(F.loc(p)[:, 0], [-.02, .03, .07, .11, .125, .15], [.078, .070, .056, .066, .090, .2])-p[:, 1]
    V, T, _ = G.clip(V, T, cut, .0012); return V, T[:, ::-1], F


def babouche(P, h=.0034):
    F = Foot(P); q = P.V[np.unique(F.fv)]; lo, hi = np.array([q[:, 0].min()-.03, -.025, q[:, 2].min()-.035]), np.array([q[:, 0].max()+.03, .125, q[:, 2].max()+.075]); n = np.ceil((hi-lo)/h).astype(int)
    g, d = sdf_foot(F, h, lo, hi, n); c = F.loc(g); a, y = c[:, 0], c[:, 2]; L = F.L+.035; f = ndi.gaussian_filter(d.reshape(n), 2.6).ravel()-.0045
    pl = plan(F, c, .0035, .035, 1.25, .004); top = np.interp(a, [0, .10, .15, L-.07, L-.02, L], [.10, .085, .064, .042, .026, .016]); sx, sl, sr = F.outline(.0035); sm = (c[:, 1]-np.interp(a, sx, (sl+sr)/2))/np.interp(a, sx, (sr-sl)/2); up = smin(f, np.maximum(smax(pl, y-top*(1-.30*np.clip(np.abs(sm), 0, 1.2)**2.2), .008)+.03*smooth(.14, .09, a), .003-y), .010); up = np.maximum(up, pl-.001)
    sole = np.maximum(plan(F, c, .0060, .038, 1.25, .004), np.maximum(-.008-y, y-.001)); U = ndi.gaussian_filter(np.minimum(up, sole).reshape(n), .75); V, T, _, _ = measure.marching_cubes(U, 0, spacing=(h,)*3); V = V+lo; T = T[:, ::-1]; V = G.relax(V, T, 3)
    cut = lambda p: np.interp(F.loc(p)[:, 0], [-.02, .02, .06, .10, .125, .145], [.018, .016, .014, .040, .075, .2])-p[:, 1]
    V, T, _ = G.clip(V, T, cut, .0012); return V, T[:, ::-1], F


def sneaker_paint(F, palet=None):
    L = F.L+.012; C = lambda h: (lambda h: np.array([int(h[i:i+2], 16) for i in (1, 3, 5)])/255.)((palet or {}).get(h, h))
    def parts(p):
        c = F.loc(p); a, b, y = c.T; x, l, r = F.outline(.0045); m = np.interp(a, x, (l+r)/2); hw = np.interp(a, x, (r-l)/2); s = (b-m)/hw
        sole = smooth(.0095, .0070, y-.004*smooth(L-.05, L, a)); tongue = smooth(.44, .36, np.abs(s)+.35*smooth(.19, .23, a)*0)*smooth(.105, .115, a)*smooth(L-.080, L-.092, a)*(y > .03)
        guard = smooth(-.0015, .0015, (a-(L-.070))+ .055*np.clip(np.abs(s), 0, 1.1)**2*0 - np.maximum(y-.020, 0)*1.15 + .004)*(1-sole); guard = np.maximum(guard, smooth(.022, .0195, y-.010*smooth(.12, L-.05, a))*smooth(.13, .135, a)*(1-sole))
        heel = smooth(.0015, -.0015, a-.052+np.maximum(y-.03, 0)*.55)*(1-sole)*(y < .062); return a, s, y, sole, tongue, guard, heel
    def laces(a, s): k = (a-.118)/.0155; i = np.round(k); return smooth(.30, .20, np.abs(k-i+.10*np.sign(s)*np.abs(s)))*(i >= 0)*(i <= 5)*smooth(.60, .55, np.abs(s))
    def col(p, n, q=None):
        a, s, y, sole, tongue, guard, heel = parts(p); nn = fbm(p, 30, 4, 3)[:, None]; fine = vnoise(p, 420, 5)[:, None]; w = np.ones((len(p), 1))
        c = w*C('#dcd8d0')*(1+.035*nn+.02*fine); c = c*(1-.10*smooth(.02, -.005, y)[:, None]); su = C('#8b7b6d')*(1+.10*nn+.10*fine); c = c+(su-c)*np.maximum(guard, heel*.9)[:, None]
        c = c+(C('#cfcac1')*(1+.03*nn)-c)*(tongue*(1-guard))[:, None]; lc = laces(a, s)*(y > .035)*(1-guard); c = c+(C('#ece8df')*(1+.05*fine)-c)*lc[:, None]
        k = (a-.118)/.0155; i = np.round(k); eye = smooth(.0032, .0024, np.hypot((k-i)*.0155, (np.abs(s)-.62)*.036))*(i >= 0)*(i <= 5)*(y > .035); c = c*(1-.8*eye[:, None])
        so = C('#b9a283')*(1+.10*nn+.05*fine); line = smooth(.0010, .0004, np.abs(y-.0035)); so = so*(1-.35*line[:, None])*(1-.32*smooth(-.006, -.021, y)[:, None]); c = c+(so-c)*sole[:, None]; c *= 1-.16*np.clip(nn, 0, 1)*smooth(.05, .0, y)[:, None]; return np.clip(c, 0, 1)
    def hgt(p, q=None):
        a, s, y, sole, tongue, guard, heel = parts(p); g = np.maximum(guard, heel); st = np.exp(-((g-.5)/.22)**2); lc = laces(a, s)*(y > .035)*(1-guard)
        return .0009*g-.0010*st*(1-sole)+.0016*lc+.00010*vnoise(p, 420, 5)*g-.0006*smooth(.0012, .0003, np.abs(y-.0035))*sole+.0005*tongue
    return col, hgt


def babouche_paint(F):
    C = lambda h: np.array([int(h[i:i+2], 16) for i in (1, 3, 5)])/255.
    def col(p, n, q=None):
        c = F.loc(p); a, b, y = c.T; x, l, r = F.outline(.0035); m = np.interp(a, x, (l+r)/2); nn = fbm(p, 26, 4, 8)[:, None]; fine = vnoise(p, 380, 6)[:, None]; k = np.ones((len(p), 1))*C('#d8a62e')*(1+.09*nn+.035*fine); seam = smooth(.0016, .0006, np.abs(b-m))*(y > .02); k = k*(1-.28*seam[:, None])
        s = smooth(.0012, -.0006, y)[:, None]; k = k*(1-s)+s*C('#8a6238')*(1+.12*nn); return np.clip(k*(1-.18*smooth(.03, .0, y)[:, None]), 0, 1)
    def hgt(p, q=None): c = F.loc(p); a, b, y = c.T; x, l, r = F.outline(.0035); m = np.interp(a, x, (l+r)/2); return -.0007*np.exp(-((b-m)/.0011)**2)*(y > .02)+.00012*vnoise(p, 300, 4)+.0003*fbm(p, 50, 3, 9)
    return col, hgt
