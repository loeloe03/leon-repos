"""De riad van Hendrik Jan: slaapkamer, galerij, dakterras, binnenplaats, keuken, salon en trap. Bij nacht."""
import os
import numpy as np
import shapely.geometry as sg, shapely.affinity as sa
from kit import *
from props import *
from medina import room, sail

VER = 40.          # verschuiving van de losse kamers
TEAL, WINE, SAND, INK = '#1c5f57', '#7a2f2a', '#dcc09a', '#24406b'
BED = dict(x=0., z0=.10, z1=2.16, w=1.70, top=.56)          # matras; hoofd aan de +z kant


def soft(K, c, size, col, R=None, p=2.6, uvs=5, n=(18, 12), dent=0.):
    """kussen: superellipsoide met ingezakt midden."""
    w, h, d = size; u, v = np.meshgrid(np.linspace(-np.pi, np.pi, n[0]+1), np.linspace(-np.pi/2, np.pi/2, n[1]+1)); f = lambda a, e: np.sign(a)*np.abs(a)**e; x, z, y = f(np.cos(v), .55)*f(np.cos(u), 2/p/1.6), f(np.cos(v), .55)*f(np.sin(u), 2/p/1.6), np.sin(v); y = y*(1-.35*(np.abs(x)**6+np.abs(z)**6)); q = np.stack([x*w/2, y*h/2-dent*np.exp(-(x*x+z*z)*3)*(y > 0)*np.maximum(y, 0), z*d/2], -1).reshape(-1, 3); q = q+.006*np.stack([vnoise(q, 14, k) for k in range(3)], 1); I = np.arange(len(q)).reshape(u.shape); F = np.stack([I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]], -1).reshape(-1, 4); R = np.eye(3) if R is None else R; key = np.round(q, 5); _, i, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); K.add('cloth', (q[i])@R.T+np.asarray(c, float), inv.ravel()[F], q[i][:, [0, 2]]*uvs, lin(col) if isinstance(col, str) else col, crease=80)


def gob(K, p, power=1., g=0, col='#ffb060', pat=0, r=.05): K.night.append((np.asarray(p, float), lin(col), power, g, pat, r))       # lamp voor het bakken: groep 0 = altijd aan, 1..3 schakelbaar


def ground(K, mat, x0, z0, x1, z1, c=(.62, .58, .52), y=0., uvs=1/1.2, dens=1.): K.slab(mat, [(x0+x1)/2, y, (z0+z1)/2], [1, 0, 0], [0, 0, -1], sg.box((x0-x1)/2, (z0-z1)/2, (x1-x0)/2, (z1-z0)/2), .03, c=c, bevel=0, uvs=uvs, res=1.6, keep=lambda p, q: False, dens=dens)


def ceil(K, x0, z0, x1, z1, h, beams='x', col=None):
    K.slab('wood', [(x0+x1)/2, h, (z0+z1)/2], [1, 0, 0], [0, 0, 1], sg.box((x0-x1)/2, (z0-z1)/2, (x1-x0)/2, (z1-z0)/2), .03, c=WOODD*.8 if col is None else col, bevel=0, uvs=1/1.6, keep=lambda p, q: False)
    n = max(int((z1-z0 if beams == 'x' else x1-x0)/.62), 2)
    for i in range(n): t = (i+.5)/n; K.box('wood', [(x0+x1)/2, h-.09, z0+(z1-z0)*t] if beams == 'x' else [x0+(x1-x0)*t, h-.09, (z0+z1)/2], (x1-x0, .16, .11) if beams == 'x' else (.11, .16, z1-z0), None, WOODD*.75, bevel=.012, uvs=1/1.6)
    b = 1.0; K.block(np.array([[x, y, z] for y in (h+.06, h+.5) for z in (z0-b, z1+b) for x in (x0-b, x1+b)]), np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]))


def dado(K, F, h=1.0, x0=0, x1=None):
    P = sg.box(x0, 0, F.L if x1 is None else x1, h); [P := P.difference(c.buffer(.0)) for c in F.cut]; kp = lambda p, q: abs(p[1]-h) < 1e-3 and abs(q[1]-h) < 1e-3; K.slab('zellige', F.p(0, 0, .018), F.U, UP, P, .02, c=(.92, .92, .92), bevel=0, uvs=1/.6, keep=lambda p, q: False); q = P.intersection(sg.box(0, h-.05, 99, h)); K.slab('zellige', F.p(0, 0, .030), F.U, UP, sg.box(x0, h, F.L if x1 is None else x1, h+.055).difference(sg.MultiPolygon([g for c in F.cut for g in getattr(c, 'geoms', [c])]) if F.cut else sg.Point(-99, -99).buffer(.1)), .03, c=lin('#1d3f6e'), bevel=.006, uvs=1/.3, keep=lambda p, q: abs(p[0]-q[0]) > 1e-4)


def moucharabieh(K, o, R, w, h, col=WOODD, n=None, chunk=None):
    """houten vlechtwerk-luik: ruitraster met rozetten in een lijst."""
    P = sg.box(-w/2, 0, w/2, h); inn = P.buffer(-.065); K.slab('wood', o, R[:, 0], R[:, 1], P.difference(inn), .045, c=col, bevel=.008, uvs=1/1.6, back=True); K.slab('wood', o-R[:, 2]*.0, R[:, 0], R[:, 1], sg.box(-w/2+.05, h*.5-.03, w/2-.05, h*.5+.03), .04, c=col, bevel=.006, uvs=1/1.6, back=True); s = .072; bars = []
    for k in np.arange(-(w+h), w+h, s*1.414):
        for d in (1, -1):
            l = sg.LineString([(k-3, -3*d+h/2), (k+3, 3*d+h/2)]).intersection(inn)
            for g in getattr(l, 'geoms', [l]):
                if g.geom_type == 'LineString' and g.length > .03: q = np.array(g.coords); K.tube('wood', [o+R@np.array([a, b, -.022+.004*d]) for a, b in q], .0068, 4, col*(1.0 if d > 0 else .85), cap=False)


