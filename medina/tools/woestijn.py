"""De woestijn achter de noordpoort: stadsmuur, garage met buggy's, oase, kasbah, Berberkamp, vliegtuigwrak, rotsboog en schansen.
Elke plek wordt rond (0, 0, 0) gebouwd en daarna op de duinen gezet. Botsvormen zijn capsules (x0, z0, x1, z1, straal, hoogte)."""
import numpy as np, shapely.geometry as sg, shapely.affinity as sa
from scipy import ndimage as ndi
from skimage import measure
from kit import *
from props import *
from medina import sail
import duinen as D

SAND, KLEI, STEEN = '#c98a55', '#bf7d4e', '#a8643c'


class Plek:
    """bouwt lokaal; verplaatst alles aan het eind naar de goede plek."""
    def __init__(s, K, W, naam, x, z, a=0., y=None): s.K, s.W, s.x, s.z, s.R = K, W, x, z, roty(a); s.y = float(W['hoog'](x, z)) if y is None else y; K.chunk = naam; s.n, s.o = len(K.p), len(K.occ)
    def __enter__(s): return s
    def bots(s, x0, z0, x1=None, z1=None, r=.3, h=3.): a = s.R@[x0, 0, z0]; b = s.R@[x0 if x1 is None else x1, 0, z0 if z1 is None else z1]; s.W['bots'].append([round(float(v), 2) for v in (a[0]+s.x, a[2]+s.z, b[0]+s.x, b[2]+s.z, r, s.y+h)])
    def grond(s, x, z): p = s.R@[x, 0, z]; return float(s.W['hoog'](p[0]+s.x, p[2]+s.z))-s.y
    def punt(s, naam, x, z): p = s.R@[x, 0, z]; s.W['at'][naam] = [round(float(p[0]+s.x), 2), round(float(p[2]+s.z), 2)]
    def __exit__(s, *e):
        t = np.array([s.x, s.y, s.z])
        for p in s.K.p[s.n:]: p['v'], p['n'] = p['v']@s.R.T+t, p['n']@s.R.T


def muur(K, a, b, h, col, inside, y0=-.8, th=.9, tand=True, **k):
    """lemen muur met kantelen."""
    F = Facade(K, a, b, inside, h, col, y0=y0, th=th, mat='rough'); F.k.update(res=2.2, noise=.07, dens=.55, **k)
    if tand:
        n = int(F.L//1.5)
        for i in range(n): K.box('rough', F.p((i+.5)*F.L/n, h+.28, -th/2), (.72, .62, th*.9), F.R, tint(col, seed=i % 5), bevel=.07, uvs=1/3.)
    return F


def toren(K, x, z, w, h, col, S=None, seed=1):
    """taps toelopende kasbahtoren met nissen en vlechtpatroon."""
    c = tint(col, seed=seed); H = [(0, 1.), (.55, .93), (1., .86)]
    for k, (U, N) in enumerate((((1, 0), (0, 1)), ((0, -1), (1, 0)), ((-1, 0), (0, -1)), ((0, 1), (-1, 0)))):
        U3, N3 = np.array([U[0], 0, U[1]], float), np.array([N[0], 0, N[1]], float); lean = nz(UP-N3*(.07*w/h)); o = np.array([x, -1., z])+N3*w/2-U3*w/2; P = sg.Polygon([(0, 0), (w, 0), (w*.93, h+1), (w*.07, h+1)])
        for q in ((.30, h*.62), (.62, h*.62), (.46, h*.36)): P = P.difference(sa.translate(arch('pointed', .34, .8, 0, 0, 8), w*(q[0]+.04), q[1]))
        K.slab('rough', o, U3, lean, P, .35, c=c, bevel=.05, res=1.6, noise=.05, uvs=1/3., dens=.5)
        for r in range(2):
            for i in range(6): K.box('rough', o+U3*w*(.18+.128*i)+lean*(h*.80+r*.34+.17*(i % 2))+N3*.02, (.22, .16, .12), np.stack([U3, UP, N3], 1), tint(col, seed=3), bevel=.02, uvs=.4)
    K.box('rough', (x, h-.35, z), (w*.80, .3, w*.80), None, c, bevel=.05, uvs=1/3.)
    for sx in (-1, 1):
        for sz in (-1, 1): K.box('rough', (x+sx*w*.36, h+.25, z+sz*w*.36), (w*.17, .9, w*.17), None, c, bevel=.09, uvs=1/3.); K.lathe('rough', np.array([x+sx*w*.36, h+.68, z+sz*w*.36]), [(w*.075, 0), (w*.05, .22), (0, .34)], 6, lin(col))


def rots(K, p, r, seed=0, col='#a5653d', squash=(1, .7, 1), mat='rough', n=30):
    """verweerde rots uit een ruisveld."""
    g = np.linspace(-1.5, 1.5, n); X = np.stack(np.meshgrid(g, g, g, indexing='ij'), -1); q = X.reshape(-1, 3)/np.array(squash); d = np.linalg.norm(q, axis=1)-1+.34*fbm(q+seed*7.1, 1.4, 4, seed)+.05*np.sin(q[:, 1]*17+3*vnoise(q, 1, seed)); V, F, _, _ = measure.marching_cubes(d.reshape(n, n, n), 0); V = (V/(n-1)*3-1.5)*r; F = F if (np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]])*V[F[:, 0]]).sum(1).mean() > 0 else F[:, ::-1]; laag = .86+.16*np.sin(V[:, 1]/r*13+fbm(V, .6/r, 2, 3)*3); K.add(mat, V+np.asarray(p, float), F, np.stack([V[:, 0]+V[:, 2]*.6, V[:, 1]*1.1+V[:, 2]*.3], 1)/3., lin(col)*laag[:, None], crease=55)


