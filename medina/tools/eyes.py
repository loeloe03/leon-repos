"""Oogopening: meet de ooglidranden van het basismodel, zet ze op een opgegeven amandelvorm en houdt ze op de oogbol.
Levert ook de randen zelf, waarop wimpers, randschaduw en het knipperen worden gebouwd."""
import os, numpy as np
import human as H

# amandelvorm t.o.v. het midden van de oogbol (dm): x naar buiten; binnenhoek, bovenrand, buitenhoek, onderrand
MARCO = dict(inn=(-.145, -.038), out=(.150, -.016), up=[(-.105, -.002), (-.06, .019), (-.01, .028), (.05, .024), (.105, .006)], lo=[(-.10, -.047), (-.03, -.053), (.03, -.0535), (.09, -.043)])
MILD = dict(inn=(-.135, -.030), out=(.146, -.012), up=[(-.10, .006), (-.055, .028), (-.005, .037), (.05, .031), (.10, .012)], lo=[(-.095, -.043), (-.03, -.052), (.03, -.052), (.09, -.039)])


def ball(base, v):
    """midden en straal van de linkeroogbol (uit de oog-proxy)."""
    p = H.proxy(os.environ['MH_ASSETS']+'/proxies/eyes/HighPolyEyes/HighPolyEyes.json'); q = H.fit(p, v); q = q[q[:, 0] > 0]; lo, hi = q.min(0), q.max(0); R = (hi[0]-lo[0]+hi[1]-lo[1])/4
    return np.array([(lo[0]+hi[0])/2, (lo[1]+hi[1])/2, hi[2]-R]), R


def _depth(V, F, c, r, n):
    T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]); P = V[T][:, :, :2]-c[:2]; T = T[(P.min(1) < r).all(1) & (P.max(1) > -r).all(1)]; g = (np.arange(n)+.5)*2*r/n-r; Z = np.full((n, n), -9.)
    for t in T:
        a, b, d = V[t]-c; k = (b[0]-a[0])*(d[1]-a[1])-(b[1]-a[1])*(d[0]-a[0])
        if abs(k) < 1e-12: continue
        i0, i1 = np.searchsorted(g, [min(a[0], b[0], d[0]), max(a[0], b[0], d[0])]); j0, j1 = np.searchsorted(g, [min(a[1], b[1], d[1]), max(a[1], b[1], d[1])])
        if i1 <= i0 or j1 <= j0: continue
        X, Y = np.meshgrid(g[i0:i1], g[j0:j1]); u = ((X-a[0])*(d[1]-a[1])-(Y-a[1])*(d[0]-a[0]))/k; w = ((b[0]-a[0])*(Y-a[1])-(b[1]-a[1])*(X-a[0]))/k; z = a[2]+u*(b[2]-a[2])+w*(d[2]-a[2])
        m = (u >= -1e-6) & (w >= -1e-6) & (u+w <= 1+1e-6); S = Z[j0:j1, i0:i1]; S[m] = np.maximum(S[m], z[m])
    return g, Z


def margin(base, v, c, R, n=40, res=300, F=None):
    """boven- en onderrand van de opening als (n,3)-lijnen van binnen- naar buitenhoek, t.o.v. c."""
    g, Z = _depth(v, base.fv[base.groups == 'body'] if F is None else F, c, .22, res); X, Y = np.meshgrid(g, g); E = np.sqrt(np.maximum(R*R-X*X-Y*Y, 0)); op = (E > Z) & (X*X+Y*Y < R*R*.995)
    from scipy import ndimage as ndi
    lab, k = ndi.label(op); op = lab == (np.argmax(np.bincount(lab.ravel())[1:])+1); cols = np.nonzero(op.sum(0) >= 1)[0]; U, L = [], []
    for i in np.interp(np.linspace(0, 1, n), [0, 1], [cols[0], cols[-1]]).round().astype(int):
        j = np.nonzero(op[:, i])[0]; a, b = min(j.max()+2, res-1), max(j.min()-2, 0); U.append([g[i], g[j.max()], Z[a, i]]); L.append([g[i], g[j.min()], Z[b, i]])
    return np.array(U), np.array(L)


def curve(sh, x01, up):
    p = np.array([sh['inn'], *sh['up' if up else 'lo'], sh['out']]); from_ = (p[:, 0]-p[0, 0])/(p[-1, 0]-p[0, 0])
    from scipy.interpolate import PchipInterpolator
    s = x01; return np.c_[p[0, 0]+s*(p[-1, 0]-p[0, 0]), PchipInterpolator(from_, p[:, 1])(s)]


def on_ball(xy, R, th=.010):
    r2 = (xy**2).sum(-1); return np.sqrt(np.maximum((R+th*R/.1513)**2-r2, (.36*R)**2))


