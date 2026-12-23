"""Stofsimulaties per kledingstuk. gebruik: python sims.py <persoon> <stuk>  -> $SP/sim/<persoon>_<stuk>.npz"""
import os, sys, time
import numpy as np
from scipy.spatial import cKDTree
import human as H, garment as G
from persons import Person
from raster import smooth, vnoise

OUT = os.environ['SP']+'/sim'; os.makedirs(OUT, exist_ok=True); STEPS = (0, .25, .5, .75, 1)


def arms(P):
    j = P.jr(); B = H.BI; e, h, s = j[B['loarmL']], j[B['handL']], j[B['uparmL']]; f = h-e; L = np.linalg.norm(f); f = f/L
    def fn(p): q = np.c_[np.abs(p[:, 0]), p[:, 1:]]; return ((q-e)*f).sum(1), q, np.linalg.norm(np.cross(q-e, f), axis=1)
    return fn, L, e, h, s


def sleeve_cut(arm, elb, cut):
    def g(p): t, q, rd = arm(p); return np.where((q[:, 0] > elb[0]*.8) & (rd < .17) & (t > -.05), cut-t, .05)
    return g


def finish(P, V, F, pin, frames, name, it=14, W=None, extra_body=None, **kw):
    Wc = G.smooth_weights(G.transfer(V, P.rest()[:13380], P.W[:13380]), F, it) if W is None else W
    ck = [P.pose(P.back(V), Wc, P.mats(t)) for t in STEPS]; bk = [P.pose(P.v, P.W, P.mats(t)) for t in STEPS]; bF = P.bF
    out = G.simulate(ck, F, bk, bF, pin, frames=frames, log=f'{P.name} {name}', **kw)
    np.savez_compressed(f'{OUT}/{P.name}_{name}.npz', V=out, F=F, W=Wc, V0=ck[-1], pin=pin); return out


def jacket(P):
    v0 = P.rest(); j = P.jr(); B = H.BI; arm, La, elb, hand, sho = arms(P); hip, neck = j[B['hips']], j[B['neck']]; hem = hip[1]-.045
    def off(p):
        t, q, _ = arm(p); a = smooth(sho[0]-.01, sho[0]+.06, q[:, 0]); y = p[:, 1]
        to = np.interp(y, [hem-.02, hem+.045, hem+.09, hem+.20, hem+.38, sho[1]-.02, sho[1]+.05, neck[1]], [.011, .012, .030, .034, .028, .022, .015, .012])*(1.35 if P.name == 'justin' else 1.12 if P.name == 'leon' else 1)      # ruime hoodie, dikke jas
        ar = np.interp(t, [-.30, -.12, 0, .10, La-.07, La-.035, La+.05], [.022, .027, .028, .027, .023, .008, .006]); return to*(1-a)+ar*a
    V, F = G.shell(v0, P.bF, [-.66, hem-.06, -.26], [.66, neck[1]+.10, .36], off, h=.0085, blur=1.0); V = G.relax(V, F, 8); t, q, _ = arm(V)
    V, F, _ = G.clip(V, F, lambda p: p[:, 1]-hem); V, F, _ = G.clip(V, F, lambda p: neck[1]+.004+.10*np.clip(-(p[:, 2]-neck[2]), -.13, .05)-p[:, 1])
    V, F, _ = G.clip(V, F, sleeve_cut(arm, elb, La-.002)); F = F[:, ::-1]
    t, q, _ = arm(V); isa = q[:, 0] > elb[0]*.85; pin = np.zeros(len(V)); pin[V[:, 1] < hem+.045] = 1; pin[isa & (t > La-.045)] = 1
    e, c = G.edges(F); bd = np.unique(e[c == 1]); bn = bd[V[bd, 1] > neck[1]-.12]; d = cKDTree(V[bn]).query(V)[0]; pin = np.maximum(pin, (d < .02)*.9)
    finish(P, V, F, pin, (22, 18), 'jacket', slack=.022, bend=5, tension=20, quality=5)