def sdf_mesh(f, lo, hi, st):
    lo, hi = np.array(lo, float), np.array(hi, float); n = np.ceil((hi-lo)/st).astype(int); g = np.stack(np.meshgrid(*[lo[i]+st*np.arange(n[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3); V, F, _, _ = measure.marching_cubes(ndi.gaussian_filter(f(g).reshape(n), .5), 0, spacing=(st,)*3); return V+lo, F


def cap(p, a, b, ra, rb): a, b = np.array(a, float), np.array(b, float); t = np.clip(((p-a)@(b-a))/((b-a)@(b-a)), 0, 1); return np.linalg.norm(p-a-t[:, None]*(b-a), axis=1)-(ra+(rb-ra)*t)


def kameel(K, zit=False, col='#c99a66', x=0, z=0, a=0., lijf=True):
    """dromedaris als vloeiend afstandsveld; kijkt naar +z."""
    y = -.95 if zit else 0; sm = lambda ds, k: -k*np.log(sum(np.exp(-np.clip(d, -.5, .6)/k) for d in ds))
    def f(p):
        p = p-[0, y, 0]; q = p*[1, 1, 1]; body = [cap(q*[1.15, 1, 1], (0, 1.42, -.62), (0, 1.40, .52), .38, .36), cap(q, (0, 1.62, -.12), (0, 1.98, -.10), .30, .10), cap(q, (0, 1.34, .62), (0, 1.12, 1.06), .24, .17), cap(q, (0, 1.12, 1.06), (0, 1.62, 1.44), .17, .12), cap(q, (0, 1.62, 1.44), (0, 2.02, 1.50), .12, .105), cap(q, (0, 2.05, 1.52), (0, 1.97, 1.86), .125, .075), cap(q, (0, 1.95, 1.62), (0, 1.90, 1.84), .08, .055)]; s = np.abs(p[:, 0]); m = np.c_[s, p[:, 1:]]
        body += [cap(m, (.19, 1.35, .52), (.20, .98, .55), .17, .10), cap(m, (.20, 1.35, -.72), (.21, .98, -.78), .20, .11), cap(m, (.09, 2.12, 1.46), (.14, 2.22, 1.40), .035, .02)]
        body += [cap(m, (.21, 1.0, .55), (.24, .99, .98), .085, .075), cap(m, (.24, .97, .98), (.25, .97, .50), .065, .06), cap(m, (.22, 1.0, -.78), (.30, 1.0, -.20), .10, .08), cap(m, (.30, .98, -.20), (.30, .97, -.80), .07, .06)] if zit else []
        body += [cap(q, (0, 1.45, -1.0), (0, .95, -1.12), .035, .03)]; return sm(body, .045)
    if lijf:
        V, F = sdf_mesh(f, (-.62, .55+y, -1.35), (.62, 2.40+y, 2.05), .034); V[:, 1] = np.maximum(V[:, 1], -.04 if zit else -9); n0 = len(K.p); haar = .80+.28*fbm(V*[1, .5, 1], 9, 3, 2); don = 1-.35*np.exp(-((V[:, 1]-y-2.0)/.12)**2)*(V[:, 2] < .3); R = roty(a); K.add('clay', V@R.T+[x, 0, z], F, V[:, [0, 1]]*.9, lin(col)*(haar*don)[:, None], crease=60)
        for sx in (-1, 1): K.lathe('glaze', np.array([sx*.092, 2.06+y, 1.62])@R.T+[x, 0, z], [(0, -.022), (.018, -.012), (.022, 0), (.018, .012), (0, .022)], 8, (.01, .008, .006))
        # zadeldeken met kwastjes
        def dek(u, v): t = (u-.5)*3.0; r = .44; yy = np.where(np.abs(t) < 1.2, 1.40+r*1.02*np.cos(np.clip(t, -1.5, 1.5)), 1.40+r*1.02*np.cos(1.2)-(np.abs(t)-1.2)*.44); xx = np.sin(np.clip(t, -1.35, 1.35))*r*.92; hump = .20*np.exp(-((v-.5)/.22)**2)*np.exp(-(t/.55)**2); return np.stack([xx, yy+hump+y+.02, -.58+v*.95], 1)@R.T+[x, 0, z]
        K.sheet('rugs', dek, 22, 12, (0, .5, .24, .74), two=True)
        for sx in (-1, 1):
            for i in range(7): q = np.array([sx*.42, 1.40+.16-.26+y, -.55+i*.148])@R.T+[x, 0, z]; K.tube('clay', [q, q-UP*.10], [.012, .022], 5, lin(['#b3202a', '#e0a53a', '#1f5fa8'][i % 3]))


def poort(K, W):
    with Plek(K, W, 'poort', *D.PLEK['poort'], y=.6) as P:
        F = muur(K, (-36, 0), (36, 0), 7.2, '#d79a69', (0, -5), th=1.2); F.hole(arch('horseshoe', 4.4, 5.4, 0, 0, 34), F.x(36)); F.done(dado=None, cornice=None); planks(K, F.R, F.p(F.x(36), 0, -.9), 5, 5.6, lin('#2f6f8f'), .12)
        for i in range(5): studs(K, F.R, F.p(F.x(36), 0, -.80), np.linspace(-1.9, 1.9, 9), [.5+i*.95], .05)
        for s in (-1, 1): toren(K, s*5.4, .3, 4.2, 10.5, '#cf8f5e', seed=2+s); toren(K, s*36, .3, 4.6, 9.2, '#cf8f5e', seed=5+s); P.bots(s*5.4, .3, r=2.5, h=10); P.bots(s*36, .3, r=2.7, h=10); P.bots(s*4, .5, s*36, .5, .7, 8); lantern(K, (s*2.9, 3.4, -1.1), 1.5, chain=.3)
        K.slab('zellige', F.p(F.x(36), 0, .10), F.U, UP, arch('horseshoe', 5.7, 6.35, 0, 0, 34).difference(arch('horseshoe', 4.5, 5.45, 0, 0, 34)), .22, bevel=.02, uvs=1/1.6, dens=.6)
        rng = np.random.default_rng(3)      # de stad erachter
        for i in range(26): x = -34+i*2.7+rng.uniform(-.8, .8); h = rng.uniform(5, 9.5); w = rng.uniform(3, 5.5); zz = 5+rng.uniform(0, 14); K.box('plaster', (x, h/2, zz), (w, h, 5), None, tint(['#e9d3ad', '#d9b98d', '#efe4cc', '#cfe0ea'][i % 4], seed=i % 7), bevel=.08, uvs=1/3.2)
        K.box('plaster', (15, 9, 14), (4.2, 18, 4.2), None, tint('#dca06c', seed=2), bevel=.06, uvs=1/3.2); K.box('plaster', (15, 18.3, 14), (4.8, .5, 4.8), None, tint('#efdcb8'), bevel=.08); K.box('plaster', (15, 20.2, 14), (2.2, 3.6, 2.2), None, tint('#dca06c'), bevel=.05); K.lathe('metal', np.array([15, 22, 14.]), [(1.0, 0), (.95, .5), (.55, 1.0), (.12, 1.3), (.2, 1.5), (0, 1.8)], 14, BRASS)
        for x, z, h in ((-13, -4, 7.5), (-20, -6, 6.2), (12, -3.5, 6.8), (25, -5, 7.4), (-29, -4, 6)): palm(K, (x, -.1, z), h, (.6, -.4)); P.bots(x, z, r=.35, h=8)
        for s in (-1, 1): pot(K, (s*3.3, 0, -1.4), .42, .7, '#b9683f'); plant(K, (s*3.3, .62, -1.4), 'olive', 2.0, 40); P.bots(s*3.3, -1.4, r=.5, h=1)
        P.punt('poort', 0, -1.6)


def garage(K, W):
    x, z = D.PLEK['garage']
    with Plek(K, W, 'garage', x, z, y=.6) as P:      # open aan de westkant (naar het plein)
        F = muur(K, (6, -7), (6, 7), 4.0, '#d9b98d', (0, 0), th=.4, tand=False); window(F, F.x(4), 1.5, 1.4, 1.2, 'rect', col='#2b8f94'); F.done(dado=(1.1, '#b5522f')); P.bots(6.2, -7, 6.2, 7, .35, 4)
        F = muur(K, (6, 7), (-1, 7), 4.0, '#d9b98d', (0, 0), th=.4, tand=False); F.done(dado=(1.1, '#b5522f')); P.bots(6, 7.2, -1, 7.2, .35, 4)
        for i, zz in enumerate((-7, -2.33, 2.33, 7)): K.tube('bark', [(-1.2, -.4, zz), (-1.2+.08*(i % 2), 3.35, zz)], [.10, .08], 9, lin('#8a6a45')); K.tube('bark', [(-1.6, 3.4, zz), (6, 3.75, zz)], [.08, .07], 8, lin('#8a6a45')); P.bots(-1.2, zz, r=.13, h=3.4)
        for i in range(24): K.tube('bark', [(-1.7+i*.33, 3.50+.0*i+(i*.33)*.045, -7.4), (-1.7+i*.33, 3.52+(i*.33)*.045, 7.4)], .026, 5, lin('#c9a566')*K.r.uniform(.8, 1.1), cap=False)
        sail(K, [(-1.5, 3.62, -7.2), (6, 3.95, -7.2), (6, 3.95, -2.3), (-1.5, 3.62, -2.3)], '#c4392f'); sail(K, [(-1.5, 3.62, 2.3), (6, 3.95, 2.3), (6, 3.95, 7.2), (-1.5, 3.62, 7.2)], '#e0a53a')
        table_ = lambda x, z, w, d: [K.box('wood', (x, .86, z), (w, .07, d), None, WOODL, uvs=1/1.6)]+[K.box('wood', (x+a*(w/2-.08), .42, z+b*(d/2-.08)), (.08, .84, .08), None, WOODD) for a in (-1, 1) for b in (-1, 1)]; table_(5.2, -4.4, .9, 3.4); P.bots(5.2, -5.8, 5.2, -3, .5, 1)
        for i in range(9): K.box('metal', (5.1+K.r.uniform(-.25, .25), .92, -5.8+i*.35), (.06, .04, .26), roty(K.r.uniform(0, 3)), lin('#8d8f94'), bevel=.01)
        for zz, n in ((5.6, 4), (4.6, 3), (-6.3, 2)):
            for i in range(n): band(K, (5.0+.06*(i % 2), .13+i*.26, zz), .40, .25, R=rotz(np.pi/2))
            P.bots(5.0, zz, r=.45, h=n*.26)
        for i, c in enumerate(('#2b5fa8', '#c4392f', '#3f7d4e')): vat(K, (3.6+i*.72, 0, 6.3-.1*(i % 2)), c); P.bots(3.6+i*.72, 6.3, r=.32, h=.9)
        rug_floor(K, (3.9, .0, 1.2), 2.2, 3.2, 3, .05); pouf(K, (3.4, 0, .4)); pouf(K, (4.4, 0, 2.2), c1='#1f5f6b'); table(K, (4.1, 0, 1.3)); teapot(K, (4.1, .53, 1.3)); glass(K, (4.3, .53, 1.4)); glass(K, (3.95, .53, 1.12)); P.bots(4.1, 1.3, r=.45, h=.6); lantern(K, (2, 3.3, 0), 1.3, chain=.35)
        P.punt('youssef', 2.2, -1.6); [P.punt(f'buggy{i}', -7.6-(i % 2)*.0, -5.4+i*3.5) for i in range(4)]; P.punt('garage', -2.5, -1.6)
        K.tube('bark', [(-3.2, -1, -9.4), (-3.2, 3.1, -9.4)], .07, 8, lin('#8a6a45')); K.tube('bark', [(-.6, -1, -9.4), (-.6, 3.1, -9.4)], .07, 8, lin('#8a6a45')); K.box('wood', (-1.9, 2.45, -9.4), (3.1, 1.25, .06), None, WOODL, uvs=1/1.6); P.bots(-3.2, -9.4, -.6, -9.4, .15, 3); W['at']['bord'] = [x-1.9, .6+2.45, z-9.4]


def vat(K, p, col): K.lathe('metal', np.asarray(p, float), [(.29, 0), (.30, .02), (.30, .28), (.315, .30), (.30, .32), (.30, .58), (.315, .60), (.30, .62), (.30, .88), (.28, .885), (.28, .87), (0, .87)], 18, lin(col)*.8)


def band(K, c, r, w, R=None, velg=True):
    """noppenband met velg; as langs x."""
    R = np.eye(3) if R is None else R; L = rotz(-np.pi/2); prof = [(r*.60, -w*.42), (r*.72, -w*.50), (r*.90, -w*.49), (r*.965, -w*.40), (r*.975, 0), (r*.965, w*.40), (r*.90, w*.49), (r*.72, w*.50), (r*.60, w*.42)]; K.lathe('plain', c, prof, 28, lin('#17161a'), R=R@L, crease=50)
    for i in range(18):
        for s in (-1, 0, 1): a = (i+.5*(s == 0))*np.pi/9; q = rotx(a); K.box('plain', np.asarray(c)+R@(q@np.array([s*w*.33, r*.985, 0])), (w*(.24 if s == 0 else .26), r*.07, r*.17), R@q, lin('#1e1c20'), bevel=.004)
    if velg: K.lathe('metal', c, [(r*.60, -w*.42), (r*.52, -w*.36), (r*.50, w*.10), (r*.30, w*.20), (r*.14, w*.24), (r*.13, w*.34), (0, w*.35)], 20, lin('#b9bcc2'), R=R@L); K.lathe('metal', c, [(0, -w*.2), (r*.5, -w*.15), (r*.58, -w*.40)][::-1], 20, lin('#55585e'), R=R@L)


def oase(K, W):
    with Plek(K, W, 'oase', *D.PLEK['oase'], y=0.) as P:
        yw = 1.55; a = np.linspace(0, 2*np.pi, 40, endpoint=False); K.add('water', np.r_[[[0, yw, 0]], np.c_[np.sin(a)*21, 0*a+yw, np.cos(a)*21]], [[0, i+1, (i+1) % 40+1] for i in range(40)], np.zeros((41, 2)), lin('#0f4a4c')); W['water'] = [float(P.x), yw, float(P.z), 14.0]; rng = np.random.default_rng(8)
        for i in range(30):
            an = i*2.399; r = 17+rng.uniform(0, 15)+4*np.sin(an*2); x, z = np.sin(an)*r, np.cos(an)*r/1.1; y = P.grond(x, z); palm(K, (x, y-.15, z), rng.uniform(4.5, 9), (rng.uniform(-1, 1), rng.uniform(-1, 1)), n=13, L=rng.uniform(1.9, 2.5)); P.bots(x, z, r=.32, h=y+8)
            if i % 3 == 0:
                for s in ((.8, .3), (-.5, .7)): plant(K, (x+s[0], P.grond(x+s[0], z+s[1])-.05, z+s[1]), 'herb', 1.7, 22)
        for i in range(34):      # riet langs het water
            an = i*.77+rng.uniform(0, .3); r = 13.2+rng.uniform(-.6, 1.0); x, z = np.sin(an)*r, np.cos(an)*r; y = P.grond(x, z)
            for k in range(7): d = rng.normal(0, .25, 2); K.tube('clay', [(x+d[0], y-.1, z+d[1]), (x+d[0]*1.3, y+.8, z+d[1]*1.3), (x+d[0]*2.1, y+rng.uniform(1.2, 1.9), z+d[1]*2.1)], [.014, .011, .003], 4, lin(['#7d8a3f', '#94964a', '#b3a45c'][k % 3]), cap=False)
        # rustplek met kleed, waterput en ezelkar
        x, z = 22, -8; y = P.grond(x, z); rug_floor(K, (x, y+.03, z), 2.6, 3.6, 1, .3); pouf(K, (x-.8, y+.02, z-1)); pouf(K, (x+.9, y+.02, z+.8), c1='#1f5f6b'); table(K, (x, y+.02, z)); teapot(K, (x, y+.55, z)); P.punt('oase', x, z); P.bots(x, z, r=.5, h=y+1)
        x, z = 14, 19; y = P.grond(x, z); K.lathe('rough', np.array([x, y-.5, z]), [(1.15, 0), (1.12, 1.35), (1.05, 1.42), (.80, 1.42), (.76, 1.3), (.76, .7), (0, .7)], 26, lin(STEEN), uvs=1/3.); [K.tube('bark', [(x+s*1.0, y, z), (x+s*.9, y+2.3, z)], .07, 8, lin('#8a6a45')) for s in (-1, 1)]; K.tube('bark', [(x-1.15, y+2.25, z), (x+1.15, y+2.25, z)], .06, 8, lin('#8a6a45')); K.tube('clay', [(x, y+2.2, z), (x, y+1.2, z)], .014, 5, lin('#c9ad78')); K.lathe('wood', np.array([x, y+.9, z]), [(.12, 0), (.15, .28), (.14, .28), (.11, .02), (0, .02)], 12, WOODD); P.bots(x, z, r=1.2, h=y+1.1)


def kasbah(K, W):
    with Plek(K, W, 'kasbah', *D.PLEK['kasbah']) as P:
        w = 19; h = 6.2
        for a, b, i in (((-w, -w), (w, -w), 0), ((w, -w), (w, w), 1), ((w, w), (-w, w), 2), ((-w, w), (-w, -w), 3)):
            a, b = np.array(a, float), np.array(b, float); m = (a+b)/2; F = muur(K, a, b, h, KLEI, m*2, th=.9)
            if i == 2: F.hole(arch('horseshoe', 5.2, 4.9, 0, 0, 30), F.L/2)
            F.done(); G_ = Facade(K, a*(1-.9/w), b*(1-.9/w), (0, 0), h-.9, '#cf9566', y0=-.6, th=.2, mat='rough'); G_.k.update(res=2.4, dens=.5)
            if i == 2: G_.hole(arch('horseshoe', 5.2, 4.9, 0, 0, 30), G_.L/2)
            else: [window(G_, G_.L/2+s*5.5, 1.4, .9, 1.3, 'horseshoe', col='#5a2f1c', grill=False) for s in (-1, 1)]; door(G_, G_.L/2, 1.3, 2.5, 'horseshoe', '#2f6f8f' if i else '#5a2f1c')
            G_.done(dado=(1.0, '#a8553a'))
            if i == 2: P.bots(-w, w, -3.2, w, .75, h); P.bots(3.2, w, w, w, .75, h)
            else: P.bots(*a, *b, .75, h)
        for i, (sx, sz) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))): toren(K, sx*w, sz*w, 6.4, 13+2.5*(i == 1), KLEI, seed=i+2); P.bots(sx*w, sz*w, r=3.6, h=14)
        toren(K, -7, -13.2, 5.2, 16.5, '#c98a58', seed=9); P.bots(-7, -13.2, r=2.9, h=16)
        # binnenplaats: fontein, sinaasappelbomen, kleed, schatkist
        K.lathe('zellige', np.array([0, 0, 0.]), [(2.3, -.2), (2.3, .5), (2.2, .58), (1.95, .58), (1.9, .50), (1.9, .15), (0, .15)], 8, uvs=1/1.6, crease=30); K.lathe('water', np.array([0, .42, 0.]), [(1.9, 0), (0, .0)], 24, lin('#0f5a5c')); K.lathe('marble', np.array([0, 0, 0.]), [(.25, .1), (.14, .5), (.12, .95), (.62, 1.12), (.66, 1.18), (.5, 1.15), (0, 1.1)], 18, lin('#eadfca')); P.bots(0, 0, r=2.4, h=1)
        for x, z in ((-9, 7), (9, 7), (9, -7)): tree(K, (x, -.1, z), 4.2, leaf='olive', crown=1.7, n=300, fruit=16); P.bots(x, z, r=.3, h=4)
        for i, (x, z) in enumerate(((-14, 2), (-14.6, 3.2), (-13.4, 3.6), (14, -4), (14.8, -5), (13.8, 11), (-6, 15.4), (6, 15.4))): jar(K, (x, 0, z), .8+.3*(i % 3), .28+.05*(i % 2), ['#b9683f', '#2b5fa8', '#c47a4c'][i % 3], i % 2); P.bots(x, z, r=.35, h=1.2)
        rug_floor(K, (12, .01, 2), 3, 4.4, 4, .1); P.punt('kasbah', 0, 5); P.punt('schat', 12, -14)
        K.box('wood', (12, .34, -14.6), (1.2, .56, .7), None, WOODD, bevel=.03, uvs=1/1.6); K.lathe('wood', np.array([12, .62, -14.6]), [(.35, -.6), (.35, .6)], 14, WOODD, R=rotz(np.pi/2), uvs=1/1.6)
        for s in (-.45, 0, .45): K.box('metal', (12+s, .36, -14.6), (.06, .62, .74), None, BRASS*.8, bevel=.01)
        P.bots(11.4, -14.6, 12.6, -14.6, .4, 1)


def tent(K, x, z, w, d, h, a, col, P):
    """zwarte nomadentent: doek over een nokpaal, voorkant open."""
    R = roty(a); o = np.array([x, 0, z]); hv = lambda u, v: h*(1-np.abs(2*u-1)**1.35*.80)*(1-.62*np.abs(2*v-1)**1.6)+.10*np.sin(u*np.pi*6)*np.sin(v*np.pi)*.5
    K.sheet('doek', lambda u, v: np.stack([(u-.5)*w, hv(u, v)-.12*np.sin(np.pi*4*u)**2, (v-.5)*d], 1)@R.T+o, 30, 20, (0, 0, w, d), lin(col), two=True)
    for i in range(7): u = (i+.5)/7; K.sheet('doek', lambda s, t, u=u: np.stack([(s-.5)*w*.10+(u-.5)*w, hv(np.full_like(s, u), t)+.012, (t-.5)*d], 1)@R.T+o, 2, 20, (0, 0, .4, d), lin(['#8c2f1c', '#d8b26a'][i % 2]), two=False, flip=True) if i % 2 else None
    for u in (.18, .5, .82):
        for v in (.06, .5, .94): q = np.array([(u-.5)*w, 0, (v-.5)*d])@R.T+o; hh = float(hv(np.array([u]), np.array([v]))[0]); K.tube('bark', [q-UP*.2, q+UP*(hh+.02)], [.05, .04], 7, lin('#7d5a36')); P.bots(q[0], q[2], r=.08, h=2)
    for u in (0, .33, .66, 1):
        for s in (-1, 1): p0 = np.array([(u-.5)*w, float(hv(np.array([u]), np.array([(s+1)/2]))[0]), s*d/2])@R.T+o; p1 = np.array([(u-.5)*w*1.15, -.05, s*(d/2+1.5)])@R.T+o; K.tube('clay', [p0, p1], .012, 4, lin('#c9ad78'), cap=False)
    K.sheet('doek', lambda u, v: np.stack([(u-.5)*w*.98, v*1.0, -np.full_like(u, d*.47)+.06*np.sin(u*30)], 1)@R.T+o, 40, 6, (0, 0, w, 1), lin('#b5522f'), two=True)


def kamp(K, W):
    with Plek(K, W, 'kamp', *D.PLEK['kamp']) as P:
        for i, (x, z, a) in enumerate(((0, -11, 0), (-11.5, 0, 1.5), (11, -1.5, -1.45))):
            tent(K, x, z, 8.2, 5.4, 2.9, a, ['#2a211d', '#3a2a22', '#241d1b'][i], P); R = roty(a)
            for k in range(2): q = np.array([-1.7+k*3.4, .02, .1])@R.T+[x, 0, z]; rug_floor(K, q, 2.8, 3.8, (i*2+k) % 6, -a)
            for k in range(4): q = np.array([-3+k*2, 0, -1.7])@R.T+[x, 0, z]; pouf(K, q, c1=['#a8552c', '#1f5f6b', '#8c2f1c', '#d98a1f'][k])
            q = np.array([0, 0, .6])@R.T+[x, 0, z]; table(K, q); teapot(K, q+UP*.53); lantern(K, np.array([0, 2.45, .2])@R.T+[x, 0, z], 1.4, chain=.3); P.bots(q[0], q[2], r=.45, h=1)
        for i in range(12): a = i*np.pi/6; rots(K, (np.sin(a)*1.0, .06, np.cos(a)*1.0), .19, i, '#8a6a58', n=12)
        for i in range(7): a = i*.9; K.tube('bark', [(np.sin(a)*.62, .06, np.cos(a)*.62), (np.sin(a)*.05, .50, np.cos(a)*.05)], [.055, .04], 7, lin('#3b2a20')); 
        P.bots(0, 0, r=1.1, h=.6); W['vuur'] = [float(P.x), float(P.y)+.1, float(P.z)]
        for i in range(5): a = -1.9+i*.95; pouf(K, (np.sin(a)*2.6, 0, np.cos(a)*2.6), c1=['#a8552c', '#1f5f6b', '#8c2f1c', '#d98a1f', '#3f6f4e'][i]); P.bots(np.sin(a)*2.6, np.cos(a)*2.6, r=.3, h=.4)
        for x, z, a, c in ((-8, 11, .7, '#c99a66'), (-4.6, 13.2, 1.1, '#b98352'), (8.4, 12, -.8, '#d9b283')): kameel(K, True, c, x, z, a); q = roty(a)@[0, 0, .3]; P.bots(x-q[0]*2, z-q[2]*2, x+q[0]*4, z+q[2]*4, .55, 1.4)
        P.punt('moha', 1.9, -2.6); P.punt('kamp', 0, 2.2)


def vliegtuig(K, W):
    with Plek(K, W, 'vliegtuig', *D.PLEK['vliegtuig'], a=.6) as P:
        T = rotx(-.10)@rotz(.16); o = np.array([0, .55, 0]); z = np.linspace(-8.5, 7.5, 26); r = 1.28*np.clip(np.minimum((z+9.6)/5.2, 1), .1, 1)**.7*np.where(z > 4.6, np.sqrt(np.clip(1-((z-4.6)/3.3)**2, 0, 1)), 1); a = np.linspace(0, 2*np.pi, 29); q = lambda p: p@T.T+o; streep = lin('#b23a2c'); wit = lin('#d7d2c6')
        V = np.stack([np.outer(r, np.sin(a)), np.outer(r, np.cos(a))+np.outer(np.where(z < -4, (-4-z)*.10, 0), 0*a+1), np.repeat(z[:, None], 29, 1)], -1).reshape(-1, 3); I = np.arange(26*29).reshape(26, 29); F = np.stack([I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]], -1).reshape(-1, 4); zz = V[F[:, 0], 2]; aa = np.abs(np.arctan2(V[F[:, 0], 0], V[F[:, 0], 1])); deur = (zz > .2) & (zz < 2.3) & (np.arctan2(V[F].mean(1)[:, 0], V[F].mean(1)[:, 1]) > .55) & (np.arctan2(V[F].mean(1)[:, 0], V[F].mean(1)[:, 1]) < 2.2); F = F[~deur]; vies = .78+.3*fbm(V, 1.2, 4, 4); C = np.where((np.abs(V[:, 1]-.18) < .22)[:, None], streep, wit)*vies[:, None]; K.add('metal', q(V), F, V[:, [2, 1]], C, crease=40); K.add('metal', q(V*[.965, .965, 1]), F[:, ::-1], V[:, [2, 1]], lin('#8f8a80'), crease=40)
        for zr in np.arange(-3, 5, 1.15):
            for s in (-1, 1): K.sheet('glass', lambda u, v, s=s, zr=zr: q(np.stack([s*(1.290+0*u)*np.cos((v-.5)*.34), .52+(v-.5)*.42, zr+(u-.5)*.40*s], 1)), 2, 4, col=lin('#1c2830'))
        for s, L_, dip in ((1, 7.5, -.04), (-1, 4.2, .10)): K.sheet('metal', lambda u, v, s=s: q(np.stack([s*(1.0+u*L_), -.35+dip*u*L_+.13*np.sin(np.pi*np.clip(v*1.02, 0, 1))**.7, 1.9-v*2.3*(1-.35*u)-u*.5], 1)), 14, 9, col=wit*.85, two=True)
        K.sheet('metal', lambda u, v: q(np.stack([.05*np.sin(np.pi*v), 1.2+u*2.4, -6.6-v*1.9*(1-.4*u)-u*1.0], 1)), 8, 6, col=streep, two=True)
        for s in (-1, 1): K.sheet('metal', lambda u, v, s=s: q(np.stack([s*(.2+u*2.7), .75+.05*np.sin(np.pi*v), -7.2-v*1.3*(1-.35*u)-u*.4], 1)), 6, 5, col=wit*.9, two=True)
        n = np.array([0, -.05, 7.55]); [K.box('metal', q(n+rotz(k*2.094+.5)@np.array([0, .85, .15*k])), (.16, 1.7, .05), T@rotz(k*2.094+.5)@rotx(.35*k), lin('#3b3d42')) for k in range(3)]; K.lathe('metal', q(n), [(.28, 0), (.2, .25), (0, .42)], 14, lin('#b23a2c'), R=T@rotx(np.pi/2))
        for i, (x, zz, k) in enumerate(((4, 6, 0), (-3.4, 4.8, 1), (3.2, -3.4, 2))): crate(K, (x, P.grond(x, zz)+.02, zz), (.9, .6, .65), k*.8, WOODL*.8); P.bots(x, zz, r=.55, h=1)
        P.bots(0, -8, 0, 7.4, 1.35, 2.2); P.bots(1.5, .8, 8, .3, .35, .5); P.punt('vliegtuig', 2.7, 2.4)