def armoire(K, F, x, w=1.25, h=2.05, d=.5, col='#7a4a2a'):
    R = F.R; c = lin(col); K.box('wood', F.p(x, h/2, d/2+.01), (w, h, d), R, c, bevel=.015, uvs=1/1.6); K.box('wood', F.p(x, h+.04, d/2+.03), (w+.12, .09, d+.10), R, c*.9, bevel=.02, uvs=1/1.6)
    for sx in (-1, 1):
        a = arch('horseshoe', w*.34, h*.72, x+sx*w*.235, .22); K.slab('wood', F.p(0, 0, d+.028), F.U, UP, sg.box(x+sx*w*.235-w*.225, .10, x+sx*w*.235+w*.225, h-.08).difference(a), .03, c=c*1.15, bevel=.008, uvs=1/1.6); K.slab('wood', F.p(0, 0, d+.013), F.U, UP, a, .01, c=lin('#1f5a55'), bevel=0, uvs=1/1.6); [K.lathe('metal', F.p(x+sx*w*.235+rr*np.cos(t), .22+h*.45+rr*np.sin(t), d+.014), [(.016, 0), (.010, .008), (0, .010)], 6, BRASS, R=R@rotx(np.pi/2)) for rr in (.05, .11) for t in np.linspace(0, 6.28, 8, endpoint=False)]; K.lathe('metal', F.p(x+sx*.05, h*.5, d+.03), [(.018, 0), (.02, .012), (.012, .03), (0, .034)], 9, BRASS, R=R@rotx(np.pi/2))


def bed(K):
    B = BED; x, z0, z1, w, t = B['x'], B['z0'], B['z1'], B['w'], B['top']; c = lin('#6b4227'); zc = (z0+z1)/2
    K.box('wood', [x, .22, zc], (w+.10, .20, z1-z0+.10), None, c, bevel=.02, uvs=1/1.6); [K.box('wood', [x+sx*(w/2-.02), .08, z], (.10, .18, .10), None, c, bevel=.015) for sx in (-1, 1) for z in (z0+.03, z1-.05)]
    soft_box(K, [x, (.30+t)/2+.0, zc], (w, t-.28, z1-z0), lin('#d9d2c4')); R = np.stack([[-1, 0, 0], UP, [0, 0, -1.]], 1); hb = arch('foil', w+.20, 1.62, 0, .12); K.slab('wood', [x, 0, z1+.035], R[:, 0], UP, hb, .06, c=c, bevel=.015, uvs=1/1.6); K.slab('wood', [x, 0, z1+.015], R[:, 0], UP, hb.buffer(-.07).difference(hb.buffer(-.12)), .03, c=lin('#c99a4a'), bevel=.006, uvs=1/1.6); K.slab('zellige', [x, 0, z1+.028], R[:, 0], UP, hb.buffer(-.14), .02, c=(.9, .9, .9), bevel=0, uvs=1/.6)
    lit = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1.]]); soft(K, [x-.02, t+.085, z1-.26], (.78, .20, .46), '#e9e4d8', rotx(-.30)); soft(K, [x-.52, t+.10, z1-.20], (.52, .16, .42), '#b5472f', rotx(-.75)@roty(.25)); soft(K, [x+.56, t+.10, z1-.20], (.50, .16, .42), '#1f6a68', rotx(-.75)@roty(-.2))


def soft_box(K, c, size, col):
    """matras met zachte randen."""
    w, h, d = size; n = 4; K.box('cloth', c, size, None, col, bevel=.07, ns=3, uvs=4)


def nightstand(K, p, side):
    p = np.asarray(p, float); K.box('wood', p+UP*.25, (.42, .50, .38), None, lin('#7a4a2a'), bevel=.012, uvs=1/1.6); K.slab('wood', p+np.array([0, 0, -.195]), [-1, 0, 0], UP, arch('horseshoe', .24, .36, 0, .08), .012, c=lin('#1f5a55'), bevel=.003, uvs=1/1.6); K.box('zellige', p+UP*.507, (.40, .018, .36), None, (.95, .95, .95), bevel=.004, uvs=1/.5)
    if side < 0: K.lathe('clay', p+UP*.516+[-.03, 0, .04], [(.07, 0), (.085, .02), (.10, .09), (.07, .17), (.03, .20), (.03, .25), (0, .25)], 18, lin('#2a7f86')); s = p+UP*.70+[-.03, 0, .04]; K.lathe('shade', s, [(.165, .0), (.155, .10), (.12, .20), (.10, .235)], 24, lin('#f2d7a4'), uvs=4); K.lathe('shade', s, [(.10, .235), (.12, .20), (.155, .10), (.165, 0)], 24, lin('#f2d7a4'), uvs=4)
    else:
        a = p+UP*.516; K.lathe('metal', a+[0, .072, .02], [(0, -.022), (.058, -.022), (.064, -.014), (.064, .014), (.058, .020), (.052, .012), (0, .012)], 22, lin('#b8472f'), R=roty(np.pi+.25)@rotx(np.pi/2)); K.lathe('screen', a+roty(np.pi+.25)@np.array([0, .072, .036])+[0, 0, .0], [(.052, 0), (0, .0005)], 20, lin('#d9e6c8')*.35, R=roty(np.pi+.25)@rotx(np.pi/2)); [K.lathe('metal', a+[sx*.036, .143, .02], [(.026, 0), (.024, .012), (.010, .022), (0, .024)], 12, BRASS) for sx in (-1, 1)]; [K.tube('metal', [a+[sx*.045, 0, .02], a+[sx*.030, .03, .02]], .006, 5, BRASS) for sx in (-1, 1)]
        glass(K, a+[.12, 0, -.07]); K.box('leather', a+[-.10, .014, -.10], (.13, .026, .19), roty(.3), lin('#24509a'), bevel=.004)