def tee(P, cut=.55, name='tee', slack=.02, wide=1.0):
    """voetbalshirt: korte mouw tot halverwege de bovenarm."""
    v0 = P.rest(); j = P.jr(); B = H.BI; arm, La, elb, hand, sho = arms(P); hip, neck = j[B['hips']], j[B['neck']]; hem = hip[1]-.10; Lu = np.linalg.norm(elb-sho); long = cut >= 1
    u = (elb-sho)/Lu; ta = lambda p: ((np.c_[np.abs(p[:, 0]), p[:, 1:]]-sho)*u).sum(1)
    def off(p):
        t, q, _ = arm(p); a = smooth(sho[0]-.01, sho[0]+.06, q[:, 0]); y = p[:, 1]; to = np.interp(y, [hem-.02, hem+.10, hem+.30, sho[1]-.10, sho[1]+.04, neck[1]], [.026, .026, .020, .014, .008, .006])*wide
        ar = np.interp(ta(p), [0, .10, Lu*cut, Lu], [.012, .020, .026, .026]) if not long else np.interp(t, [-.30, -.12, 0, .10, La], [.014, .018, .020, .020, .020]); return to*(1-a)+ar*a
    V, F = G.shell(v0, P.bF, [-.66, hem-.06, -.30], [.66, neck[1]+.10, .40], off, h=.0085, blur=.8); V = G.relax(V, F, 8)
    V, F, _ = G.clip(V, F, lambda p: p[:, 1]-hem); V, F, _ = G.clip(V, F, lambda p: neck[1]-.012+.22*np.clip(-(p[:, 2]-neck[2]), -.13, .05)-p[:, 1])
    V, F, _ = G.clip(V, F, sleeve_cut(arm, elb, La-.01) if long else (lambda p: np.where((np.abs(p[:, 0]) > sho[0]+.02) & (p[:, 1] > elb[1]-.12), Lu*cut-ta(p), .05))); F = F[:, ::-1]
    e, c = G.edges(F); bd = np.unique(e[c == 1]); bn = bd[V[bd, 1] > neck[1]-.12]; d = cKDTree(V[bn]).query(V)[0]; pin = (d < .02)*1.0
    finish(P, V, F, pin, (20, 20), name, slack=slack, bend=.4, tension=15, quality=5)


def jeans(P, fit=1.0, name='jeans'):
    """slimfit spijkerbroek; te lange pijpen stapelen zich op de schoen."""
    v0 = P.rest(); j = P.jr(); B = H.BI; hip, th, kn, an = j[B['hips']], j[B['thighL']], j[B['shinL']], j[B['footL']]; top = hip[1]+.085; low = .062
    def off(p):
        y = p[:, 1]; return np.interp(y, [0, an[1]+.02, an[1]+.14, kn[1]-.06, kn[1]+.10, th[1]-.12, th[1], top], [.020, .019, .014, .013, .013, .012, .010, .009])*fit
    V, F = G.shell(v0, P.bF, [-.40, low-.05, -.26], [.40, top+.05, .30], off, h=.0075, blur=.8); V = G.relax(V, F, 8)
    V, F, _ = G.clip(V, F, lambda p: p[:, 1]-low); V, F, _ = G.clip(V, F, lambda p: top-p[:, 1]); F = F[:, ::-1]; y = V[:, 1]
    # kniebocht en enkel iets rekken: extra stof voor plooien
    pin = smooth(top-.04, top-.005, y); lowp = smooth(low+.035, low, y)*.55; pin = np.maximum(pin, lowp)
    W = G.transfer(V, v0[:13380], P.W[:13380]); lr = smooth(-.02, .02, V[:, 0]); W = G.smooth_weights(W, F, 10)
    finish(P, V, F, pin, (16, 22), name, W=W, slack=.035, bend=1.5, tension=18, quality=5, dist=.003)


