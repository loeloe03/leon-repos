"""De medina: zeeterras, poort, soek, plein, kledingwinkel en blauwe steeg met de deur van de riad."""
import os, sys, json, time
import numpy as np
import shapely, shapely.geometry as sg, shapely.ops as so
from kit import *
from props import *
import props as pr

BLUE, SKYB = '#3a78bd', '#a9cbe6'
TERR = sg.Polygon([(-9.5, 15.9), (9.5, 15.9), (9.5, 23.4), (6.2, 25), (-9.5, 25)])
GATE = sg.box(-1.5, 13.2, 1.5, 16.1)
SOUK = sg.Polygon([(-2.2, 13.5), (-1.9, 9.6), (-1.5, 5.6), (-1.8, 2.7), (-1.9, .7), (-1.9, -4.3), (1.8, -4.3), (1.7, .5), (2.1, 5), (2.4, 9.2), (2.2, 13.5)])
ALLEY = sg.Polygon([(-1.7, 2.7), (-6, 3.2), (-9.6, 2.3), (-13.4, 1.7), (-13.4, -1.9), (-12.4, -5), (-12.2, -10.4), (-7.9, -10.4), (-7.9, -8.3), (-10.2, -8.2), (-10.4, -5), (-11, -.4), (-9.4, .3), (-6, 1.1), (-1.8, .7)])
SQ = sg.box(-8, -15, 7, -4.2); LANE = sg.box(1.2, -21.5, 3.6, -14.9); SHOP = sg.box(7.4, -12.6, 12.8, -6.9); SDOOR = sg.box(6.9, -11.55, 7.5, -7.95); CAFE = sg.box(-10.6, -14.6, -7.9, -10.8)
OPEN = so.unary_union([TERR, GATE, SOUK, ALLEY, SQ, LANE, SHOP, SDOOR]); STAIR = dict(z0=-15.6, n=8, run=.36, rise=.165)


def ground_y(x, z): return np.where((x > 1.2) & (x < 3.6) & (z < STAIR['z0']), np.clip(np.ceil((STAIR['z0']-z)/STAIR['run']), 0, STAIR['n'])*STAIR['rise'], 0.)