def boog(K, W):
    x, z = D.PLEK['boog']; a = .5
    with Plek(K, W, 'boog', x, z, a) as P:
        def f(p): t = np.arctan2(p[:, 1]-0, p[:, 0]/1.45); r = np.hypot(p[:, 0]/1.45, p[:, 1]*.92); ring = np.hypot(r-9.2, p[:, 2]/1.05)-(2.3+.9*np.abs(np.cos(t))**2+.6*np.exp(-((p[:, 0]+13)/4)**2)); return ring+1.5*fbm(p, .16, 4, 3)+.22*np.sin(p[:, 1]*1.9+2*vnoise(p, .2, 5))
        V, F = sdf_mesh(f, (-19, -2.5, -6), (19, 14.5, 6), .42); F = F if (np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]])*V[F[:, 0]]).sum(1).mean() > 0 else F[:, ::-1]; laag = .84+.20*np.sin(V[:, 1]*2.6+fbm(V, .2, 3, 6)*4); K.add('rough', V, F, np.stack([V[:, 0]+.6*V[:, 2], V[:, 1]*1.1], 1)/4., lin('#b06a42')*laag[:, None], crease=60); P.bots(-13.6, 0, r=3.6, h=8); P.bots(13.6, 0, r=3.4, h=8); P.punt('boog', 0, 0)