def djellaba(P, sleeve=1.0, hemh=.10, wide=1.0):
    """lang gewaad met wijde mouwen."""
    v0 = P.rest(); j = P.jr(); B = H.BI; arm, La, elb, hand, sho = arms(P); hip, neck = j[B['hips']], j[B['neck']]; chest = sho[1]-.12
    tz = np.interp(np.linspace(0, 2, 60), np.linspace(0, 2, 60), np.zeros(60)); bd = v0[:13380]; tors = bd[np.abs(bd[:, 0]) < .2]; belly = max(tors[np.abs(tors[:, 1]-hip[1]-.12) < .05][:, 2].max(), .12)
    def ex(p, f):      # rok: ellipsvormige kegel vanaf de borst tot de enkels, zacht verenigd met de romp
        y = p[:, 1]; k = np.clip((chest-y)/(chest-hemh), 0, 1); w = np.interp(k, [0, .25, .5, 1], [.165, .200, .235, .300])*wide; d = np.interp(k, [0, .25, .5, 1], [.115, .150, .175, .235])*wide; d = np.maximum(d, belly*.98+.012)
        r = np.hypot(p[:, 0]/w, (p[:, 2]-.005)/d); g = (r-1)*np.minimum(w, d); g = np.maximum(g, y-chest); h = np.clip(.5+.5*(f-g)/.03, 0, 1); return f*(1-h)+g*h-.03*h*(1-h)
    def off(p):
        t, q, _ = arm(p); a = smooth(sho[0]-.01, sho[0]+.07, q[:, 0]); y = p[:, 1]; to = np.interp(y, [0, chest, sho[1]+.03, neck[1]], [.02, .030, .016, .012])
        ar = np.interp(t, [-.30, -.12, 0, .12, La, La+.05], [.024, .036, .046, .056, .064, .068])*sleeve; return to*(1-a)+ar*a
    V, F = G.shell(v0, P.bF, [-.72, hemh-.05, -.34], [.72, neck[1]+.10, .42], off, h=.0115, blur=1.0, extra=ex); V = G.relax(V, F, 8); t, q, rd = arm(V)
    V, F, _ = G.clip(V, F, lambda p: p[:, 1]-hemh); V, F, _ = G.clip(V, F, lambda p: neck[1]-.002+.12*np.clip(-(p[:, 2]-neck[2]), -.13, .05)-p[:, 1]); V, F, _ = G.clip(V, F, sleeve_cut(arm, elb, La-.015)); F = F[:, ::-1]
    # rok-gewichten: links/rechts mee met de dijen, naar beneden steeds meer
    W = G.transfer(V, v0[:13380], P.W[:13380]); W = G.smooth_weights(W, F, 20); y = V[:, 1]; sk = smooth(hip[1]+.06, hip[1]-.12, y)*(np.abs(V[:, 0]) < .36); lr = smooth(-.13, .13, V[:, 0]); dn = smooth(hip[1]-.05, .35, y); sh = smooth(.62, .15, y)*.55
    Wn = np.zeros_like(W); Wn[:, B['hips']] = 1-.72*dn
    for s_, w in (('L', lr), ('R', 1-lr)): Wn[:, B['thigh'+s_]] = .72*dn*w*(1-sh); Wn[:, B['shin'+s_]] = .72*dn*w*sh
    W = G.smooth_weights(W*(1-sk[:, None])+Wn*sk[:, None], F, 8)
    e, c = G.edges(F); bd = np.unique(e[c == 1]); bn = bd[V[bd, 1] > neck[1]-.12]; d = cKDTree(V[bn]).query(V)[0]; pin = (d < .025)*1.0
    finish(P, V, F, pin, (20, 26), 'djellaba', W=W, slack=.015, bend=.35, tension=10, quality=5, mass=.3)