def build():
    K = Kit(23); K.night = []; at = {}
    # ------------------------------------------------ slaapkamer (x -2.4..2.4, z -2.3..2.3)
    K.chunk = 'kamer'; H = 3.05; x0, x1, z0, z1 = -2.4, 2.4, -2.3, 2.3; ins = (0, 0); wc = '#c98a63'; f = lambda a, b, col=wc, th=.35: Facade(K, a, b, ins, H, col, th=th, bevel=.02, noise=.014, res=1.2)
    F = f((x0, z0), (x0, z1)); F.hole(arch('horseshoe', 1.06, 2.28), F.x(1.55)); F.done(); dado(K, F, .95); DW = F        # west: deur naar de galerij, midden z = -.75
    K.slab('plaster', F.p(F.x(1.55), 0, .035), F.U, UP, arch('horseshoe', 1.06, 2.28).buffer(.13).intersection(sg.box(-9, 0, 9, 9)).difference(arch('horseshoe', 1.06, 2.28).buffer(.004)), .06, c=tint(CREAM, dirt=.05), bevel=.012, uvs=1/3.2)
    F = f((x1, z0), (x1, z1)); W_ = arch('horseshoe', 1.26, 1.62, 0, .74); F.hole(W_, F.x(1.55)); F.done(); dado(K, F, .74); K.slab('plaster', F.p(F.x(1.55), 0, .03), F.U, UP, W_.buffer(.12).difference(W_.buffer(.004)), .05, c=tint(CREAM, dirt=0), bevel=.012, uvs=1/3.2); K.box('wood', F.p(F.x(1.55), .715, .02), (1.56, .05, .30), F.R, WOODD, bevel=.012, uvs=1/1.6); WE = F
    F = f((x0, z0), (x1, z0)); nk = arch('horseshoe', .56, .92, 0, 1.18); F.hole(nk, F.x(2.4)); F.done(); dado(K, F, .95); NF = F; K.slab('plaster', F.p(F.x(2.4), 1.1, -.24), F.U, UP, sg.box(-.4, 0, .4, 1.1), .02, c=tint('#a85f3f', dirt=0), bevel=0, uvs=1/3.2, keep=lambda p, q: False); K.chunk = 'lamp1'; lantern(K, F.p(F.x(2.4), 1.36, -.12), .62, chain=0); K.chunk = 'kamer'; K.lights.pop(); gob(K, F.p(F.x(2.4), 1.40, .06), 1.1, 1)
    armoire(K, F, F.x(4.02)); rug_wall(F, F.x(.98), 2.35, .95, 1.55, 5, .04); F = f((x0, z1), (x1, z1)); F.done(); dado(K, F, .95); [rug_wall(F, F.x(t), 2.55, .55, .9, i, .04) for t, i in ((.62, 2), (4.2, 1))]
    ground(K, 'zellige', x0, z0, x1, z1); ceil(K, x0, z0, x1, z1, H, 'x'); rug_floor(K, [0, 0, -1.05], 2.3, 1.5, 0, np.pi/2); rug_floor(K, [-1.45, 0, 1.0], .85, 1.6, 3); bed(K); K.chunk = 'lamp1'; nightstand(K, [-1.18, 0, 1.98], -1); K.chunk = 'kamer'; nightstand(K, [1.18, 0, 1.98], 1); gob(K, [-1.21, 1.30, 2.02], 2.0, 1, '#ffb367', 0, .06)
    c_ = np.array([.35, 2.28, -.85]); K.chunk = 'lamp1'; lantern(K, c_, 1.35, chain=.55, facets=12); K.chunk = 'kamer'; K.lights.pop(); gob(K, c_, 6.5, 1, '#ffab55', 1, .004)
    pouf(K, [1.55, 0, -1.55]); pouf(K, [-1.18, 0, -2.0], .24, .28, '#1f6a68'); K.box('leather', [.62, .30, -1.72], (.62, .40, .42), roty(.12), lin('#5a3626'), bevel=.05, ns=2); [K.box('leather', np.array([.62, .30, -1.72])+roty(.12)@np.array([sx, 0, 0]), (.04, .41, .43), roty(.12), lin('#c59a5a'), bevel=.01) for sx in (-.2, .2)]         # koffer van Hendrik Jan
    for i, sx in enumerate((-.09, .09)): K.box('leather', [-1.35+sx, .045, .35+.03*i], (.10, .07, .27), roty(.1*(2*i-1)), lin('#3a4a63'), bevel=.03, ns=2)       # pantoffels
    # deur en luik: losse delen die in het spel bewegen (scharnier / rail in de oorsprong)
    K.chunk = 'deur'; o = arch('horseshoe', 1.06, 2.28); K.slab('wood', [.53, 0, 0], [1, 0, 0], UP, o, .06, c=lin('#6a3a22'), bevel=.006, uvs=1/1.6, back=True, uvo=(1, 0))
    for s_ in (0, 1): Rb = roty(np.pi*s_); q = np.array([.53, 0, -.06*s_]); K.slab('wood', q+Rb[:, 2]*.02, Rb[:, 0], UP, o.difference(o.buffer(-.09)), .03, c=lin('#7d4a2c'), bevel=.007, uvs=1/1.6); [K.slab('wood', q+Rb[:, 2]*.02, Rb[:, 0], UP, sg.box(-.47, y, .47, y+.10), .03, c=lin('#7d4a2c'), bevel=.007, uvs=1/1.6) for y in (.5, 1.25)]; studs(K, Rb, q, np.linspace(-.38, .38, 5), [.25, .8, 1.05, 1.55, 1.8]); K.lathe('metal', q+Rb@np.array([.40*(1-2*s_), 1.02, .02]), [(.022, 0), (.024, .02), (.034, .04), (.03, .062), (0, .068)], 12, BRASS, R=Rb@rotx(np.pi/2))
    K.chunk = 'luik'; [moucharabieh(K, np.array([s_*.335, 0, 0]), np.eye(3), .67, 1.66, lin('#6a4326')) for s_ in (-1, 1)]
    K.chunk = 'bed'; import bedding; bedding.add(K)
    # ------------------------------------------------ galerij (x -4.7..-2.75, z -8.6..2.3)
    K.chunk = 'galerij'; gx0, gx1, gz0, gz1 = -4.65, -2.75, -8.6, 2.3; H2 = 3.2; f = lambda a, b, col, h=H2: Facade(K, a, b, (-3.7, -3), h, col, th=.35, bevel=.02, noise=.014, res=1.3); F = f((gx1, gz0), (gx1, gz1), '#d9b98c'); F.hole(arch('horseshoe', 1.06, 2.28), F.x(-.75-gz0)); [F.hole(arch('pointed', 1.35, 2.5), F.x(t)) for t in (1.3, 3.4)]; F.done(); dado(K, F, .95)
    F = f((gx0, gz0), (gx0, gz1), '#d9b98c'); door(F, F.x(gz1*0+3.0), 1.0, 2.2, 'horseshoe', '#24506b', band=CREAM, step=False); door(F, F.x(6.0), 1.0, 2.2, 'horseshoe', '#6a3a22', band=CREAM, step=False); rug_wall(F, F.x(9.9), 2.5, 1.0, 1.7, 4); rug_wall(F, F.x(7.85), 2.5, .85, 1.6, 6); F.done(); dado(K, F, .95); K.lathe('glaze', [gx0+.30, 0, -.15], [(.10, 0), (.17, .08), (.21, .3), (.16, .48), (.09, .56), (.12, .62), (.10, .62), (.07, .55)], 18, lin('#2a5fa8')); plant(K, [gx0+.30, .58, -.15], 'herb', 1.4, 34)
    F = f((gx0, gz1), (gx1, gz1), '#c98a63'); F.done(); dado(K, F, .95); F = f((gx0, gz0), (gx1, gz0), '#c98a63'); door(F, F.L/2, 1.15, 2.35, 'horseshoe', '#5b3b22', band='#c9a36b', step=False); F.done(); dado(K, F, .95); ground(K, 'zellige', gx0-.30, gz0, gx1+.36, gz1); ceil(K, gx0, gz0, gx1, gz1, H2, 'x'); K.sheet('rugs', lambda u, v: np.stack([-3.7+(u-.5)*.95, .012+.004*np.sin(v*40), -3.2+(v-.5)*9.0], 1), 6, 30, (.754, .004, .996, .496), lm=(1, 9), flip=True)
    K.chunk = 'lamp2'; lantern(K, [-3.7, 2.45, -.75], 1.0, chain=.6, facets=10); K.chunk = 'galerij'; K.lights.pop(); gob(K, [-3.7, 2.45, -.75], 7.0, 2, '#ffb566', 1, .004); lantern(K, [-3.7, 2.45, -6.6], .9, chain=.6); K.lights.pop(); gob(K, [-3.7, 2.40, -6.6], 1.4, 0, '#ff9a48')
    pouf(K, [gx1-.35, 0, 1.4])
    # ------------------------------------------------ dakterras (x 2.75..7.4, z -5.6..2.3), open lucht
    K.chunk = 'terras'; tx0, tx1, tz0, tz1 = 2.75, 7.4, -5.6, 2.3; f = lambda a, b, h, col='#cfc0a4': Facade(K, a, b, (5, -1.6), h, col, th=.35, bevel=.03, noise=.02, res=1.3); F = f((tx0, tz0), (tx0, tz1), 3.5); F.hole(W_, F.x(-.75-tz0)); F.done(cornice=CREAM); K.slab('plaster', F.p(F.x(-.75-tz0), 0, .03), F.U, UP, W_.buffer(.12).difference(W_.buffer(.004)), .05, c=tint(CREAM, dirt=0), bevel=.012, uvs=1/3.2)
    F = f((tx1, tz0), (tx1, tz1), 1.02); F.done(cornice=CREAM); F = f((tx0, tz0), (tx1, tz0), 1.02); F.done(cornice=CREAM); F = f((tx0, tz1), (tx1, tz1), 3.3, '#c98a63'); door(F, F.x(2.6), .95, 2.1, 'round', '#1c5f57', band=CREAM, step=False); F.done(cornice=CREAM); ground(K, 'cobble', tx0, tz0, tx1, tz1, (.95, .80, .62), uvs=.5)
    for z_ in (-4.4, 1.2): K.tube('metal', np.stack([np.linspace(tx0, tx1, 12), 2.55-.22*np.sin(np.linspace(0, np.pi, 12)), np.full(12, z_)], 1), .004, 4, IRON); K.tube('wood', [[tx1-.02, 0, z_], [tx1-.02, 2.6, z_]], .03, 7, WOODD)
    for k, (x_, z_, w_, h_, col) in enumerate(((3.6, -4.4, .9, 1.25, '#e4ddcc'), (4.75, -4.4, 1.0, 1.45, '#7a2f45'), (6.0, -4.4, .9, 1.2, '#e4ddcc'), (5.3, 1.2, 1.1, 1.3, '#24509a'))): K.sheet('doek', lambda u, v, a=k*2.1: np.stack([x_+(u-.5)*w_, 2.38-h_*v+.02*np.cos(u*6), z_+.05*np.sin(u*9+a)*v+.07*np.sin(v*3+a)*v], 1), 14, 10, (0, 0, w_*4, h_*4), lin(col), two=True)
    for x_, z_, r_, h_, c__ in ((7.05, -1.4, .20, .36, '#b9683f'), (7.0, -3.2, .24, .42, '#2a5fa8'), (6.95, .4, .2, .34, '#b9683f'), (3.1, -2.7, .22, .40, '#c4392f'), (3.15, 1.6, .2, .36, '#b9683f')): pot(K, [x_, 0, z_], r_, h_, c__); plant(K, [x_, h_-.04, z_], 'herb', 1.6, 40)
    table(K, [5.4, 0, -2.6], .40, .48); teapot(K, [5.35, .50, -2.62]); [glass(K, [5.4+a, .492, -2.6+b]) for a, b in ((.18, .1), (.1, -.2))]; pouf(K, [4.7, 0, -2.9]); pouf(K, [6.05, 0, -2.2], .26, .30, '#1f6a68'); K.chunk = 'lamp3'; lantern(K, [tx0+.32, 2.35, -.75], .8, chain=0); K.chunk = 'terras'; K.tube('metal', [[tx0, 2.72, -.75], [tx0+.32, 2.72, -.75], [tx0+.32, 2.56, -.75]], .010, 5, IRON); K.lights.pop(); gob(K, [tx0+.55, 2.32, -.75], 7.5, 3, '#ffb566', 1, .004); lantern(K, [7.15, 1.24, -5.35], .8, chain=0); K.lights.pop(); gob(K, [7.0, 1.35, -5.2], 1.6, 0, '#ff9a48')
    K.chunk = 'skyline'
    for i in range(26):
        a = -1.15+2.6*i/25; r_ = 16+K.r.uniform(0, 14); p = np.array([5+np.cos(a)*r_, 0, -1.6-np.sin(a)*r_*1.0]); w_, h_, d_ = K.r.uniform(3, 6), K.r.uniform(.5, 3.4), K.r.uniform(3, 6); K.box('plaster', [p[0], h_/2-2, p[2]], (w_, h_+4, d_), roty(K.r.uniform(0, 1.5)), lin(['#cfc0a4', '#c98a63', '#d9b98c'][i % 3]), bevel=.03, uvs=1/3.2)
        if i % 2: q = p+UP*(h_*.55)+(np.array([5, 0, -1.6])-p)/r_*(d_*.5+.6); K.box('glow', q, (.34, .5, .05), roty(np.arctan2(*(np.array([5, 0, -1.6])-p)[[0, 2]])), lin('#ffb04a')*.5, bevel=0, skip='bdu')
    mp = np.array([22., -1, -17.]); K.box('plaster', mp+UP*5, (3.0, 12, 3.0), roty(.5), lin('#cfae84'), bevel=.05, uvs=1/3.2); K.box('zellige', mp+UP*9.6, (3.06, 1.2, 3.06), roty(.5), lin('#4a8a7a'), bevel=.02, uvs=1/1.2); K.box('plaster', mp+UP*11.8, (3.4, .5, 3.4), roty(.5), lin('#e0c79c'), bevel=.05); K.box('plaster', mp+UP*13.2, (1.5, 2.8, 1.5), roty(.5), lin('#cfae84'), bevel=.04); K.lathe('metal', mp+UP*14.6, [(.7, 0), (.72, .4), (.4, 1.0), (.1, 1.3), (.2, 1.5), (.06, 1.75), (.14, 1.95), (0, 2.3)], 14, BRASS); [K.box('glow', mp+UP*12.6+roty(.5+k*np.pi/2)@np.array([0, 0, .77]), (.42, .9, .04), roty(.5+k*np.pi/2), lin('#7dffb0')*.6, bevel=0, skip='bdu') for k in range(4)]
    # ------------------------------------------------ binnenplaats (los gezet rond x = 20, z = 0): 8 x 8 m, open lucht
    K.chunk = 'patio'; cx = 20.; S = 3.6; G_ = 5.2; H3 = 3.4; f = lambda a, b, col, h: Facade(K, a, b, (cx, 0), h, col, th=.35, bevel=.03, noise=.014, res=1.4)
    for k in range(4):       # zuilengang met bogen, daarachter de omloop
        R = roty(k*np.pi/2); w2 = lambda x, z: tuple((np.array([cx, 0, 0])+R@np.array([x, 0, z]))[[0, 2]]); F = f(w2(-S, -S), w2(S, -S), '#e4d3b2', 6.6); [F.hole(arch('horseshoe', 1.75, 2.85, 0, 0, 26), F.x(t)) for t in (1.2, 3.6, 6.0)]; [F.hole(arch('horseshoe', .8, 1.7, 0, 4.0), F.x(t)) for t in (1.8, 3.6, 5.4)]; F.done(cornice='#c9a36b'); [K.slab('glow' if (k*3+i) % 5 == 1 else 'glass', F.p(F.x(t), 0, -.22), F.U, UP, arch('horseshoe', .92, 1.82, 0, 3.94), .02, c=lin('#ffa84a')*.10 if (k*3+i) % 5 == 1 else lin('#141a20'), bevel=0) for i, t in enumerate((1.8, 3.6, 5.4))]
        for t in (1.2, 3.6, 6.0): K.slab('zellige', F.p(F.x(t), 0, .03), F.U, UP, arch('horseshoe', 1.75, 2.85, 0, 0, 26).buffer(.17).intersection(sg.box(-1.19, 2.0, 1.19, 9)).difference(arch('horseshoe', 1.75, 2.85, 0, 0, 26).buffer(.01)), .05, bevel=.008, uvs=1/.55)
        for t in (2.4, 4.8): K.lathe('marble', F.p(F.x(t), 0, -.17), [(.24, 0), (.24, .10), (.17, .14), (.165, 1.5), (.20, 1.58), (.24, 1.75)], 16, (.72, .68, .60)); [K.lathe('metal', F.p(F.x(t), 3.55, .18), [(0, 0), (.03, .02), (0, .06)], 6, IRON) for _ in (0,)]
        K.slab('wood', F.p(F.L/2, 3.92, .04), F.U, UP, sg.box(-S, 0, S, .10), .05, c=WOODD*.7, bevel=.01, uvs=1/1.6); K.slab('wood', F.p(F.L/2, 4.88, .04), F.U, UP, sg.box(-S, 0, S, .06), .05, c=WOODD*.7, bevel=.01, uvs=1/1.6)
        Fo = f(w2(-G_, -G_), w2(G_, -G_), '#c98a63', H3); (door(Fo, Fo.x(G_), 1.15, 2.35, 'horseshoe', ['#24506b', '#6a3a22', '#1c5f57', '#7a2f2a'][k], band=CREAM, step=False), Fo.done(), dado(K, Fo, 1.0)); [K.slab('glass', Fo.p(Fo.x(t), 0, .02), Fo.U, UP, arch('horseshoe', .7, 1.2, 0, 1.15), .03, c=lin('#1a2226'), bevel=0) for t in (2.5, 7.9)]
    ground(K, 'zellige', cx-G_, -G_, cx+G_, G_, uvs=1/1.2)
    for k in range(4): R = roty(k*np.pi/2); c = np.array([cx, 0, 0])+R@np.array([0, H3-.05, -(S+G_)/2-.05]); K.slab('wood', c, R[:, 0], R[:, 2], sg.box(-G_, -(G_-S)/2-.1, G_, (G_-S)/2+.1), .03, c=WOODD*.7, bevel=0, uvs=1/1.6, keep=lambda p, q: False); lp = np.array([cx, 0, 0])+R@np.array([0, 2.55, -(S+G_)/2-.05]); lantern(K, lp, .8, chain=.55); K.lights.pop(); gob(K, lp, 2.6, 0, '#ffb066'); K.block(*(lambda c, R: (np.array([c+R@np.array([x, y, z]) for y in (.05, .3) for z in (-1.2, .75) for x in (-G_-.3, G_+.3)]), np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])))(c, R))
    o = np.array([cx, 0, 0]); an = np.linspace(0, 2*np.pi, 17); st = lambda r1, r2: sg.Polygon([((r1 if i % 2 else r2)*np.sin(t), (r1 if i % 2 else r2)*np.cos(t)) for i, t in enumerate(np.linspace(0, 2*np.pi, 17)[:-1])]); K.slab('marble', o+UP*.42, [1, 0, 0], [0, 0, -1], st(1.12, 1.35).difference(st(.88, 1.06)), .42, c=(.70, .66, .58), bevel=.03, uvs=1/1.5, sidemat='zellige', sidec=(.95, .95, .95)); K.slab('zellige', o+UP*.10, [1, 0, 0], [0, 0, -1], st(.9, 1.1), .05, c=lin('#3f8fa8'), bevel=0, uvs=1/.6); K.slab('water', o+UP*.34, [1, 0, 0], [0, 0, -1], st(.88, 1.06), .01, c=lin('#1f5a66'), bevel=0); K.lathe('marble', o+UP*.10, [(.22, 0), (.12, .10), (.10, .55), (.16, .68), (.42, .78), (.50, .86), (.47, .87), (.40, .81), (.08, .80), (.05, .95), (.09, 1.02), (0, 1.08)], 24, (.72, .68, .60))
    [K.cards('leaves', o+np.stack([np.sin(q)*r, .352+0*q, np.cos(q)*r], 1), np.tile(UP, (40, 1)), .10, LEAF['boug'], col=np.array([1., .9, .9])) for q, r in [(K.r.uniform(0, 6.3, 40), K.r.uniform(.45, .85, 40))]]
    for sx in (-1, 1):
        for sz in (-1, 1): p = o+[sx*2.55, 0, sz*2.55]; K.lathe('clay', p, [(.30, 0), (.33, .02), (.42, .44), (.46, .46), (.46, .52), (.40, .52), (.38, .46)], 20, lin('#1f5a55' if sx*sz > 0 else '#24406b')); K.lathe('plain', p, [(.39, .46), (0, .48)], 12, lin('#2b1f16')); tree(K, p+UP*.42, 2.3, leaf='olive', crown=.66, n=170, fruit=9)
    # ------------------------------------------------ keuken (rond x = 34): 4.6 x 4
    K.chunk = 'keuken'; bx = sg.box(31.7, -2, 36.3, 2); H4 = 2.9; f = lambda a, b, col='#d9c08f', h=H4: Facade(K, a, b, (34, 0), h, col, th=.3, bevel=.02, noise=.012, res=1.3); F = f((31.7, -2), (36.3, -2)); nq = [arch('horseshoe', .72, 1.0, x, 1.35) for x in (0,)]; F.done(); dado(K, F, 1.45); K.box('plaster', F.p(F.x(2.6), .42, .33), (3.6, .84, .64), F.R, tint('#e8d9b8', dirt=.2), bevel=.03, lm=True, uvs=1/3.2); K.box('zellige', F.p(F.x(2.6), .865, .33), (3.66, .05, .68), F.R, (.95, .95, .95), bevel=.01, uvs=1/.6)
    [K.slab('rough', F.p(F.x(2.6), 0, .652), F.U, UP, arch('round', .62, .60, x, .08), .02, c=lin('#1c130d'), bevel=0) for x in (-1.2, 0, 1.2)]; P = lambda x, y=.89, z=.33: F.p(F.x(2.6)+x, y, z)
    tagine(K, P(-1.35), 1.05); tagine(K, P(-.88, .89, .28), .8, '#2a5fa8', '#e9e4d8'); K.lathe('metal', P(-.25), [(.10, 0), (.15, .03), (.16, .16), (.155, .17), (.14, .16), (.13, .04), (0, .03)], 18, lin('#b5622f')); teapot(K, P(.25, .89, .38), 1.25); [glass(K, P(.45+.075*i, .89, .30+.08*(i % 2))) for i in range(4)]; K.lathe('clay', P(1.0), [(.05, 0), (.10, .06), (.12, .18), (.07, .28), (.06, .34), (.075, .36), (.05, .35)], 16, lin('#b9683f')); balls(K, np.array([P(1.45+.075*(i % 3), .93+.06*(i//3 > 1), .25+.075*(i//3 % 2)) for i in range(8)]), .038, '#e8841a'); K.lathe('wood', P(1.5, .885, .30), [(.19, 0), (.21, .02), (.20, .045), (.17, .02), (0, .02)], 20, WOODL); shelf(K, F.R, F.p(F.x(1.5), 0, 0), 1.7, [1.62, 2.02], .24); [jar(K, F.p(F.x(1.5)-.68+.23*i, 1.64, .12), .21, .072, ['#e9e4d8', '#2a5fa8', '#1f8f86', '#d9a441'][i % 4], 1, True, ['#2a5fa8', '#e9e4d8', None][i % 3]) for i in range(7)]; [plate(K, F.p(F.x(1.5)-.6+.30*i, 2.06, .10), .12, ['#2a5fa8', '#1f8f86', '#b5472f', '#e9e4d8', '#d9a441'][i], '#efe9dc', R=F.R@rotx(np.pi/2-.2)) for i in range(5)]
    K.tube('wood', [F.p(F.x(3.75)-.7, 2.12, .22), F.p(F.x(3.75)+.7, 2.12, .22)], .014, 6, WOODD); [(K.lathe('metal', F.p(F.x(3.75)-.55+.27*i, 1.72, .22), [(0, -.03), (.07, -.02), (.085, .03), (.08, .03), (.06, -.01), (0, -.02)], 16, [lin('#b5622f'), BRASS][i % 2]), K.tube('metal', [F.p(F.x(3.75)-.55+.27*i, 1.74, .30-.0), F.p(F.x(3.75)-.55+.27*i, 2.11, .235)], .006, 5, IRON)) for i in range(5)]
    F = f((31.7, -2), (31.7, 2)); door(F, F.x(2.6), 1.05, 2.25, 'horseshoe', '#24506b', band=CREAM, step=False); F.done(); dado(K, F, 1.45); F = f((36.3, -2), (36.3, 2)); window(F, F.x(2.1), 1.35, .9, 1.05, 'horseshoe', col='#1d5c93', band=CREAM); F.done(); dado(K, F, 1.3); F = f((31.7, 2), (36.3, 2)); F.done(); dado(K, F, 1.45); ground(K, 'zellige', 31.4, -2, 36.3, 2, (.70, .55, .42)); ceil(K, 31.7, -2, 36.3, 2, H4, 'z')
    K.box('wood', [34.2, .74, .55], (1.7, .06, .85), None, WOODL*.8, bevel=.015, uvs=1/1.6); [K.box('wood', [34.2+sx*.75, .37, .55+sz*.34], (.075, .72, .075), None, WOODL*.7, bevel=.01) for sx in (-1, 1) for sz in (-1, 1)]; stool(K, [33.5, 0, 1.25]); stool(K, [34.9, 0, 1.35], .45, '#7a2f2a', .4); K.lathe('glaze', [34.3, .775, .55], [(.08, 0), (.10, .01), (.20, .09), (.22, .115), (.20, .11), (.09, .02), (0, .02)], 22, lin('#2a5fa8')); balls(K, np.array([[34.3+.07*np.sin(t), .84+.03*(i % 2), .55+.07*np.cos(t)] for i, t in enumerate(np.linspace(0, 6, 7))]), .042, '#c4392f'); K.lathe('wood', [33.75, .772, .62], [(.14, 0), (.15, .015), (.14, .03), (0, .03)], 20, WOODD); K.lathe('plain', [33.75, .80, .62], [(.11, 0), (.125, .02), (.11, .05), (.05, .065), (0, .066)], 18, lin('#c98f4f')); lantern(K, [34.2, 2.05, .4], 1.0, chain=.7); K.lights.pop(); gob(K, [34.2, 2.05, .4], 5.0, 0, '#ffa552', 1, .006); crate(K, [36.0, 0, -1.0], rot=np.pi/2); balls(K, np.array([[36.0+K.r.uniform(-.12, .12), .30, -1.0+K.r.uniform(-.2, .2)] for _ in range(14)]), .045, '#7a9a35'); jar(K, [32.1, 0, 1.55], .85, .26); jar(K, [32.6, 0, 1.7], .6, .2, '#a9553a')
    # ------------------------------------------------ salon (rond x = 46): 5.4 x 4.6
    K.chunk = 'salon'; a0, a1, b0, b1 = 43.3, 48.7, -2.3, 2.3; H5 = 3.1; f = lambda a, b, col='#1f5a63', h=H5: Facade(K, a, b, (46, 0), h, col, th=.3, bevel=.02, noise=.012, res=1.3); F = f((a0, b0), (a1, b0)); [rug_wall(F, F.x(t), 2.65, .9, 1.45, i, .04) for t, i in ((1.1, 7), (4.3, 3))]; mir = arch('horseshoe', .8, 1.25, 0, 1.25); K.slab('mirror', F.p(F.x(2.7), 0, .03), F.U, UP, mir, .02, c=(.8, .8, .8), bevel=0); K.slab('metal', F.p(F.x(2.7), 0, .05), F.U, UP, mir.buffer(.07).difference(mir.buffer(-.005)), .05, c=BRASS, bevel=.012); F.done(); dado(K, F, 1.0)
    F = f((a0, b0), (a0, b1)); door(F, F.x(3.4), 1.1, 2.3, 'horseshoe', '#6a3a22', band=CREAM, step=False); F.done(); dado(K, F, 1.0); F = f((a1, b0), (a1, b1)); window(F, F.x(2.3), 1.1, 1.0, 1.35, 'horseshoe', col='#c9a36b', band=CREAM); F.done(); dado(K, F, 1.0); F = f((a0, b1), (a1, b1)); F.done(); dado(K, F, 1.0); ground(K, 'zellige', a0-.3, b0, a1, b1); ceil(K, a0, b0, a1, b1, H5, 'z')
    def bank(c, L_, R):      # zitbank langs de muur met kussens
        c = np.asarray(c, float); K.box('wood', c+UP*.13, (L_, .26, .72), R, lin('#5b3b22'), bevel=.015, uvs=1/1.6); K.box('cloth', c+UP*.36, (L_, .22, .72), R, lin('#7a2338'), bevel=.06, ns=2, uvs=4); n = int(L_/.52)
        for i in range(n): soft(K, c+R@np.array([(i+.5)/n*L_-L_/2, .64, -.24]), (.50, .17, .40), ['#c9862f', '#1f6a68', '#7a2338', '#d9c39a'][i % 4], R@rotx(1.25))
    bank([46, 0, b0+.40], 4.4, np.eye(3)); bank([a1-.40, 0, .55], 3.0, roty(-np.pi/2)); rug_floor(K, [46, 0, .3], 3.0, 2.0, 1, np.pi/2); table(K, [46, 0, .05], .52, .42); teapot(K, [45.95, .44, 0], 1.2); [glass(K, [46+.28*np.sin(t), .432, .05+.28*np.cos(t)]) for t in (0, 1.3, 2.6, 4, 5.2)]; plate(K, [46.15, .435, .22], .13, '#2a5fa8', '#efe9dc'); pouf(K, [44.9, 0, .7]); pouf(K, [46.1, 0, 1.25], .28, .32, '#1f6a68'); lantern(K, [46, 2.15, 0], 1.6, chain=.6, facets=14); K.lights.pop(); gob(K, [46, 2.15, 0], 8.0, 0, '#ffb066', 1, .004)
    # ------------------------------------------------ trap (rond x = 58): gang met trap omhoog
    K.chunk = 'trap'; f = lambda a, b, col='#c98a63', h=5.2: Facade(K, a, b, (58, 0), h, col, th=.3, bevel=.02, noise=.014, res=1.4); F = f((57.1, -4.2), (57.1, 3)); F.done(); F2 = f((58.9, -4.2), (58.9, 3)); window(F2, F2.x(3.0), 2.9, .7, 1.0, 'horseshoe', col='#1d5c93', band=CREAM); F2.done(); F3 = f((57.1, 3), (58.9, 3)); F3.done(); F4 = f((57.1, -4.2), (58.9, -4.2)); door(F4, .9, 1.05, 2.15, 'horseshoe', '#1c5f57', band='#c9a36b', y=2.38, step=False); F4.done(); ground(K, 'zellige', 57.1, -.2, 58.9, 3)
    for i in range(14): y_ = (i+1)*.17; z_ = -.2-i*.26; K.box('rough', [58, y_/2, z_-.13], (1.8, y_, .27), None, tint('#dcb582', .08, .1), bevel=.018, lm=True, uvs=1/2, skip='dlrbu') if i < 14 else None; K.slab('zellige', [58, 0, z_+.006], [1, 0, 0], UP, sg.box(-.9, y_-.16, .9, y_-.03), .01, bevel=0, uvs=1/.4, keep=lambda p, q: False)
    ground(K, 'zellige', 57.1, -4.2, 58.9, -3.83, y=2.385); K.slab('wood', [58, 5.1, -.6], [1, 0, 0], [0, 0, 1], sg.box(-.9, -3.6, .9, 3.6), .03, c=WOODD*.7, bevel=0, uvs=1/1.6, keep=lambda p, q: False); lantern(K, [58, 3.9, -1.4], 1.0, chain=1.1); K.lights.pop(); gob(K, [58, 3.9, -1.4], 9.0, 0, '#ffb878', 1, .006); lantern(K, [57.36, .21, 2.55], .85, chain=0); K.lights.pop(); gob(K, [57.36, .22, 2.55], 1.6, 0, '#ffa552', 1, .006); jar(K, [58.6, 0, 2.6], .8, .22, '#2a5fa8', 1, True, '#e9e4d8'); K.sheet('rugs', lambda u, v: np.stack([58+(u-.5)*.8, .014+0*u, 1.4+(v-.5)*2.4], 1), 3, 6, (.254, .504, .496, .996), lm=(1, 2.4), flip=True)
    # theeblad dat Marco kan dragen (oorsprong = hand)
    K.chunk = 'theeblad'; K.lathe('metal', [0, 0, 0], [(.17, 0), (.185, .004), (.19, .022), (.18, .018), (.17, .008), (0, .008)], 26, BRASS); teapot(K, [-.05, .008, 0], .95); [glass(K, [.09, .008, .07*s_]) for s_ in (-1, 1)]
    # binnenplaats, keuken, salon en trap staan los van de rest: 40 m opzij, anders steken de huizen van het uitzicht erdoor
    for q in K.p:
        if q['chunk'] in ('patio', 'keuken', 'salon', 'trap'): q['v'] = q['v']+np.array([VER, 0, 0])
    K.night = [(p+np.array([VER*(p[0] > 15), 0, 0]), *r) for p, *r in K.night]; K.occ = [(v+np.array([VER*(v[:, 0].mean() > 15), 0, 0]), F_) for v, F_ in K.occ]
    at.update(bed=[0, .56, 1.0], deur=[-2.4, 0, -.75], raam=[2.4, .74, -.75]); return K, at


if __name__ == '__main__':
    K, at = build(); print(sum(len(p['f']) for p in K.p), 'driehoeken', len(K.p)); from collections import Counter; c = Counter()
    for p in K.p: c[p['chunk']] += len(p['f'])
    print(dict(c)); lm = sum(np.prod(p['lm'].max(0)-p['lm'].min(0)) for p in K.p if p['lm'] is not None); print('lm m2', round(lm))