def los(K, W):
    rng = np.random.default_rng(21); x, z = D.PLEK['rots']
    for i in range(9):
        an = i*2.4; r = 4+i*2.6; X, Z = x+np.sin(an)*r, z+np.cos(an)*r; s = rng.uniform(1.6, 5.5)
        with Plek(K, W, 'rotsen', X, Z) as P: rots(K, (0, s*.15, 0), s, i, ['#a5653d', '#9a5a38', '#b57548'][i % 3], (1, .62+.3*(i % 3), 1), n=26); P.bots(0, 0, r=s*.95, h=s)
    for i, (X, Z, a, w, l, h) in enumerate(D.SCHANS):
        with Plek(K, W, 'schans', X, Z, a) as P:
            n = 13; t = np.linspace(0, 1, n+1); y = h*(t**1.45); zz = -l/2+l*t
            for k in range(n): d = np.array([0, y[k+1]-y[k], zz[k+1]-zz[k]]); L_ = np.linalg.norm(d); an = -np.arctan2(d[1], d[2]); K.box('wood', (0, (y[k]+y[k+1])/2-.03, (zz[k]+zz[k+1])/2), (w, .06, L_-.02), rotx(an), lin('#b08752')*rng.uniform(.75, 1.1), uvs=1/1.6)
            for s in (-1, 1):
                for k in (4, 7, 10, 13): K.box('wood', (s*(w/2-.12), y[k]/2-.4, zz[k]-.08), (.12, y[k]+.7, .12), None, WOODD)
                K.box('wood', (s*(w/2-.04), h/2, 0), (.05, .16, np.hypot(l, h)), rotx(-np.arctan2(h, l)), lin(['#c4392f', '#efe7d6'][s > 0]))
            y0 = P.y; W['schans'].append([X, Z, a, w, l, h, round(y0, 3)])
    B = D.baan(); d = B[8]-B[0]; a = np.arctan2(d[0], d[1])
    with Plek(K, W, 'finish', *B[0], a) as P:
        for s in (-1, 1): K.tube('bark', [(s*6.2, -.6, 0), (s*6.0, 5.2, 0)], [.14, .11], 9, lin('#8a6a45')); P.bots(s*6.1, 0, r=.2, h=5)
        for i in range(24):
            for j in range(3): K.box('doek', (-5.75+i*.5, 4.1+j*.4, 0), (.5, .4, .03), None, lin('#efe7d6' if (i+j) % 2 else '#1b1a1c'), bevel=0)
    W['at']['start'] = [round(float(v), 2) for v in B[0]]