def hood(P, kind='soft'):
    """capuchon: opstaande kraag rond de hals, achter een zak die op de rug valt."""
    soft = kind == 'soft'; j = P.J; B = H.BI; nk = j[B['neck']]; bs = np.load(f'{OUT}/{P.name}_{"jacket" if soft else "djellaba"}.npz'); GV, GF = bs['V'], bs['F']
    ring = next(r for r in G.rings(GF) if GV[r][:, 1].min() > nk[1]-.16); ring = GV[ring]; cen = ring.mean(0); a = np.arctan2(ring[:, 0], ring[:, 2]-cen[2]); o = np.argsort(a); ring, a = ring[o], a[o]
    nu, nv = 92, 44; per = np.r_[a-2*np.pi, a, a+2*np.pi]; al = lambda t: np.stack([np.interp(t, per, np.tile(ring[:, k], 3)) for k in range(3)], 1)
    gap = .012 if soft else .10                                               # voor: rits dicht / open v-hals
    u = np.linspace(0, 1, nu); t = gap+u*2*(np.pi-gap); base = al(np.where(t > np.pi, t-2*np.pi, t)); fr0 = np.minimum(u, 1-u)*2; back = smooth(.18, .80, fr0)
    G_ = np.zeros((nv, nu, 3)); hf = .044 if soft else .030
    # achter: van de halsnaad omlaag langs de rug (binnenwand), onderin omkeren en aan de buitenkant weer omhoog naar de rand
    pr = np.array([[0, 0, 0], [.10, .012, .012], [.24, .020, -.035], [.40, .030, -.108], [.50, .056, -.128], [.62, .084, -.090], [.80, .084, -.005], [1, .046, .052]]) if soft else np.array([[0, 0, 0], [.08, .012, .012], [.22, .018, -.05], [.42, .028, -.19], [.50, .045, -.215], [.60, .070, -.17], [.80, .078, -.03], [1, .055, .042]])
    tip = np.exp(-((u-.5)/.10)**2) if not soft else 0*u
    for i, s in enumerate(np.linspace(0, 1, nv)):
        rad, hgt = np.interp(s, pr[:, 0], pr[:, 1]), np.interp(s, pr[:, 0], pr[:, 2]); dn = np.exp(-((s-.5)/.13)**2); fh = s*hf; fr = np.interp(s, [0, .4, 1], [0, .008, .010 if soft else .016])
        tt = gap+(.13*s**1.5 if soft else 0); tt = tt+u*2*(np.pi-tt); bb = al(np.where(tt > np.pi, tt-2*np.pi, tt)); out = np.c_[np.sin(tt), np.zeros(nu), np.cos(tt)]      # kraag valt bovenaan iets open
        G_[i] = bb + out*(rad*back+fr*(1-back))[:, None] + np.array([0, 1, 0])*(hgt*back+fh*(1-back)-dn*tip*.10)[:, None]
    # nergens door de hals of kin: buiten het lichaam duwen
    V = G_.reshape(-1, 3); bv = P.V[:13380]; bn = H.normals(P.V, P.bF)[:13380]; tr = cKDTree(bv)
    for _ in range(6): d, i = tr.query(V); g = ((V-bv[i])*bn[i]).sum(1); m = (g < .008) & (d < .06); V[m] += bn[i[m]]*(.008-g[m])[:, None]; S = V.reshape(nv, nu, 3); S[1:-1, 1:-1] = .5*S[1:-1, 1:-1]+.125*(S[:-2, 1:-1]+S[2:, 1:-1]+S[1:-1, :-2]+S[1:-1, 2:])
    i = np.arange(nu*nv).reshape(nv, nu); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4); F = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    bk = np.tile(back, nv); V = V + np.stack([vnoise(V, 9, k) for k in range(3)], 1)*.005*bk[:, None]; pin = np.clip(1-bk*1.6, 0, 1); pin[:nu*2] = 1
    sv = np.repeat(np.linspace(0, 1, nv), nu); pin = np.maximum(pin, (.55 if soft else .35)*smooth(.90, 1, sv))          # zoom met koord houdt de rand op zijn plek
    CV = np.concatenate([P.V[:13380], GV]); CF = np.concatenate([P.bF, np.c_[GF, GF[:, -1:]]+13380])
    r = G.simulate([V, V], F, [CV, CV], CF, pin, frames=(2, 34), slack=.012, bend=5.0 if soft else 1.6, tension=20, quality=6, mass=.4, dist=.005, log=f'{P.name} hood')
    W = G.transfer(r, GV, bs['W']); np.savez_compressed(f'{OUT}/{P.name}_hood_{kind}.npz', V=r, F=F, W=W, V0=V, grid=(nv, nu))


if __name__ == '__main__':
    P = Person(sys.argv[1]); a = sys.argv[2]
    {'jacket': jacket, 'tee': tee, 'jeans': jeans, 'pyjama': lambda p: tee(p, 1.0, 'pyjama', .03, 1.2), 'broek': lambda p: jeans(p, 1.9, 'broek'), 'djellaba': djellaba, 'hood': hood, 'hoodd': lambda p: hood(p, 'djellaba')}[a](P)