def build():
    K = Kit(7); obs = []; at = {}; ob = lambda x, z, r: obs.append(sg.Point(x, z).buffer(r, 6)); obb = lambda x, z, w, d, rot=0: obs.append(sa.rotate(sg.box(x-w/2, z-d/2, x+w/2, z+d/2), -np.degrees(rot)))
    # ------------------------------------------------------------ grond
    def gr(mat, poly, col, y=0., uvs=.5, dens=1., noise=.016, res=1.0): K.slab(mat, [0, y, 0], [1, 0, 0], [0, 0, -1], sa.scale(poly, 1, -1, origin=(0, 0)), .3, c=col, bevel=0, res=res, noise=noise, nfreq=.55, uvs=uvs, keep=lambda a, b: False, dens=dens)
    gcol = lambda k, s: (lambda v: np.clip(np.array(k)*(1+.10*fbm(v, .5, 4, s))[:, None], 0, 1))
    C = sg.Point(-.8, -9.6); K.chunk = 'terras'; gr('cobble', sg.box(-9.8, 15.85, 10.2, 25.4).union(GATE).buffer(.05), gcol([1, .93, .84], 3)); K.chunk = 'soek'; gr('cobble', SOUK.buffer(.05).difference(GATE.buffer(.05)), gcol([.98, .90, .82], 4)); K.chunk = 'steeg'; gr('cobble', ALLEY.buffer(.05).difference(SOUK.buffer(.05)), gcol([.86, .92, 1.0], 5))
    K.chunk = 'plein'; gr('cobble', SQ.buffer(.05).difference(so.unary_union([SOUK, ALLEY]).buffer(.05)).difference(C.buffer(2.45)), gcol([1, .92, .84], 6)); gr('zellige', C.buffer(2.45, 24).difference(C.buffer(2.28, 24)), (.62, .60, .56), uvs=1/.6); gr('zellige', C.buffer(2.28, 24), (.80, .79, .76), uvs=1/1.5, noise=.006)
    # ------------------------------------------------------------ terras en stadsmuur
    K.chunk = 'terras'; stone = '#e6cfa6'; W = 13.4; P = sg.box(-W, 0, W, 6.3); gate = arch('horseshoe', 3.0, 4.35, 0, 0, 30)
    for i in range(13): P = P.union(sg.box(-W+2.16*i+.0, 6.2, -W+2.16*i+1.15, 7.05))
    P = P.difference(gate); k0 = lambda a, b: not (abs(a[1]) < 1e-4 and abs(b[1]) < 1e-4) and not (abs(abs(a[0])-W) < 1e-3 and abs(abs(b[0])-W) < 1e-3)
    K.slab('rough', [0, 0, 15.9], [1, 0, 0], UP, P, 2.6, c=tint(stone, .10, .30, 5), bevel=.06, res=1.3, noise=.07, nfreq=.6, uvs=1/3., keep=k0, dens=.9); K.slab('rough', [0, 0, 13.3], [-1, 0, 0], UP, sa.scale(P, -1, 1, origin=(0, 0)).intersection(sg.box(-3.2, 0, 3.2, 8)), .05, c=tint(stone, .10, .3, 6), bevel=0, res=1.2, noise=.05, uvs=1/3., keep=lambda a, b: False)
    fr = gate.buffer(.42).intersection(sg.box(-5, 0, 5, 9)).difference(gate.buffer(.02)); K.slab('rough', [0, 0, 16.0], [1, 0, 0], UP, fr, .16, c=tint('#f0dcb8', .06, .25, 7), bevel=.03, uvs=1/2.2)
    fr = sg.box(-2.6, 0, 2.6, 5.35).difference(sg.box(-2.35, 0, 2.35, 5.1)); K.slab('rough', [0, 0, 16.0], [1, 0, 0], UP, fr, .16, c=tint('#f0dcb8', .06, .25, 8), bevel=.03, uvs=1/2.2)
    band = sg.box(-2.35, 4.80, 2.35, 5.10).difference(gate.buffer(.42)); K.slab('zellige', [0, 0, 15.96], [1, 0, 0], UP, band, .08, bevel=.004, uvs=1/.6)
    # zeemuur met de schouder zoals bij de fotoplek
    x = np.linspace(-9.7, 9.7, 60); top = .86+1.0*smooth(-1.5, 4.8, x)+.05*np.sin(x*1.9)+.03*np.sin(x*4.3); wl = sg.Polygon([(-9.7, 0)]+[(9.7, 0)]+list(zip(x[::-1], top[::-1]))); K.slab('rough', [0, 0, 24.95], [-1, 0, 0], UP, sa.scale(wl, -1, 1, origin=(0, 0)), .75, c=tint('#ecd9b4', .10, .22, 9), bevel=.20, ns=4, res=.8, noise=.07, nfreq=.8, uvs=1/3., keep=lambda a, b: not (a[1] < 1e-4 and b[1] < 1e-4), back=False)
    obs.append(sg.box(-9.7, 24.85, 9.7, 26)); at['foto'] = [2.6, 24.35]
    for sx in (-1, 1): F = Facade(K, (sx*9.5, 15.9), (sx*9.5, 25.6), (0, 20), 2.3 if sx < 0 else 3.4, '#e6d0a8', mat='rough', th=.6, bevel=.12, noise=.06); F.done()
    # bastion rechts
    K.lathe('rough', [9.9, 0, 24.2], [(1.75, 0), (1.6, 1.2), (1.5, 2.6), (1.62, 2.7), (1.62, 2.95), (1.5, 3.0), (1.45, 3.5), (1.25, 3.5), (1.2, 2.95), (0, 2.95)], 22, lin('#e2cba0'), uvs=1/3.); obs.append(sg.Point(9.9, 24.2).buffer(1.75))
    # blauwe vissersboot
    bo = np.array([-5.6, 0, 20.9]); Rb = roty(.45); L_ = 3.5
    def hull(u, v): t = u*2-1; w = .62*(1-np.abs(t)**2.6)**.7; sh = .62+.26*np.abs(t)**2.2; ang = (v*2-1)*1.32; r = np.stack([t*L_/2*(1+.05*np.cos(ang)), .30+sh-(sh)*np.cos(ang)**.8-.12*0+.02-.30*(1-np.abs(t)**3)*0, np.sin(ang)/np.sin(1.32)*w*(.72+.28*np.abs(np.sin(ang)))], 1); r[:, 1] = .14+(sh)*(1-np.cos(ang)**.75)+.18*np.abs(t)**3; return bo+r@Rb.T
    bc = lambda v: np.where((((v-bo)@Rb)[:, 1] > .60)[:, None], lin('#e9e4d6'), lin('#2f7fc0'))*(1+.12*fbm(v, 4, 3, 2))[:, None]; K.sheet('wood', hull, 30, 15, (0, 0, 2.2, .9), bc, flip=True); K.sheet('wood', lambda u, v: hull(u, v)*[1, 1, 1]+UP*.012, 30, 15, (0, 0, 2.2, .9), lin('#c9b79a')*.8)
    for t in (-.95, -.1, .8): K.box('wood', bo+Rb@np.array([t, .62, 0]), (.22, .035, 1.02*(1-abs(t/1.75)**2.6)**.7+.1), Rb, lin('#b98f5e'), uvs=1/1.6)
    for t in (-1.0, 1.0): K.box('wood', bo+Rb@np.array([t, .08, 0]), (.16, .16, 1.0), Rb, WOODD, lm=False)
    for sd in (-1, 1): K.tube('wood', [bo+Rb@np.array([-1.5, .80, sd*.25]), bo+Rb@np.array([1.3, .70, sd*.30])], .018, 6, lin('#c8a878'))
    obb(-5.6, 20.9, 3.5, 1.3, .45); crate(K, [-7.9, 0, 18.4], rot=.3); crate(K, [-7.8, .29, 18.5], rot=-.1); crate(K, [-7.2, 0, 17.9], rot=.9); obb(-7.6, 18.2, 1.3, 1.0); balls(K, [[-7.2+K.r.uniform(-.18, .18), .12+.05*K.r.random(), 17.9+K.r.uniform(-.12, .12)] for _ in range(14)], .05, '#8fa3b0')
    for a in np.linspace(0, 6.28, 5)[:-1]: K.tube('cloth', [[-3.6+np.cos(t)*(.22+.015*a), .03+.035*a/1.57, 22.9+np.sin(t)*(.22+.015*a)] for t in np.linspace(0, 6.28, 16)], .022, 5, lin('#c9b68a'), cap=False)
    for x_, z_, s_ in ((3.6, 16.7, 1.0), (-3.6, 16.7, 1.05)): pot(K, [x_, 0, z_], .30, .52, '#c98f63'); plant(K, [x_, .48, z_], 'olive', 1.9, 34); ob(x_, z_, .36)
    bench = lambda x_, z_, r_: (K.box('rough', [x_, .40, z_], (1.7, .10, .46), roty(r_), tint('#ecdcbc', dirt=.1), bevel=.03, lm=True, uvs=1/2), [K.box('rough', np.array([x_, .18, z_])+roty(r_)@np.array([q, 0, 0]), (.26, .36, .38), roty(r_), tint('#e0c79c'), bevel=.03, lm=True, uvs=1/2, skip='u') for q in (-.62, .62)], obb(x_, z_, 1.8, .55, r_)); bench(-6.2, 24.2, 0); bench(5.6, 17.0, 0)
    # ------------------------------------------------------------ soek
    K.chunk = 'soek'; IN = (0, 5); f = lambda a, b, H, col, **k: Facade(K, a, b, k.pop('inside', IN), H, col, **k)
    def niche(F, x_, w, h, d, col='#d9c3a0', kind='rect', floor=.28, warm=0):
        o = arch(kind, w, h, 0, floor); F.hole(o, x_); D = F.th; bk = F.p(x_, 0, -D-d); H = h+floor+.35; q = lambda s_, y0, y1: sg.box(-s_/2, y0, s_/2, y1); t = tint(col, .08, .2, 4)
        K.slab('plaster', bk, F.U, UP, q(w+.7, floor, H), .02, c=t, bevel=0, uvs=1/3.2, keep=lambda a, b: False)
        for sd in (-1, 1): K.slab('plaster', F.p(x_+sd*(w/2+.35), 0, -D-d/2), F.N*sd, UP, q(d, floor, H), .02, c=t, bevel=0, uvs=1/3.2, keep=lambda a, b: False)
        for sd in (-1, 1): K.slab('plaster', F.p(x_, 0, -D), -F.U, UP, sg.box(-w/2-.35, floor, w/2+.35, H).difference(o), .02, c=t, bevel=0, uvs=1/3.2, keep=lambda a, b: False) if sd > 0 else None
        K.slab('wood', F.p(x_, H, -D-d/2), F.U, F.N, sg.box(-w/2-.35, -d/2, w/2+.35, d/2), .02, c=WOODD*.8, bevel=0, uvs=1/1.6, keep=lambda a, b: False); K.slab('wood', F.p(x_, floor, -D-d/2), F.U, -F.N, sg.box(-w/2-.35, -d/2-D, w/2+.35, d/2), .02, c=WOODL*.7, bevel=0, uvs=1/1.6, keep=lambda a, b: False)
        K.block(*tent(F, x_, w+.9, d+.1, H+.05, D)); return F.p(x_, floor, 0)
    def tent(F, x_, w, d, H, D): c = [F.p(x_+a, y, -D-(d if k else 0)) for y in (-.05, H) for k in (0, 1) for a in (-w/2, w/2)]; return np.array(c), np.array([[2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3], [4, 6, 7, 5]])
    # west 1: specerijen
    F = f((-2.2, 13.3), (-1.9, 9.6), 5.2, OCHRE); x_ = F.L/2; niche(F, x_, 2.7, 2.35, 1.7, floor=.42); window(F, F.x(1.0), 3.7, .7, .95, 'round', band=CREAM); window(F, F.x(2.7), 3.7, .7, .95, 'round', band=CREAM); F.done(dado=(.42, '#b9845a'), cornice=CREAM); awning(F, x_, 3.15, 3.0, 1.15, .42, (.5, .75, 0, .5))
    for r_ in range(3):
        for c_ in range(5): i = r_*5+c_; cone(K, F.p(x_-1.08+c_*.54, .46+.17*r_+.20, .10-.50*r_), .20, .24+.05*K.r.random(), SPICE[i % 9])
    K.box('wood', F.p(x_, .33, -.02), (2.72, .1, .5), F.R, WOODD, uvs=1/1.6); [K.box('wood', F.p(x_, .33+.17*k, -.1-.5*k), (2.72, .16+.1*k, .5), F.R, WOODD*.8, uvs=1/1.6) for k in (1, 2)]; shelf(K, F.R, F.p(x_, 0, -F.th-1.68), 2.6, [1.55, 1.95, 2.35])
    for yy in (1.57, 1.97, 2.37): [K.lathe('glaze', F.p(x_-1.15+.21*k, yy, -F.th-1.52), [(.06, 0), (.068, .02), (.068, .17), (.045, .20), (.048, .235), (0, .24)], 9, cols=np.array([lin(SPICE[(k*5+int(yy*9)) % 9])]*3+[lin('#d8cdb8')]*3)) for k in range(12)]
    for k in range(5): p = F.p(x_-1.1+.5*k, 2.62, .06); K.tube('leaves0', [p, p-UP*.5], .004, 4, lin('#6b5a3a')); bush(K, [p-UP*(.12+.08*q) for q in range(5)], 'herb', .14, 2, .03, col=[lin('#c7402a')*2.2, np.array([.9, .8, .4]), np.ones(3)][k % 3])
    lantern(K, F.p(x_, 2.35, -.5), .8, chain=.35); cone(K, [-1.35, .30, 13.0], .26, .30, SPICE[1]); cone(K, [-1.42, .30, 9.75], .25, .28, SPICE[4]); obs.append(sg.Polygon([F.p(0, 0)[[0, 2]], F.p(F.L, 0)[[0, 2]], F.p(F.L, 0, .30)[[0, 2]], F.p(0, 0, .30)[[0, 2]]])); ob(-1.35, 13, .3); ob(-1.42, 9.75, .28)
    sign(K, F, x_, 3.38, 1.35, .32, 4)
    # west 2: tapijten
    F = f((-1.9, 9.6), (-1.5, 5.6), 4.55, TERRA); door(F, F.x(3.35), .95, 2.15, 'round', '#256a8c', band=CREAM); window(F, F.x(1.0), 3.2, .6, .8, band=CREAM); F.done(dado=(.9, '#8f4f36'), cornice=CREAM); rug_wall(F, F.x(.62), 2.75, 1.0, 1.95, 0, .06); rug_wall(F, F.x(1.75), 2.80, 1.05, 2.05, 2, .06); rug_wall(F, F.x(2.58), 4.25, .8, 1.5, 5, .05)
    for i, (a_, h_) in enumerate(((.35, 1.2), (.52, 1.35), (.70, 1.1))): p = F.p(F.x(a_), 0, .22); rug_roll(K, p, UP*h_-F.N*.12, .085, [0, 2, 3][i])
    ob(*F.p(F.x(.52), 0, .22)[[0, 2]], .28)
    for i in range(6): rug_floor(K, F.p(F.x(1.75), 0, .34), 1.0, .62, [1, 3, 0, 4, 2, 5][i], np.arctan2(F.U[0], F.U[2])+np.pi/2, lift=.035*i)
    K.box('cloth', F.p(F.x(1.75), .10, .34), (.98, .19, .60), F.R, lin('#7a4a3a'), bevel=.03, uvs=4); obb(*F.p(F.x(1.75), 0, .34)[[0, 2]], .7, 1.05)
    # west 3: pinautomaat
    F = f((-1.5, 5.6), (-1.8, 2.7), 5.5, WHITE); F.hole(sg.box(-.36, .75, .36, 1.95), F.x(1.45)); window(F, F.x(1.45), 3.3, .8, 1.15, 'horseshoe', col='#1f6b4a', band='#c9a36b'); F.done(dado=(.75, SKYB), cornice='#d8b98a'); q = F.p(F.x(1.45), 0, 0); K.box('plain', q+UP*1.35-F.N*.10, (.70, 1.18, .12), F.R, lin('#2f6fb0'), bevel=.02); K.box('screen', q+UP*1.60-F.N*.035, (.34, .24, .02), F.R, lin('#8fd0ff'), bevel=.004); K.box('metal', q+UP*1.25-F.N*.02, (.40, .03, .13), F.R@rotx(.35), lin('#9aa0a6'), bevel=.008); K.box('plain', q+UP*1.06-F.N*.035, (.30, .035, .02), F.R, lin('#10151a'), bevel=.004)
    for a_ in range(3): [K.box('plain', q+UP*(1.268-.018*b_)+F.R@np.array([-.05+.05*a_, 0, .012+.028*b_-.02]), (.032, .012, .020), F.R@rotx(.35), lin('#e8e6df'), bevel=.003) for b_ in range(4)]
    K.box('sign', F.p(F.x(1.45), 2.18, .04), (.80, .26, .05), F.R, bevel=.0, skip='fblrtu'); sign(K, F, F.x(1.45), 2.18, .80, .27, 0); at['atm'] = [*F.p(F.x(1.45), 0, .55)[[0, 2]]]
    # oost 1: aardewerk
    F = f((2.2, 13.3), (2.4, 9.2), 5.7, CREAM); x_ = F.L/2; niche(F, x_, 2.9, 2.45, 1.6, col='#e9dcc4', floor=.16); window(F, F.x(1.1), 3.8, .75, 1.1, 'horseshoe', col='#7b4a2a', band='#c98f63'); window(F, F.x(2.95), 3.8, .75, 1.1, 'horseshoe', col='#7b4a2a', band='#c98f63'); F.done(dado=(.95, '#c98f63'), cornice='#c98f63'); awning(F, x_, 3.10, 3.1, 1.0, .38, (.5, .75, 0, .5), col=(.72, .9, 1.))
    shelf(K, F.R, F.p(x_, 0, -F.th-1.58), 2.8, [.75, 1.2, 1.65, 2.1], .34); cs = [('#f1ead9', '#1f57a4'), ('#1f57a4', '#f1ead9'), ('#e7b53c', '#1c6b58'), ('#1c7f72', '#efe6d2'), ('#b5522f', '#efdcb0')]
    for yy in (.77, 1.22, 1.67, 2.12):
        for k in range(8):
            c_ = cs[(k*3+int(yy*7)) % 5]; p = F.p(x_-1.2+.34*k, yy, -F.th-1.40)
            if yy < 1.1: tagine(K, p, .85, c_[1] if c_[1] != '#f1ead9' else '#b5522f')
            elif k % 2: plate(K, p+UP*.17-F.N*.10, .155, c_[0], c_[1], F.R@rotx(np.pi/2-.22))
            else: jar(K, p, .33, .11, c_[0], 1, True, c_[1])
    for i, (a_, b_, h_, r_) in enumerate(((-1.62, .30, .82, .27), (-1.25, .42, .55, .20), (1.66, .32, .90, .29), (1.22, .36, .48, .19), (-.8, -.25, .6, .2), (.7, -.2, .7, .22))): p = F.p(x_+a_, .16 if b_ < 0 else 0, b_); jar(K, p, h_, r_, ['#b9683f', '#1f57a4', '#c47a4c', '#1c7f72', '#e9e0cb', '#b9683f'][i], [0, 1, 0, 1, 1, 0][i], i in (1, 3, 4), [None, '#f1ead9', None, '#efe6d2', '#1f57a4', None][i]); b_ > 0 and ob(p[0], p[2], r_+.05)
    for i, a_ in enumerate((-1.9, 1.95)): [plate(K, F.p(x_+a_, 1.35+.42*k, .045), .17, *cs[(i*2+k) % 5], F.R@rotx(np.pi/2-.06)) for k in range(3)]
    sign(K, F, x_, 3.36, 1.35, .32, 6)
    # oost 2: lantaarns
    F = f((2.4, 9.2), (2.1, 5), 4.75, '#e2a98a'); x_ = F.L/2; niche(F, x_, 2.6, 2.5, 2.0, col='#a8674a', kind='round', floor=.16); F.done(dado=(.95, '#7f3f33'), cornice=CREAM, ); tileroof(F, x_-1.7, x_+1.7, 3.62, .6)
    for i in range(15): u_ = [(-.95, .30, 0), (0, .05, .1), (.95, .25, 0)][i % 3]; lantern(K, F.p(x_-1.0+.5*(i % 5)+.1*(i//5), 2.25-.32*((i*7) % 3)-.05*(i//5), -.45-.62*(i//5)), [.62, .85, .72, 1., .66][i % 5], ['#ffb45a', '#ff7a3a', '#6fd0ff', '#ffd27a', '#ff5a5a', '#7dffb0'][(i*5) % 6], chain=.45)
    for i, (a_, b_, s_) in enumerate(((-1.55, .28, 1.5), (1.6, .25, 1.7), (-1.0, -.2, 1.2), (.9, -.3, 1.3), (.1, -.5, 1.1))): p = F.p(x_+a_, .16 if b_ < 0 else 0, b_); lantern(K, p+UP*.23*s_, s_, ['#ffb45a', '#ffd27a', '#ff7a3a', '#6fd0ff', '#ffb45a'][i], chain=0); b_ > 0 and ob(p[0], p[2], .24)
    sign(K, F, x_, 3.05, 1.2, .29, 7)
    # oost 3: grote deur en sloffenrek
    F = f((2.1, 5), (1.7, .5), 5.5, '#ead7b2'); door(F, F.x(1.25), 1.25, 2.6, 'horseshoe', '#1f6b4a', band='#c9a36b', zel=True); window(F, F.x(1.25), 3.55, .7, .95, 'round', col='#1f6b4a', band=WHITE); window(F, F.x(3.3), 3.5, .9, 1.15, 'rect', col='#7b4a2a', shutters=True); F.done(dado=(.9, '#b98a58'), cornice='#c9a36b')
    at['sloffen'] = [*F.p(F.x(3.3), 0, .6)[[0, 2]]]; rack = F.p(F.x(3.3), 0, .05)
    for r_ in range(6): K.box('wood', F.p(F.x(3.3), .55+.36*r_, .07), (1.75, .02, .12), F.R, WOODD, uvs=1/1.6)
    K.goods = [(F, F.x(3.3), .55, 6, 7)]
    # oost 4: leer, manden, fruit
    F = f((1.7, .5), (1.8, -4.3), 5.0, OCHRE); window(F, F.x(1.1), 1.3, .85, 1.2, 'rect', col='#256a8c', band=WHITE); window(F, F.x(3.5), 3.2, .8, 1.0, 'round', col='#256a8c', band=WHITE); door(F, F.x(3.55), .95, 2.1, 'rect', '#8a3b2a', band=WHITE); F.done(dado=(.8, '#a8623c'), cornice=WHITE)
    c0 = np.array([1.18, 0, -.9]); Rc = roty(np.pi/2); K.box('wood', c0+UP*.62, (1.6, .06, .8), Rc, WOODL, uvs=1/1.6); [K.box('wood', c0+Rc@np.array([0, .70, sd*.40]), (1.6, .14, .03), Rc, lin('#2f7a56'), uvs=1/1.6) for sd in (-1, 1)]; [K.box('wood', c0+Rc@np.array([sd*.8, .70, 0]), (.03, .14, .8), Rc, lin('#2f7a56'), uvs=1/1.6) for sd in (-1, 1)]; obb(1.18, -.9, .85, 1.65)
    for sx in (-1, 1): ws = c0+Rc@np.array([-.35, .33, sx*.44]); K.tube('wood', [ws+Rc@np.array([np.sin(t)*.32, np.cos(t)*.32, 0]) for t in np.linspace(0, 2*np.pi, 19)], .022, 6, WOODD, cap=False); [K.tube('wood', [ws-Rc@np.array([np.sin(t)*.31, np.cos(t)*.31, 0]), ws+Rc@np.array([np.sin(t)*.31, np.cos(t)*.31, 0])], .011, 5, WOODD) for t in np.linspace(0, np.pi, 5)[:-1]]; K.box('wood', c0+Rc@np.array([.62, .30, sx*.33]), (.05, .60, .05), Rc, WOODD)
    g = [(a_, b_) for a_ in range(9) for b_ in range(8)]; balls(K, [c0+Rc@np.array([-.70+.088*a_+.04*(b_ % 2), .70+.035*((a_*3+b_) % 2), -.32+.09*b_]) for a_, b_ in g], .045, '#e8841a'); balls(K, [c0+Rc@np.array([.12+.10*a_, .70+.05*((a_+b_) % 2), -.30+.10*b_]) for a_ in range(3) for b_ in range(7)], .05, '#c62f2a'); balls(K, [c0+Rc@np.array([.46+.09*a_, .70, -.31+.09*b_]) for a_ in range(4) for b_ in range(8)], .042, '#d9c23a')
    for i, (z_, s_) in enumerate(((-2.35, 1.), (-2.0, .85), (-2.7, .8))): pouf(K, [1.43-.1*(i % 2), .0 if i else 0, z_], .24*s_, .28*s_, ['#a8552c', '#7a2f2a', '#c58a3a'][i]); ob(1.43, z_, .26)
    for i in range(7): p = F.p(F.x(1.9+.22*i), 2.45-.10*(i % 2), .10); K.tube('leather', [p+UP*.0, p-UP*.35+F.U*.08, p-UP*.42, p-UP*.35-F.U*.08, p], .006, 4, lin('#5a3018'), cap=False); K.box('leather', p-UP*.50, (.22, .24, .08), F.R, lin(['#a8552c', '#6b3420', '#c58a3a', '#8a3b2a'][i % 4]), bevel=.03)
    # west 4: stoffenwinkel (tussen steeg en plein)
    F = f((-1.9, .72), (-1.9, -4.25), 5.1, '#ecd0a6'); x_ = F.x(1.75); niche(F, x_, 2.35, 2.35, 1.6, col='#e3cba4', floor=.42); door(F, F.x(4.05), .95, 2.15, 'pointed', '#7a2f5a', band=CREAM); window(F, F.x(4.05), 3.25, .7, .95, 'round', col='#7a2f5a', band=CREAM); window(F, x_, 3.75, .8, 1.0, 'horseshoe', col='#7b4a2a', band=CREAM); F.done(dado=(.42, '#a8623c'), cornice=CREAM); shelf(K, F.R, F.p(x_, 0, -F.th-1.58), 2.5, [.95, 1.42, 1.89, 2.36], .36); pal = ['#b3262e', '#e0a53a', '#1f5fa8', '#f0e6d0', '#2f7a56', '#7a2f5a', '#d9762f', '#1c7f8f', '#e07a9a', '#c9b48a', '#3b3f58']
    for r_, y_ in enumerate((.97, 1.44, 1.91, 2.38)):
        for k in range(7):
            for j in range(4+(k*r_) % 3): K.box('cloth', F.p(x_-1.05+.35*k+K.r.uniform(-.008, .008), y_+.03+.052*j, -F.th-1.40), (.31, .05, .30), F.R@roty(K.r.normal()*.03), lin(pal[(k*4+j*3+r_*5) % 11]), bevel=.020, uvs=4)
    K.tube('wood', [F.p(x_-1.15, 2.62, .02), F.p(x_+1.15, 2.62, .02)], .016, 6, WOODD)
    for k in range(8): ph = k*1.7; K.sheet('doek', lambda u, v: np.stack([F.p(x_-1.02+.29*k+(a-.5)*.20+.012*np.sin(b*5+ph), 2.63-(.95+.12*(k % 3))*b, .02+.022*np.sin(a*14+ph)*(.4+b)+.03*np.sin(b*3+ph)*b) for a, b in zip(u, v)]), 9, 8, (0, 0, 1.6, 7), lin(pal[(k*3+1) % 11]), two=True)
    K.box('wood', F.p(x_, .33, .02), (2.38, .10, .42), F.R, WOODD, uvs=1/1.6)
    for k in range(5): K.lathe('cloth', F.p(x_-.9+.42*k, .52, -.02), [(0, -.30), (.062, -.30), (.066, 0), (.062, .30), (0, .30)], 12, lin(pal[(k*2+4) % 11]), R=F.R@rotx(np.pi/2-.0), uvs=4)
    # bogen, latten en doeken boven de soek
    def across(a, b, y1, h, col, th=.6, kind='pointed', y0=0): a, b = np.array(a, float), np.array(b, float); L = np.linalg.norm(b-a); U = np.array([(b-a)[0]/L, 0, (b-a)[1]/L]); P = sg.box(0, 0, L, y1).difference(arch(kind, L-.36, h, L/2, 0, 26)); N = np.cross(U, UP); K.slab('plaster', np.array([a[0], 0, a[1]])+N*th/2, U, UP, P, th, c=tint(col, .06, .3, 3), bevel=.03, res=1.2, noise=.02, uvs=1/3.2, back=True, keep=lambda p, q: not (p[1] < 1e-4 and q[1] < 1e-4) and not (abs(p[0]-q[0]) < 1e-4 and (p[0] < 1e-3 or p[0] > L-1e-3))); [obs.append(sg.Point(*(a if k else b)).buffer(.20)) for k in (0, 1)]
    across((-1.72, 3.05), (1.95, 3.05), 4.3, 3.45, WHITE); across((-1.95, -4.1), (1.85, -4.1), 4.6, 3.6, '#ead7b2', kind='horseshoe')
    for i in range(36):
        z_ = 12.6-.245*i
        if K.r.random() < .10: continue
        K.box('wood', [.15+K.r.uniform(-.1, .1), 4.28+.03*np.sin(i)+K.r.uniform(-.02, .02), z_], (4.9, .05, .10+.04*K.r.random()), rotz(K.r.normal()*.008)@roty(K.r.normal()*.03), WOODL*K.r.uniform(.55, .95), bevel=.006, uvs=1/1.6)
    for x_ in (-1.75, .1, 2.0): K.box('wood', [x_, 4.20, 8.3], (.12, .12, 9.4), None, WOODD, bevel=.012, uvs=1/1.6)
    for i, (z_, c_) in enumerate(((11.2, '#c8452f'), (8.2, '#e0a83a'), (5.4, '#2f7f8f'))): K.sheet('doek', lambda u, v: np.stack([-1.9+4.0*u, 4.15-.42*np.sin(np.pi*u)-.05*np.sin(v*9+u*4)*np.sin(np.pi*u), z_+(v-.5)*1.5], 1), 14, 8, (0, 0, 9, 4), lin(c_), two=True)
    for i in range(3): lantern(K, [.05*(-1)**i, 3.25, 10.8-3.1*i], 1.15, chain=.70)
    for (a_, b_) in (([-1.9, 4.9, 13], [2.0, 4.7, 4.6]), ([-1.7, 4.4, 3.4], [1.7, 4.7, -3.9]), ([1.7, 5.0, .4], [-1.9, 4.5, -4])): t = np.linspace(0, 1, 12); a_, b_ = np.array(a_, float), np.array(b_, float); K.tube('metal', a_+(b_-a_)*t[:, None]-UP*(.45*np.sin(np.pi*t))[:, None], .009, 4, lin('#15130f'), cap=False)
    build2(K, obs, at, dict(f=f, niche=niche, across=across, ob=ob, obb=obb, bench=bench)); return K, obs, at


def build2(K, obs, at, H):
    f, niche, across, ob, obb = (H[k] for k in ('f', 'niche', 'across', 'ob', 'obb'))
    # ------------------------------------------------------------ blauwe steeg
    K.chunk = 'steeg'; f = lambda a, b, h, col='#cfe3f2', inside=(-11, 0), dado=(1.75, BLUE), items=(), cor=None: (lambda F: ([i(F) for i in items], F.done(dado=dado, cornice=cor), F)[-1])(Facade(K, a, b, inside, h, col))
    F1 = f((-1.8, 2.7), (-6, 3.2), 4.7, inside=(-4, 2), items=[lambda F: door(F, F.x(1.7), .95, 2.05, 'round', '#2b8f94', band=WHITE), lambda F: window(F, F.x(3.3), 2.6, .7, .9, 'rect', col='#1d5c93', band=WHITE)])
    F2 = f((-6, 3.2), (-9.6, 2.3), 4.2, inside=(-8, 1), items=[lambda F: window(F, F.x(1.7), 1.35, .9, 1.2, 'horseshoe', col='#e9eef2', band=WHITE)])
    F3 = f((-9.6, 2.3), (-13.4, 1.7), 4.9, inside=(-11.5, 0), items=[lambda F: window(F, F.x(1.6), 2.9, .7, 1.0, 'rect', col='#1d5c93')])
    for F, xs in ((F1, (.6, 2.6, 3.7)), (F2, (.6, 1.1, 2.6, 3.1)), (F3, (.5, 2.6, 3.2))):       # bloempotten aan de muur en op de grond
        for i, a_ in enumerate(xs):
            q = F.p(F.x(a_), 0, .22); c_ = ['#d9762f', '#c4392f', '#e6b13a', '#f1ead9', '#2b8f94'][(i*2+int(a_*3)) % 5]; pot(K, q, .16, .27, c_); plant(K, q+UP*.24, 'herb', .95, 20); ob(q[0], q[2], .18); q = F.p(F.x(a_+.12), 1.9+.25*(i % 2), .12); pot(K, q, .09, .15, ['#c4392f', '#e6b13a', '#d9762f'][i % 3]); plant(K, q+UP*.12, 'herb', .52, 12)
    # gevel van de riad
    K.chunk = 'riad'; F = Facade(K, (-13.4, 1.7), (-13.4, -1.9), (-10, 0), 5.4, '#e9d5b0'); x_ = F.x(1.75); door(F, x_, 1.55, 2.95, 'horseshoe', '#5a2f1c', band=CREAM, double=True, frame=.26, zel=True, leaf='riaddeur'); window(F, x_, 3.95, .75, .95, 'horseshoe', col='#5a2f1c', band=CREAM); F.done(dado=(1.05, '#7f3b2c'), cornice='#c9a36b'); tileroof(F, x_-1.35, x_+1.35, 3.78, .55)
    for sx in (-1, 1): lantern(K, F.p(x_+sx*1.28, 2.45, .24), 1.0, '#ff9a3a', chain=.12); K.tube('metal', [F.p(x_+sx*1.28, 2.84, .02), F.p(x_+sx*1.28, 2.87, .24)], .012, 6, IRON); q = F.p(x_+sx*1.42, 0, .30); pot(K, q, .24, .42, '#b9683f'); plant(K, q+UP*.38, 'olive', 1.5, 34); ob(q[0], q[2], .28)
    sign(K, F, x_+1.42 if F.fl else x_-1.42, 1.72, .62, .24, 3); at['riad'] = [*F.p(x_, 0, .95)[[0, 2]]]; at['riaddeur'] = [*F.p(x_, 0, -.2).round(3).tolist()]
    K.chunk = 'steeg'; f((-13.4, -1.9), (-12.4, -5), 4.6, inside=(-11, -3), items=[lambda F: window(F, F.x(1.7), 1.5, .75, 1.05, 'round', col='#e9eef2', band=WHITE)]); F = f((-12.4, -5), (-12.2, -10.5), 5.0, inside=(-11, -7), items=[lambda F: door(F, F.x(1.7), .95, 2.1, 'pointed', '#e0a53a', band=WHITE), lambda F: window(F, F.x(3.9), 2.5, .8, 1.1, 'rect', col='#1d5c93', band=WHITE)])
    for i, a_ in enumerate((.6, 2.9, 3.3, 4.6)): q = F.p(F.x(a_), 0, .2); jar(K, q, [.55, .42, .7, .5][i], [.18, .15, .21, .17][i], ['#2b5fa8', '#c47a4c', '#e6e0d0', '#b9683f'][i], i % 2, i == 0); ob(q[0], q[2], .22)
    f((-1.9, .7), (-6, 1.1), 4.9, inside=(-4, 2), items=[lambda F: window(F, F.x(1.6), 1.4, .75, 1.0, 'rect', col='#e9eef2', shutters=True)]); F = f((-6, 1.1), (-9.4, .3), 4.4, inside=(-8, 2), items=[lambda F: door(F, F.x(1.5), .9, 2.0, 'rect', '#1f5fa8', band=WHITE)]); f((-9.4, .3), (-11, -.4), 4.4, inside=(-11, 1)); f((-11, -.4), (-10.4, -5), 4.7, inside=(-12, -3), items=[lambda F: window(F, F.x(2.4), 2.5, .8, 1.0, 'round', col='#1d5c93', band=WHITE)]); F6 = f((-10.4, -5), (-10.2, -8.2), 4.5, inside=(-11, -6)); f((-10.2, -8.2), (-7.95, -8.3), 4.6, inside=(-9, -9), dado=(1.3, BLUE)); f((-12.25, -10.4), (-7.95, -10.4), 4.6, inside=(-9, -9), dado=(1.3, BLUE), items=[lambda F: window(F, F.x(2.0), 1.6, .8, 1.0, 'horseshoe', col='#e9eef2', band=WHITE)])
    across((-12.55, -4.7), (-10.25, -4.9), 3.9, 3.0, '#5b93cc', .7, 'pointed'); across((-1.75, .72), (-1.75, 2.68), 4.4, 3.0, '#5b93cc', .5, 'horseshoe')
    t = np.linspace(0, 1, 26); bush(K, np.stack([-10.2-2.0*t, 4.5+.15*np.sin(t*9)-.0*t, 2.02-.32*t], 1), 'boug', .52, 9, .20, (0, .1, -1)); s_ = np.linspace(0, 1, 22); bush(K, np.stack([-9.95-.35*np.sin(s_*4), 4.4-3.2*s_, 2.12+0*s_], 1), 'boug', .44, 6, .15, (0, .1, -1)); K.tube('bark', np.stack([-9.9-.2*np.sin(s_*5), 4.4*(1-s_), 2.10+.02*np.sin(s_*9)], 1), .028, 6, lin('#7a5f48'))
    rug_wall(K_f := Facade(K, (-10.4, -5), (-10.2, -8.2), (-11, -6), 1, WHITE), K_f.x(1.7), 2.6, 1.0, 1.9, 3, .05); st = H['bench']; q = np.array([-11.75, 0, -2.6]); stool(K, q, .45, '#e6b13a', .3); ob(q[0], q[2], .25)
    # ------------------------------------------------------------ plein
    K.chunk = 'plein'; IN = (-.5, -9.5); g = lambda a, b, h, col, **k: Facade(K, a, b, k.pop('inside', IN), h, col, **k)
    F = g((-8, -4.2), (-8, -8.35), 5.8, '#e9b48f'); window(F, F.x(1.1), 3.4, .9, 1.35, 'horseshoe', col='#7b4a2a', band=CREAM); window(F, F.x(3.0), 3.4, .9, 1.35, 'horseshoe', col='#7b4a2a', band=CREAM); door(F, F.x(2.0), 1.1, 2.35, 'round', '#256a8c', band=CREAM); F.done(dado=(.95, '#a85c42'), cornice=CREAM, edge='r' if F.fl else 'l')
    across((-7.75, -10.45), (-7.75, -8.25), 4.7, 3.2, '#ead7b2', .5, 'horseshoe')
    # theehuis met galerij
    F = g((-8, -10.4), (-8, -15), 5.6, CREAM); L = F.L
    for a_ in (1.2, 3.4): F.hole(arch('horseshoe', 1.75, 3.05, 0, 0, 26), F.x(a_)); window(F, F.x(a_), 3.85, .8, 1.15, 'round', col='#1f6b4a', band='#c9a36b', deep=.12)
    F.done(cornice='#c9a36b', edge='lr')
    for a_ in (1.2, 3.4): o = arch('horseshoe', 1.75, 3.05, 0, 0, 26); fr = o.buffer(.20).intersection(sg.box(-3, 1.9, 3, 9)).difference(o.buffer(.012)); K.slab('zellige', F.p(F.x(a_), 0, .03), F.U, UP, fr, .05, bevel=.006, uvs=1/.55)
    for a_, w_ in ((.16, .32), (2.3, .40), (4.44, .32)): K.slab('zellige', F.p(F.x(a_), 0, .025), F.U, UP, sg.box(-w_/2, 0, w_/2, 1.25), .04, bevel=.006, uvs=1/.6)
    sign(K, F, F.x(2.3), 3.42, 1.3, .36, 2)
    room(K, CAFE, 3.4, '#e6c89a', 'zellige', dado=(1.3, 'zellige'), inside=(-9.3, -12.7), open_='e'); obs.append(sg.box(-10.6, -14.6, -9.7, -10.8))
    for z_, idx in ((-11.6, 0), (-13.6, 1)): K.box('cloth', [-10.25, .24, z_], (1.7, .40, .72), roty(np.pi/2), lin('#8c2f2a'), bevel=.05, uvs=4); [K.box('cloth', [-10.48, .60, z_+d_], (.62, .42, .16), roty(np.pi/2)@rotx(-.18), lin(c_), bevel=.06, uvs=4) for d_, c_ in ((-.5, '#d9a23a'), (.16, '#2f6f7f'))]; lantern(K, [-9.4, 2.5, z_], .95, chain=.6)
    K.box('wood', [-9.2, .52, -12.62], (.62, 1.04, 1.25), None, lin('#7a4a2a'), bevel=.02, uvs=1/1.6); K.box('zellige', [-9.2, 1.06, -12.62], (.72, .05, 1.35), None, (1, 1, 1), bevel=.01, uvs=1/.6); obb(-9.2, -12.62, .75, 1.4); teapot(K, [-9.15, 1.085, -12.35], 1.15); teapot(K, [-9.3, 1.085, -12.85], .95, BRASS); [glass(K, [-9.02+.09*(i % 2), 1.085, -12.70-.10*(i//2)]) for i in range(6)]; at['thee'] = [-8.35, -12.55]; at['omar'] = [-8.75, -12.0]
    tb = [(-6.55, -11.5), (-6.3, -13.6), (-4.6, -12.9)]
    for i, (x_, z_) in enumerate(tb):
        table(K, [x_, 0, z_], .36, .50); ob(x_, z_, .40); teapot(K, [x_-.08, .515, z_+.05], .9, [lin('#c9c6bd'), BRASS][i % 2]); [glass(K, [x_+.16*np.cos(a_), .515, z_+.16*np.sin(a_)]) for a_ in (0, 1.2, 4)]
        for k in range(3): a_ = k*2.1+i; q = [x_+.74*np.sin(a_), 0, z_+.74*np.cos(a_)]; (pouf if k % 2 == i % 2 else lambda K_, q_: stool(K_, q_, .42, ['#2f6f8f', '#c4392f', '#1f6b4a'][i], a_))(K, q); ob(q[0], q[2], .24)
    sail(K, [(-7.9, 4.1, -10.5), (-7.9, 3.9, -14.8), (-3.5, 3.0, -14.2), (-3.7, 3.15, -10.9)], '#e9ddc6'); [K.tube('wood', [[x_, 0, z_], [x_*1.0, y_, z_]], .035, 8, WOODD) for x_, y_, z_ in ((-3.5, 3.05, -14.2), (-3.7, 3.2, -10.9))]; ob(-3.5, -14.2, .1); ob(-3.7, -10.9, .1)
    # noordwand: fondoek
    F = g((-8, -15), (1.2, -15), 6.4, '#ead7b2'); o = arch('horseshoe', 1.9, 3.3); door(F, F.x(4.1), 1.75, 3.15, 'horseshoe', '#3f5f3a', band='#c9a36b', double=True, frame=.32, zel=True); [window(F, F.x(a_), 1.55, .95, 1.4, 'horseshoe', col='#5a3a22', band=WHITE) for a_ in (1.5, 6.9)]; [window(F, F.x(a_), 4.25, .75, 1.15, 'round', col='#5a3a22', band=WHITE) for a_ in (1.5, 4.1, 6.9)]; F.done(dado=(.9, '#b98a58'), cornice='#c9a36b', edge='lr'); tileroof(F, F.x(4.1)-1.5, F.x(4.1)+1.5, 3.98, .6)
    F = g((3.6, -15), (7, -15), 5.7, '#dba07c'); window(F, F.x(1.7), 1.45, 1.0, 1.4, 'horseshoe', col='#256a8c', band=CREAM); window(F, F.x(1.7), 3.8, .8, 1.1, 'round', col='#256a8c', band=CREAM); F.done(dado=(.9, '#8f4f36'), cornice=CREAM, edge='lr'); K.box('rough', [5.2, .22, -14.72], (2.4, .44, .5), None, tint('#dcc096'), bevel=.03, lm=True, uvs=1/2, skip='u'); obb(5.2, -14.72, 2.5, .55)
    for x_ in (4.3, 5.2, 6.1): pot(K, [x_, .44, -14.72], .15, .26, '#b9683f'); plant(K, [x_, .67, -14.72], 'herb', .9, 20)
    F = g((7, -4.2), (1.75, -4.2), 5.4, WHITE); door(F, F.x(1.3), 1.05, 2.3, 'round', '#1f6b4a', band='#c9a36b'); window(F, F.x(3.3), 1.35, 1.0, 1.35, 'rect', col='#1f6b4a', band='#c9a36b'); [window(F, F.x(a_), 3.6, .75, 1.1, 'horseshoe', col='#1f6b4a', band='#c9a36b') for a_ in (1.3, 3.3)]; F.done(dado=(.9, '#7fa7c9'), cornice='#c9a36b', edge='lr')
    F = g((-1.85, -4.2), (-8, -4.2), 5.2, '#e6c08c'); window(F, F.x(1.6), 1.35, 1.0, 1.35, 'rect', col='#7b4a2a', shutters=True, band=CREAM); rug_wall(F, F.x(3.3), 3.0, 1.15, 2.2, 5, .06); rug_wall(F, F.x(4.7), 3.0, 1.15, 2.2, 1, .06); [window(F, F.x(a_), 3.65, .7, .95, 'round', col='#7b4a2a', band=CREAM) for a_ in (1.6, 3.9)]; F.done(dado=(.9, '#a8623c'), cornice=CREAM, edge='lr')
    # fontein
    c = np.array([-.8, 0, -9.6]); oc = lambda r: sg.Point(0, 0).buffer(r, 2); mb = lin('#d6cdbb'); a8 = np.arange(8)*np.pi/4
    for a_ in a8: n_ = np.array([np.sin(a_), 0, np.cos(a_)]); U = np.cross(UP, n_); hw = 1.45*np.tan(np.pi/8); K.slab('zellige', c+n_*1.45, U, UP, sg.box(-hw, 0, hw, .50), .02, bevel=0, uvs=1/.5, keep=lambda p, q: False, dens=1.5); K.slab('zellige', c+n_*1.22, -U, UP, sg.box(-hw*.85, .1, hw*.85, .50), .02, bevel=0, uvs=1/.5, keep=lambda p, q: False)
    rim = sa.rotate(oc(1.45/np.cos(np.pi/8)+.05), 22.5).difference(sa.rotate(oc(1.20/np.cos(np.pi/8)-.04), 22.5)); K.slab('marble', c+UP*.57, [1, 0, 0], [0, 0, -1], rim, .08, c=mb, bevel=.02, uvs=.5, dens=1.5); K.slab('water', c+UP*.44, [1, 0, 0], [0, 0, -1], sa.rotate(oc(1.33), 22.5), .01, c=lin('#3f8f8f'), bevel=0, keep=lambda p, q: False)
    K.lathe('marble', c, [(.30, .1), (.26, .46), (.15, .52), (.115, .62), (.13, .80), (.10, .98), (.16, 1.06), (.52, 1.18), (.60, 1.24), (.60, 1.27), (.55, 1.265), (.40, 1.20), (.12, 1.17), (.07, 1.18), (.055, 1.36), (.09, 1.42), (.06, 1.50), (0, 1.53)], 24, mb); K.lathe('water', c, [(.56, 1.245), (0, 1.245)], 20, lin('#3f8f8f')); ob(c[0], c[2], 1.58); at['fontein'] = [-.8, -7.6]
    # boom met bank, palm
    tc = np.array([4.1, 0, -6.6]); K.lathe('rough', tc, [(.95, 0), (.97, .02), (.95, .40), (.90, .45), (.70, .45), (.66, .42), (.66, .30)], 24, lin('#e2cba0'), uvs=1/2.); K.lathe('plain', tc, [(.67, .34), (.3, .38), (0, .38)], 14, lin('#4a3524')); tree(K, tc+UP*.3, 3.7, leaf='olive', crown=1.6, n=460, fruit=26); ob(4.1, -6.6, 1.02)
    pc = np.array([-6.6, 0, -5.6]); K.lathe('rough', pc, [(.62, 0), (.62, .34), (.58, .38), (.44, .38), (.42, .28)], 20, lin('#e2cba0'), uvs=1/2.); K.lathe('plain', pc, [(.43, .30), (0, .33)], 12, lin('#4a3524')); palm(K, pc+UP*.2, 6.2); ob(-6.6, -5.6, .68)
    crate(K, [6.4, 0, -5.0], rot=.2); crate(K, [6.4, .29, -5.05], rot=-.2); obb(6.4, -5.0, .7, .6); jar(K, [5.7, 0, -4.75], .8, .26, '#b9683f'); ob(5.7, -4.75, .28)
    # ------------------------------------------------------------ kledingwinkel
    K.chunk = 'plein'; F = g((7, -15), (7, -4.2), 5.6, '#efe0c4'); s0 = lambda z_: F.x(abs(z_+15)); F.hole(arch('horseshoe', 3.3, 3.25, 0, 0, 34), s0(-9.75)); [window(F, s0(z_), 1.35, .85, 1.25, 'horseshoe', col='#256a8c', band='#c9a36b') for z_ in (-13.6, -5.6)]; [window(F, s0(z_), 4.15, .7, 1.0, 'round', col='#256a8c', band='#c9a36b') for z_ in (-12.6, -10.7, -8.8, -6.9)]; F.done(dado=(.95, '#2f7a72'), cornice='#c9a36b', edge='lr'); o = arch('horseshoe', 3.3, 3.25, 0, 0, 34); K.slab('zellige', F.p(s0(-9.75), 0, .035), F.U, UP, o.buffer(.24).intersection(sg.box(-5, 0, 5, 9)).difference(o.buffer(.012)), .06, bevel=.008, uvs=1/.55); K.slab('plaster', F.p(s0(-9.75), 0, .055), F.U, UP, o.buffer(.30).intersection(sg.box(-5, 0, 5, 9)).difference(o.buffer(.235)), .09, c=tint(CREAM, dirt=.1), bevel=.012, uvs=1/3.2)
    awning(F, s0(-9.75), 4.02, 4.3, 1.55, .55, (.5, .75, 0, .5)); sign(K, F, s0(-9.75), 4.45, 2.5, .62, 1); at['winkel'] = [6.2, -9.75]
    for z_ in (-11.95, -7.55): q = np.array([6.55, 0, z_]); K.goods.append(('rail', q+UP*0, .0, z_))
    K.chunk = 'winkel'; room(K, SHOP, 3.6, '#ead3ac', 'zellige', dado=(1.0, 'plaster:#a8452f'), inside=(10, -9.7), beams=True, open_='w', holes={'w': [(SHOP.bounds, arch('horseshoe', 3.3, 3.25, 0, 0, 34), -9.75)]})
    x0, z0, x1, z1 = SHOP.bounds; rug_floor(K, [9.6, 0, -9.75], 2.0, 3.2, 0, np.pi/2); rug_floor(K, [11.6, 0, -11.2], 1.2, 2.0, 2, .1)
    for x_, z_, s_ in ((8.9, -8.3, 1.2), (8.9, -11.2, 1.2), (11.4, -9.75, 1.55)): lantern(K, [x_, 2.55, z_], s_, chain=.95-.27*s_)
    # toonbank, spiegel, planken
    K.box('wood', [11.75, .48, -9.6], (.62, .96, 1.9), None, lin('#7a4a2a'), bevel=.02, uvs=1/1.6); K.box('wood', [11.75, .985, -9.6], (.74, .05, 2.05), None, WOODL*.9, bevel=.012, uvs=1/1.6); obb(11.75, -9.6, .8, 2.1); teapot(K, [11.7, 1.01, -10.25], 1.0); [glass(K, [11.6+.09*(i % 2), 1.01, -10.02+.09*(i//2)]) for i in range(3)]; at['hassan'] = [10.95, -8.25]; at['toonbank'] = [10.6, -9.6]
    K.box('wood', [8.55, 1.12, -12.52], (1.05, 2.16, .07), rotx(-.0), lin('#8a5a30'), bevel=.02, uvs=1/1.6); K.slab('mirror', [8.55, 0, -12.478], [1, 0, 0], UP, arch('horseshoe', .74, 1.92, 0, .16, 26), .01, bevel=0, keep=lambda p, q: False); at['spiegel'] = [8.55, -11.6]; obb(8.55, -12.5, 1.1, .25)
    Re = roty(-np.pi/2); shelf(K, Re, [12.76, 0, -9.6], 3.6, [1.45, 1.95, 2.45], .36)
    pal = ['#b3262e', '#e0a53a', '#1f5fa8', '#f0e6d0', '#2f7a56', '#7a2f5a', '#d9762f', '#1c7f8f', '#6b3420', '#c9b48a']
    for r_, y_ in enumerate((1.47, 1.97)):
        for k in range(9):
            n_ = 3+int(K.r.integers(0, 3)); z_ = -11.2+.40*k
            for j in range(n_): K.box('cloth', [12.58+K.r.uniform(-.01, .01), y_+.028+.055*j, z_], (.33, .052, .28), roty(np.pi/2+K.r.normal()*.03), lin(pal[(k*3+j*2+r_) % 10]), bevel=.022, uvs=4)
    for k in range(9): K.goods.append(('fez', np.array([12.56, 2.47, -11.15+.39*k]), 0, k))
    K.goods += [('rail', np.array([10.3, 0, -7.35]), np.pi/2, 1), ('rail', np.array([10.6, 0, -12.15]), np.pi/2, 2), ('pop', np.array([8.15, 0, -7.55]), -2.4, 0), ('slof', np.array([12.4, .02, -7.3]), 0, 0)]; obb(10.3, -7.35, 2.3, .55); obb(10.6, -12.15, 2.3, .55); ob(8.15, -7.55, .32); ob(6.55, -11.95, .3); ob(6.55, -7.55, .3)
    for k, (i_, a_) in enumerate(((0, .35), (4, 1.0), (2, 1.65))): rug_wall(F2_ := Facade(K, (12.8, -6.9), (7.4, -6.9), (10, -9), 1, WHITE), F2_.x(.75+1.35*k), 3.15, .95, 1.0, i_, .05)
    K.box('wood', [12.35, .22, -7.55], (.62, .44, .5), None, WOODD, uvs=1/1.6); pouf(K, [9.4, 0, -8.6], .27, .3); pouf(K, [9.1, 0, -10.9], .27, .3, '#2f6f7f'); ob(9.4, -8.6, .26); ob(9.1, -10.9, .26); obb(12.35, -7.5, .7, .7)
    # ------------------------------------------------------------ trappensteeg
    K.chunk = 'trap'; S = STAIR; top = S['n']*S['rise']
    for i in range(S['n']): y_ = (i+1)*S['rise']; z_ = S['z0']-i*S['run']; K.box('rough', [2.4, y_/2-.1, z_-S['run']/2-.02], (2.5, y_+.2, S['run']+.04), None, tint(['#e6cfa6', '#d9bd90'][i % 2], .08, .1), bevel=.022, lm=True, uvs=1/2., skip='dlrb'); K.slab('zellige', [2.4, 0, z_+.004], [1, 0, 0], UP, sg.box(-1.2, y_-S['rise']+.012, 1.2, y_-.035), .01, bevel=0, uvs=1/.45, keep=lambda p, q: False)
    gz = S['z0']-S['n']*S['run']; K.slab('cobble', [0, top-.004, 0], [1, 0, 0], [0, 0, -1], sg.box(1.15, -gz-.02, 3.65, 21.6), .3, c=lin('#f2dcc0'), bevel=0, res=1., uvs=.5, keep=lambda p, q: False); K.slab('cobble', [0, 0, 0], [1, 0, 0], [0, 0, -1], sg.box(1.15, 14.95, 3.65, 15.62), .3, c=lin('#f2dcc0'), bevel=0, uvs=.5, keep=lambda p, q: False)
    ln = lambda a, b, h, col, items=(), **k: (lambda F: ([i(F) for i in items], F.done(**k), F)[-1])(Facade(K, a, b, (2.4, -18), h, col))
    ln((1.2, -14.95), (1.2, -21.5), 6.6, '#ead7b2', [lambda F: window(F, F.x(4.6), 2.9, .8, 1.1, 'round', col='#1d5c93', band=WHITE)], dado=(2.2, '#c98f63')); ln((3.6, -21.5), (3.6, -14.95), 6.2, '#dba07c', [lambda F: window(F, F.x(2.2), 3.0, .8, 1.1, 'horseshoe', col='#256a8c', band=CREAM)], dado=(2.2, '#8f4f36')); F = ln((1.2, -21.5), (3.6, -21.5), 6.0, WHITE, [lambda F: door(F, F.x(1.2), 1.15, 2.4, 'horseshoe', '#256a8c', band='#c9a36b', y=top)], cornice='#c9a36b'); lantern(K, [2.4, 4.4, -20.9], 1.1, chain=.5)
    for i, (x_, z_) in enumerate(((1.45, -17.0), (3.38, -16.4), (1.45, -18.6), (3.35, -18.2), (3.35, -20.2))): y_ = float(ground_y(np.array(x_), np.array(z_))); pot(K, [x_, y_, z_], .15, .26, ['#c4392f', '#e6b13a', '#2b5fa8'][i % 3]); plant(K, [x_, y_+.23, z_], 'herb', .95, 20); ob(x_, z_, .2)
    # ------------------------------------------------------------ skyline
    K.chunk = 'ver'; m = np.array([-3.6, 0, -23.5]); w = 1.9; mc = tint('#d9a677', .08, .0, 5)
    for a_ in range(4):
        R = roty(a_*np.pi/2); P = sg.box(-w, 4, w, 15); fr = sg.box(-w+.35, 6.5, w-.35, 13.6); ar = so.unary_union([arch('pointed', .62, 1.5, x_, y_) for y_ in (7.2, 9.4) for x_ in (-.95, 0, .95)]+[arch('horseshoe', 1.0, 1.7, 0, 11.6)]); K.slab('plaster', m+R@np.array([0, 0, w]), R[:, 0], UP, P.difference(ar), .22, c=mc, bevel=.04, uvs=1/3.2, dens=.45, keep=lambda p, q: abs(p[0]) < w-.01 or abs(q[0]) < w-.01); K.slab('plaster', m+R@np.array([0, 0, w-.2]), R[:, 0], UP, sg.box(-w, 5, w, 14), .02, c=lin('#a8714c'), bevel=0, dens=.3, keep=lambda p, q: False); K.slab('zellige', m+R@np.array([0, 0, w+.03]), R[:, 0], UP, sg.box(-w-.03, 14.0, w+.03, 14.7), .04, bevel=0, uvs=1/1.1, dens=.5)
        for i in range(5): K.box('plaster', m+R@np.array([-w+.2+.85*i, 15.25, w-.12]), (.42, .55, .26), R, mc, bevel=.03, uvs=1/3.2)
        K.slab('plaster', m+R@np.array([0, 0, .85]), R[:, 0], UP, sg.box(-.85, 15, .85, 18).difference(arch('horseshoe', .7, 1.5, 0, 15.7)), .1, c=mc, bevel=.02, uvs=1/3.2, dens=.45, keep=lambda p, q: abs(p[0]) < .84 or abs(q[0]) < .84); K.slab('zellige', m+R@np.array([0, 0, .88]), R[:, 0], UP, sg.box(-.88, 17.5, .88, 17.9), .03, bevel=0, uvs=1/.8, dens=.5)
    K.slab('plaster', m+UP*15, [1, 0, 0], [0, 0, -1], sg.box(-w, -w, w, w), .2, c=mc, bevel=0, dens=.3); K.lathe('glaze', m+UP*18, [(.95, 0), (.85, .10), (.62, .55), (.25, .95), (0, 1.1)], 16, lin('#1f6b4a')); [K.lathe('metal', m+UP*(19.0+.42*i), [(0, 0), (r_*.7, r_*.3), (r_, r_), (r_*.7, r_*1.7), (0, r_*2)], 12, BRASS) for i, r_ in enumerate((.20, .15, .10))]
    for x_, z_, w_, d_, h_, c_ in ((-14.5, -20, 7, 7, 7.6, '#e6c39a'), (9.5, -20.5, 8, 6, 8.3, '#efdcb8'), (-18.5, -8, 6, 12, 6.8, '#d9a07c'), (17, -10, 6, 14, 7.4, '#e2bd8f'), (-9, 8.5, 9, 6, 7.0, '#ead7b2'), (9, 7, 8, 9, 7.4, '#dba884'), (5.5, -26, 6, 5, 9.0, '#e9cfa3')): K.box('plaster', [x_, h_/2, z_], (w_, h_, d_), None, tint(c_, .08, 0), bevel=.05, lm=True, uvs=1/3.2, dens=.25, skip='d'); [K.box('glass', [x_+(w_/2-1.4)*sx, h_-1.6, z_+d_/2], (.7, 1.0, .06), None, lin('#1a2226'), bevel=.01) for sx in (-1, 0, 1)]; [K.box('glass', [x_+sg_*w_/2, h_-1.6, z_+q_], (.06, 1.0, .7), None, lin('#1a2226'), bevel=.01) for sg_ in (-1, 1) for q_ in (-d_/4, d_/4)]
    palm(K, [12.6, 4.5, -17.5], 6.5, (.6, .1), 15); palm(K, [-12.6, 3, 5.6], 6.8, (-.5, .3), 15); palm(K, [6.5, 3.5, 11.5], 6.2, (.3, .5), 15)
    goods(K, H)
    # massa van de huizen: alleen schaduw
    big = sg.box(-24, -30, 22, 15.8); hol = so.unary_union([OPEN.buffer(.42), CAFE.buffer(.3), SHOP.buffer(.3)]); q = big.difference(hol).difference(so.unary_union([sg.box(-4.6, 9.4, -1.8, 13.6), sg.box(1.9, 4.8, 4.9, 13.6)])); p_, f_ = tris(sg.polygon.orient(q)) if q.geom_type == 'Polygon' else tris(q); K.block(np.c_[p_[:, 0], np.full(len(p_), 4.35), p_[:, 1]], f_[:, ::-1])


def goods(K, H):
    """kleding, sloffen en hoedjes uit dezelfde patronen als die van Marco."""
    import wares; W = wares.load(); r = K.r; pal = ['#e9dcc0', '#24509a', '#7a2f45', '#2f7d72', '#c9862f', '#efe9dc', '#5d3b26', '#8f9aa5', '#1f3f35', '#b8483a', '#d9c39a', '#3b3f58']; put = lambda n, t, a, k=1., col=None, tl=0: K.put(W[n], (roty(a)@rotz(tl), np.asarray(t, float), k), None if col is None else lin(col))
    for g in K.goods:
        K.chunk = 'soek' if not isinstance(g[0], str) else 'winkel' if g[1][0] > 7.3 else 'plein'
        if g[0] == 'rail':
            _, q, a, k = g; ax = roty(a)@np.array([0, 0, 1.]); n = 12; ln = 2.0 if a else 1.0; n = 15 if a else 6
            for s_ in (-1, 1): K.tube('metal', [q+ax*s_*(ln/2+.06), q+ax*s_*(ln/2+.06)+UP*1.78], .015, 7, IRON); K.tube('metal', [q+ax*s_*(ln/2+.06)-roty(a)@np.array([.24, 0, 0])+UP*.01, q+ax*s_*(ln/2+.06)+roty(a)@np.array([.24, 0, 0])+UP*.01], .014, 6, IRON)
            K.tube('metal', [q-ax*(ln/2+.08)+UP*1.77, q+ax*(ln/2+.08)+UP*1.77], .013, 7, IRON)
            for i in range(n):
                t = q+ax*((i+.5)/n-.5)*ln; kind = 'djel' if (i*7+int(k)) % 5 < 3 or not a else ('jas' if (i*3+int(k)) % 4 == 1 else 'shirt'); c_ = pal[(i*5+int(k)*3) % 12] if kind != 'jas' else ['#5a3018', '#1d1a1a', '#7a4a2a'][i % 3]; put(kind, t+UP*(1.70-W[kind]['top']), a+r.normal()*.05, 1, c_); K.tube('metal', [t+UP*1.70, t+UP*1.755, t+UP*1.785+roty(a)@np.array([.018, 0, 0]), t+UP*1.79], .0035, 4, IRON)
        elif g[0] == 'fez': put('fez', g[1]+UP*.0, 0, 1, ['#8c1523', '#8c1523', '#1f3f35', '#8c1523', '#24304f'][g[3] % 5])
        elif g[0] == 'pop':
            q = g[1]; K.lathe('metal', q, [(.17, 0), (.17, .012), (.02, .03), (.016, .8)], 16, IRON); K.lathe('cloth', q+UP*.78, [(.001, 0), (.10, .01), (.155, .06), (.150, .16), (.135, .26), (.150, .40), (.165, .52), (.12, .62), (.06, .66), (.055, .73), (.05, .75), (0, .76)], 18, lin('#c9b08a'), squash=np.array([1.12, 1, .78]), uvs=4); put('shirt', q+UP*(1.47-W['shirt']['top']), g[2], 1, '#b3141f', 0); K.p[-1]['v'] = q*[1, 0, 1]+(K.p[-1]['v']-q*[1, 0, 1])*1.0
        elif g[0] == 'slof':
            for y_ in (.0, .42, .84): K.box('wood', g[1]+UP*(y_+.40), (.5, .025, .9), None, WOODD, uvs=1/1.6); [put('slof', g[1]+UP*(y_+.415)+np.array([-.02, 0, -.33+.17*j]), -np.pi/2, 1, pal[(j*3+int(y_*9)) % 12]) for j in range(5)]
            [K.box('wood', g[1]+np.array([sx*.24, .65, sz*.44]), (.035, 1.3, .035), None, WOODD) for sx in (-1, 1) for sz in (-1, 1)]
        else:      # rek met sloffen aan de muur
            F, x0, y0, nr, nc = g; cs = ['#e8b52a', '#b3262e', '#f0e6d0', '#1f5fa8', '#2f7a56', '#d9762f', '#7a2f5a', '#1d1a1a', '#e07a9a', '#1c7f8f']; a = np.arctan2(F.N[0], F.N[2])
            for r_ in range(nr):
                for c_ in range(nc): put('slof', F.p(x0-.75+1.5*c_/(nc-1), y0+.36*r_+.035, .10), a+r.normal()*.04, 1, cs[(c_*3+r_*4+(c_*r_) % 3) % 10])


def room(K, box, h, col, floor, dado=None, inside=None, beams=False, open_='', holes=None):
    """binnenruimte met plafond en vloer."""
    x0, z0, x1, z1 = box.bounds
    for s_, a, b in (('s', (x0, z1), (x1, z1)), ('n', (x0, z0), (x1, z0)), ('w', (x0, z0), (x0, z1)), ('e', (x1, z0), (x1, z1))):
        F = Facade(K, a, b, inside, h, col, th=.03)
        if s_ in open_ and holes: [F.hole(o, F.x(abs(z_-z0))) for _, o, z_ in holes[s_]]
        elif s_ in open_: [F.hole(arch('horseshoe', 1.75, 3.05, 0, 0, 26), F.x(abs(z_-z0))) for z_ in (-11.6, -13.8)]
        F.k = dict(bevel=0, noise=.012); d = dado if dado and ':' in dado[1] else None; F.done(dado=(d[0], d[1].split(':')[1]) if d else None)
        if dado and not d:
            P = sg.box(0, 0, F.L, dado[0]); [P := P.difference(c) for c in F.cut]; K.slab(dado[1], F.p(0, 0, .02), F.U, UP, P, .02, bevel=0, uvs=1/.6, keep=lambda p, q: False)
    c = np.array([(x0+x1)/2, 0, (z0+z1)/2]); w, d_ = x1-x0, z1-z0; K.slab(floor, c+UP*.006, [1, 0, 0], [0, 0, -1], sg.box(-w/2-.5, -d_/2, w/2+.02, d_/2) if 'w' in open_ else sg.box(-w/2, -d_/2, w/2+.5, d_/2), .02, c=(.74, .71, .66), bevel=0, uvs=1/1.2, keep=lambda p, q: False); K.slab('wood', c+UP*h, [1, 0, 0], [0, 0, 1], sg.box(-w/2, -d_/2, w/2, d_/2), .02, c=WOODD*.9, bevel=0, uvs=1/1.6, keep=lambda p, q: False)
    if beams: [K.box('wood', [x0+.4+i*(w-.8)/6, h-.10, c[2]], (.13, .18, d_), None, WOODD*.75, bevel=.012, uvs=1/1.6) for i in range(7)]


def sail(K, P, col):
    P = np.array(P, float); X = lambda u, v: ((P[0]*(1-u)[:, None]+P[1]*u[:, None])*(1-v)[:, None]+(P[3]*(1-u)[:, None]+P[2]*u[:, None])*v[:, None])-UP*(.45*np.sin(np.pi*u)*np.sin(np.pi*v))[:, None]; K.sheet('doek', X, 14, 14, (0, 0, 9, 9), lin(col), two=True)


def sign(K, F, x, y, w, h, row, z=.07, two=False): v0 = 1-(row+1)/8.; K.sheet('sign', lambda u, v: np.stack([F.p(x+(a-.5)*w, y+(b-.5)*h, z) for a, b in zip(u, v)]), 2, 2, (0, v0, 1, v0+1/8.)); K.box('wood', F.p(x, y, z-.022), (w+.04, h+.04, .035), F.R, WOODD, bevel=.006, uvs=1/1.6)