def buggy(K):
    """tweepersoons buggy; neus naar +z, y = 0 op de grond bij ingeveerde stand. Onderdelen: lak, frame, stoel, wiel, stuur."""
    G1, ZW = lin('#26262a'), lin('#1a1a1d'); t = lambda p, r=.024, c=G1, s=8: K.tube('metal', p, r, s, c); m = lambda p: [(-x, y, z) for x, y, z in p]
    K.chunk = 'frame'
    for f in (lambda p: p, m):
        t(f([(.36, .34, 1.42), (.44, .32, .9), (.62, .32, .45), (.66, .32, -.55), (.42, .36, -1.35)]), .028); t(f([(.34, .66, 1.36), (.44, .74, .85), (.60, .86, .50)]), .022); t(f([(.60, .86, .50), (.56, 1.62, -.02), (.54, 1.66, -.62), (.60, .92, -.86), (.42, .60, -1.34)]), .026); t(f([(.66, .32, .45), (.60, .86, .50)]), .022); t(f([(.66, .32, -.55), (.60, .92, -.86)]), .022); t(f([(.54, 1.66, -.62), (.66, .32, -.55)]), .022); t(f([(.36, .34, 1.42), (.34, .66, 1.36)]), .022); t(f([(.42, .36, -1.35), (.42, .60, -1.34)]), .022); t(f([(.62, .60, .46), (.67, .60, -.70)]), .020)
        for z, y0, r in ((1.12, .36, 1), (-1.02, .38, 1)):        # draagarmen, veerpoten
            s = 1 if f([(1, 0, 0)])[0][0] > 0 else -1; t([(s*.34, .36, z+.16), (s*.70, .33, z)], .018); t([(s*.34, .36, z-.16), (s*.70, .33, z)], .018); t([(s*.34, .54, z), (s*.70, .43, z)], .016); K.tube('metal', [(s*.40, .80, z-.05), (s*.62, .38, z)], .030, 10, lin('#c9ccd1')); [K.lathe('metal', np.array([s*(.42+.17*u), .76-.33*u, z-.05+.05*u]), [(.050, -.008), (.058, 0), (.050, .008)], 12, lin('#d9b52a')) for u in np.linspace(.05, .95, 8)]
    for z, y, w in ((-.02, 1.62, .56), (-.62, 1.66, .54), (.50, .86, .60), (-.86, .92, .60), (-1.34, .60, .42), (1.42, .34, .36), (1.36, .66, .34), (-.55, .32, .66), (.45, .32, .62)): t([(-w, y, z), (w, y, z)], .022)
    t([(-.54, 1.66, -.62), (.60, .92, -.86)], .018); t([(.54, 1.66, -.62), (-.60, .92, -.86)], .018); t([(-.30, .30, 1.62), (.30, .30, 1.62)], .03); [t([(s*.30, .30, 1.62), (s*.36, .34, 1.40)], .024) for s in (-1, 1)]; t([(-.30, .30, 1.62), (-.28, .56, 1.60), (.28, .56, 1.60), (.30, .30, 1.62)], .022)
    K.box('metal', (0, .28, -.05), (1.22, .03, 1.15), None, lin('#5a5d63'), bevel=.01); K.box('metal', (0, .27, .85), (.80, .03, .95), None, lin('#5a5d63'), bevel=.01)
    # motor achterin
    K.box('metal', (0, .56, -1.05), (.46, .40, .44), None, lin('#7d8086'), bevel=.04); [K.box('metal', (0, .50+.055*i, -1.05), (.56, .018, .50), None, lin('#9a9da3'), bevel=.004) for i in range(6)]; K.lathe('metal', np.array([0, .60, -1.29]), [(.17, -.03), (.17, .03), (.05, .035), (0, .035)], 18, lin('#c4392f'), R=rotx(-np.pi/2)); t([(.24, .50, -1.0), (.36, .44, -1.2), (.34, .62, -1.44), (.30, .74, -1.60)], .034, lin('#b59a6a')); t([(-.24, .50, -1.0), (-.36, .44, -1.2), (-.34, .62, -1.44), (-.30, .74, -1.60)], .034, lin('#b59a6a'))
    for s in (-1, 1):       # koplampen en daklampen
        for p, r in (((s*.27, .74, 1.36), .095), ((s*.30, 1.74, -.02), .075), ((s*.10, 1.74, -.02), .075)): K.lathe('plain', np.array(p), [(0, -.09), (r*.7, -.07), (r, -.01), (r, .02), (r*.94, .02)], 16, ZW, R=rotx(np.pi/2)); K.lathe('glow', np.array(p)+[0, 0, .012], [(r*.94, 0), (r*.5, .012), (0, .016)], 14, lin('#fff1cf')*.62, R=rotx(np.pi/2))
        K.box('glow', (s*.36, .70, -1.37), (.10, .06, .02), None, lin('#ff2a18')*.5, bevel=.005)
    K.box('plain', (0, .80, .52), (1.10, .16, .10), rotx(-.35), ZW, bevel=.03); [K.lathe('glaze', np.array([x, .86, .47]), [(.05, 0), (.052, .012), (.045, .014), (0, .012)], 14, lin('#d9d4c6'), R=rotx(-1.1)) for x in (.24, .36, .48)]; t([(.0, .34, .16), (.0, .62, .10)], .012); K.lathe('plain', np.array([0, .64, .095]), [(0, -.03), (.03, 0), (0, .03)], 10, ZW)
    K.chunk = 'lak'
    def kap(u, v): x = (u-.5)*2; w = .40+.16*v; return np.stack([x*w, .70+.20*v+.07*(1-x*x)*(1-.3*v)-.05*np.abs(x)**4, 1.44-.94*v], 1)
    K.sheet('plain', kap, 13, 9, two=True); K.sheet('plain', lambda u, v: np.stack([(u-.5)*2*.38, .36+.35*v, 1.47-.03*v+.03*np.cos((u-.5)*3)], 1), 9, 4, two=True)
    for s in (-1, 1):
        K.sheet('plain', lambda u, v, s=s: np.stack([s*(.675+.012*np.sin(np.pi*v)-.10*np.clip(u-.72, 0, 1)), .34+(.42+.10*np.sin(u*3))*v, .44-1.12*u], 1), 12, 5, two=True)
        for z, r in ((1.12, .47), (-1.02, .52)): K.sheet('plain', lambda u, v, s=s, z=z, r=r: np.stack([s*(.62+.34*v), .40+r*np.sin(np.pi*(.16+.66*u))+.012*np.sin(np.pi*v), z+r*np.cos(np.pi*(.16+.66*u))], 1), 14, 4, two=True)
        K.sheet('plain', lambda u, v, s=s: np.stack([s*(.40+.14*np.sin(np.pi*u*.5)), .62+.30*v-.05*u, -.90-.42*u], 1), 6, 4, two=True)
    K.box('plain', (0, 1.70, -.33), (1.06, .025, .62), None, (1, 1, 1), bevel=.012)
    K.chunk = 'stoel'
    for s in (-1, 1):
        x = s*.32; K.box('leather', (x, .44, -.22), (.46, .13, .50), rotx(-.10), lin('#2b2521'), bevel=.05, ns=3); K.box('leather', (x, .84, -.55), (.46, .78, .12), rotx(-.24), lin('#2b2521'), bevel=.05, ns=3); [K.box('leather', (x+e*.215, .80, -.48), (.06, .55, .16), rotx(-.24), lin('#8c2f1c'), bevel=.025, ns=2) for e in (-1, 1)]; K.box('leather', (x, 1.28, -.66), (.26, .20, .09), rotx(-.24), lin('#8c2f1c'), bevel=.04, ns=2)
    K.chunk = 'wiel'; band(K, np.zeros(3), .40, .26); K.chunk = 'stuur'; a = np.linspace(0, 2*np.pi, 25); K.tube('leather', np.stack([.165*np.cos(a), .165*np.sin(a), 0*a], 1), .017, 8, lin('#1a1716'), cap=False); [K.tube('metal', [(0, 0, 0), (.16*np.cos(q), .16*np.sin(q), 0)], .011, 6, lin('#9a9da3')) for q in (.3, 2.84, 4.71)]; K.lathe('metal', np.zeros(3), [(.035, -.02), (.035, .015), (0, .018)], 12, G1, R=rotx(np.pi/2)); K.tube('metal', [(0, 0, 0), (0, -.02, .34)], .014, 6, G1)


def dieren(K):
    K.chunk = 'kameel'; kameel(K)
    for n, x, z in (('poot', 0, 0),): 
        K.chunk = 'poot1'; c = lin('#c08f5c'); K.tube('clay', [(0, .05, 0), (0, -.25, 0), (0, -.46, 0)], [.115, .075, .062], 9, c)
        K.chunk = 'poot2'; K.lathe('clay', np.zeros(3), [(0, -.07), (.066, -.03), (.066, .03), (0, .07)], 9, c); K.tube('clay', [(0, 0, 0), (0, -.25, 0), (0, -.44, .0)], [.055, .040, .046], 9, c); K.lathe('clay', np.array([0, -.53, .03]), [(.095, 0), (.10, .03), (.06, .09), (0, .11)], 11, c*.8)


def bouw(h):
    sp = lambda x, z: ndi.map_coordinates(h, [np.atleast_1d(np.asarray(z, float)-D.O), np.atleast_1d(np.asarray(x, float)-D.O)], order=1)[0]
    W = dict(hoog=sp, bots=[], at={}, schans=[]); K = Kit(4)
    for f in (poort, garage, oase, kasbah, kamp, vliegtuig, boog, los): f(K, W)
    return K, W