def spread(P, M, D, k=.035, far=.27, near=.02):
    """genormaliseerde verspreiding van randverplaatsingen D (op M) naar punten P, met uitloop."""
    d = np.linalg.norm(P[:, None]-M[None], axis=2); w = np.exp(-(d/k)**2)+1e-9*np.exp(-(d/(k*6))**2)+1e-14; dm = d.min(1); f = np.clip(1-(dm-near)/(far-near), 0, 1); f = f*f*(3-2*f)
    return (w@D)/w.sum(1, keepdims=True)*f[:, None]


def reshape(base, v, sh=MARCO):
    c, R = ball(base, v); U, L = margin(base, v, c, R); o = v.copy(); t = lambda M: (M[:, 0]-U[0, 0])/(U[-1, 0]-U[0, 0]); kk = R/.1513
    TU, TL = curve(sh, t(U), True)*kk, curve(sh, t(L), False)*kk; TU, TL = np.c_[TU, on_ball(TU, R)], np.c_[TL, on_ball(TL, R)]; M, D = np.r_[U, L], np.r_[TU-U, TL-L]; k = np.arange(len(v)) < 13380
    for s in (1, -1):
        q = v*[s, 1, 1]-c; m = k & (np.abs(q[:, 0]) < .5) & (np.abs(q[:, 1]) < .45) & (q[:, 2] > -.16); o[m] += spread(q[m], M, D)*[s, 1, 1]
    # dezelfde randen in de nieuwe vorm: daarop komen wimpers en knipperen
    base._lids = dict(c=c, R=R, U=TU, L=TL, sh=sh); return o


def measure(base, v, F):
    """meet de randen opnieuw op het verfijnde hoofd."""
    l = base._lids; l['U'], l['L'] = margin(base, v, l['c'], l['R'], F=F)


def close(base, v, D=None):
    """knippermorph: de bovenrand schuift over de oogbol tot op de onderrand, de huid erboven rekt mee."""
    l = base._lids; c, R, U, L = l['c'], l['R'], l['U'], l['L']; kk = R/.1513; k = np.ones(len(v), bool); o = np.zeros_like(v); st = lambda a, b, x: (lambda t: t*t*(3-2*t))(np.clip((x-a)/(b-a), 0, 1))
    for s in (1, -1):
        q = v*[s, 1, 1]-c; x = q[:, 0]; m = np.nonzero(k & (x > U[0, 0]-.02*kk) & (x < U[-1, 0]+.03*kk) & (np.abs(q[:, 1]) < .25*kk) & (q[:, 2] > -.10*kk))[0]; q, x = q[m], x[m]
        yu, yl = np.interp(x, U[:, 0], U[:, 1]), np.interp(x, L[:, 0], L[:, 1]); h = yu-yl; e = st(0, .10, (x-U[0, 0])/(U[-1, 0]-U[0, 0]))*st(1, .92, (x-U[0, 0])/(U[-1, 0]-U[0, 0])); up = q[:, 1] > (yu+yl)/2
        lift = .14*h*e; dy = np.where(up, -(h-lift+.004*kk)*st(.125*kk, .0, q[:, 1]-yu), lift*st(.07*kk, 0., yl-q[:, 1])); y = q[:, 1]+dy; hid = q[:, 2] < on_ball(q[:, :2], R, -.012)-.004*kk     # binnenkant van het lid
        zz = np.maximum(q[:, 2], on_ball(np.c_[x, y], R, np.where(up, .016, .010))); dz = np.where(hid, 0, zz-q[:, 2]); f = np.where(up, st(.125*kk, .02*kk, q[:, 1]-yu), st(.07*kk, .0, yl-q[:, 1])); o[m] = np.c_[0*x, dy, dz*f]
    return o


def squint(base, v, up=-.009, lo=.017):
    """kleine vernauwing voor de lach (onderlid omhoog)."""
    l = base._lids; c, U, L = l['c'], l['U'], l['L']; b = np.sin(np.linspace(0, np.pi, len(U)))[:, None]; k = np.ones(len(v), bool); o = np.zeros_like(v)
    for s in (1, -1):
        q = v*[s, 1, 1]-c; m = np.nonzero(k & (np.abs(q[:, 0]) < .5) & (np.abs(q[:, 1]) < .45) & (q[:, 2] > -.16))[0]; o[m] = spread(q[m], np.r_[U, L], np.r_[b*[0, up, 0], b*[0, lo, 0]]*l['R']/.1513, far=.22)
    return o


def ylid(base, x, up):
    """hoogte van de rand bij x (t.o.v. het oogmidden, buiten = +)."""
    M = base._lids['U' if up else 'L']; return np.interp(x, M[:, 0], M[:, 1])
