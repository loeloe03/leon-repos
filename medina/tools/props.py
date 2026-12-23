"""Spullen voor de medina: deuren, ramen, luifels, koopwaar, planten."""
import numpy as np
import shapely.geometry as sg, shapely.affinity as sa
from kit import *
CREAM, OCHRE, TERRA, WHITE = '#efe3cd', '#dcb582', '#c98a63', '#f2eee4'
BRASS, IRON, WOODD, WOODL = lin('#c08a3a'), lin('#2b2723'), lin('#8a6240'), lin('#d8b48a')
SPICE = ['#d9761a', '#e2a91c', '#a3231b', '#7a8a2f', '#6b3d20', '#c4492a', '#e8c65a', '#8f5a2a', '#b88a3a']


def tint(col, k=.06, dirt=.35, seed=1, y0=0, streak=.10):
    c = lin(col)
    def f(v):
        n = fbm(v, .9, 4, seed); y = v[:, 1]-y0; d = dirt*smooth(.75, .0, y+.22*vnoise(v, 1.6, seed+5)); st = streak*smooth(.5, 1.6, vnoise(v*[3.2, .28, 3.2], 1., seed+9)); return np.clip(c*(1+k*n)[:, None]*(1-d[:, None]*[.55, .68, .85])*(1-st[:, None]*[.7, .85, 1.]), 0, 1)
    return f


class Facade:
    """gevel van a naar b; inside = punt in de open ruimte."""
    def __init__(s, K, a, b, inside, y1, col, y0=0, th=.45, mat='plaster', **k):
        a, b = np.asarray(a, float), np.asarray(b, float); d = b-a; L = s.L = np.linalg.norm(d); U = np.array([d[0]/L, 0, d[1]/L]); N = np.cross(U, UP); s.fl = N[[0, 2]] @ (np.asarray(inside, float)-(a+b)/2) < 0
        if s.fl: U, N = -U, -N; a = b
        s.K, s.o, s.U, s.N, s.y0, s.y1, s.col, s.th, s.mat, s.k, s.cut = K, np.array([a[0], 0, a[1]]), U, N, y0, y1, col, th, mat, k, []; s.R = np.stack([U, UP, N], 1); s.post = []
    def x(s, t): return s.L-t if s.fl else t
    def p(s, x, y, z=0): return s.o+s.U*x+UP*y+s.N*z
    def T(s, x, y, z=0, a=0): return s.R@roty(a), s.p(x, y, z)
    def hole(s, poly, x): s.cut.append(sa.translate(poly, x, 0)); return s
    def done(s, dado=None, cornice=None, edge='', tops=True):
        K = s.K; P = sg.box(0, s.y0, s.L, s.y1)
        for c in s.cut: P = P.difference(c)
        e = 1e-4; L = s.L; keep = lambda p, q: not ((abs(p[1]-s.y0) < e and abs(q[1]-s.y0) < e) or ('l' not in edge and abs(p[0]) < e and abs(q[0]) < e) or ('r' not in edge and abs(p[0]-L) < e and abs(q[0]-L) < e)); uo = K.r.uniform(0, 9, 2); kw = dict(keep=keep, bevel=.022, res=1.1, noise=.028, uvo=uo, uvs=1/3.2 if s.mat == 'plaster' else 1/3.); kw.update(s.k)
        K.slab(s.mat, s.o, s.U, UP, P, s.th, c=tint(s.col, seed=int(uo[0]*100)) if isinstance(s.col, str) else s.col, **kw)
        if dado:       # sokkel in een andere kleur
            h, col = dado[:2]; q = P.intersection(sg.box(0, s.y0, L, s.y0+h)); K.slab(s.mat, s.o+s.N*.016, s.U, UP, q, .05, c=tint(col, dirt=.45, seed=int(uo[1]*100)), **{**kw, 'bevel': .012, 'noise': .028})
        if cornice: K.slab('plaster', s.o+s.N*.07, s.U, UP, sg.box(0, s.y1-.26, L, s.y1+.02), .10, c=tint(cornice, dirt=0), bevel=.03, uvs=1/3.2, keep=lambda p, q: not (abs(p[0]-q[0]) < e))
        return s


def planks(K, R, o, w, h, col, th=.05, uvs=1/1.6, shape=None, dens=1.):
    poly = shape if shape is not None else sg.box(-w/2, 0, w/2, h); K.slab('wood', o, R[:, 0], R[:, 1], poly, th, c=col if callable(col) else np.asarray(col), bevel=.006, uvs=uvs, uvo=K.r.uniform(0, 5, 2), dens=dens, back=False)


def studs(K, R, o, xs, ys, r=.018, col=BRASS):
    p = [(r, 0), (r*.92, r*.35), (r*.5, r*.8), (0, r*.95)]
    for x in xs:
        for y in ys: K.lathe('metal', o+R@np.array([x, y, 0]), p, 7, col, R=R@rotx(np.pi/2))


def door(F, x, w=1.15, h=2.35, kind='horseshoe', col='#2f6f8f', band=None, y=0, double=False, stud=True, frame=.16, step=True, deep=.20, zel=False, leaf=None):
    """deur met omlijsting, planken, spijkers en klopper."""
    K, R = F.K, F.R; o = arch(kind, w, h, 0, y); F.hole(o, x); base = F.p(x, 0, -deep); c = lin(col); dc = lambda v: np.clip(c*(1+.10*fbm(v, 5, 3, 3))[:, None], 0, 1); inner = o.buffer(.03); ch = K.chunk
    if leaf: K.chunk = leaf
    planks(K, R, base, w, h, dc, shape=inner.intersection(sg.box(-w, y, w, y+h+.1)), th=.06)
    fr = inner.intersection(sg.box(-w, y, w, y+h+.1)); bd = fr.difference(fr.buffer(-.085)); K.slab('wood', base+F.N*.022, R[:, 0], R[:, 1], bd, .03, c=dc, bevel=.007, uvs=1/1.6)
    for yy in ([y+.62, y+h*.56] if h > 1.6 else [y+h*.5]): K.slab('wood', base+F.N*.022, R[:, 0], R[:, 1], sg.box(-w/2+.06, yy, w/2-.06, yy+.10), .03, c=dc, bevel=.007, uvs=1/1.6)
    if double: K.slab('wood', base+F.N*.03, R[:, 0], R[:, 1], sg.box(-.035, y+.01, .035, y+h*.985), .04, c=dc, bevel=.007, uvs=1/1.6)
    b2 = base+F.N*.022
    if stud:
        xs = np.linspace(-w/2+.17, w/2-.17, 6 if w > 1.3 else 4); studs(K, R, b2-F.N*.02, xs, [y+.25, y+.45, y+h*.56-.18, y+h*.56+.28]); 
    for sx in ((-.12, .12) if double else (w/2-.20,)):    # klopper
        q = b2+R@np.array([sx, y+h*.50, .0]); K.lathe('metal', q, [(.035, 0), (.034, .008), (.015, .014), (0, .015)], 10, BRASS, R=R@rotx(np.pi/2)); a = np.linspace(0, 2*np.pi, 13); K.tube('metal', q+np.stack([np.sin(a)*.045, -.045-np.cos(a)*.045+.0, .016+0*a], 1)@R.T, .008, 6, BRASS)
    K.chunk = ch
    if band:      # geschilderde band rond de boog
        o2 = o.buffer(frame, join_style=2 if kind == 'rect' else 1).intersection(sg.box(-9, y, 9, 99)).difference(o.buffer(.012)); K.slab('zellige' if zel else 'plaster', F.p(x, 0, .035 if zel else .022), F.U, UP, o2, .06, c=(1, 1, 1) if zel else tint(band, dirt=.2), bevel=.008, uvs=1/.55 if zel else 1/3.2)
        if zel: K.slab('plaster', F.p(x, 0, .05), F.U, UP, o.buffer(frame+.05).intersection(sg.box(-9, y, 9, 99)).difference(o.buffer(frame-.004)), .08, c=tint(band, dirt=.2), bevel=.012, uvs=1/3.2)
    if step: K.box('rough', F.p(x, y+.0, .10), (w+.35, .12, .52), F.R, tint('#e8d6b8', dirt=.1), bevel=.02, lm=True, uvs=1/2, skip='u')


def window(F, x, y, w=.8, h=1.1, kind='rect', grill=True, col='#1d5c93', shutters=False, band=None, sill=True, deep=.14):
    K, R = F.K, F.R; o = arch(kind, w, h, 0, y); F.hole(o, x); K.slab('glass', F.p(x, 0, -deep), F.U, UP, o.buffer(.02), .03, c=lin('#1a2226'), bevel=0); c = lin(col)
    fr = o.difference(o.buffer(-.05)); K.slab('wood', F.p(x, 0, -deep+.03), F.U, UP, fr, .04, c=c, bevel=.006, uvs=1/1.6); K.slab('wood', F.p(x, 0, -deep+.03), F.U, UP, sg.box(-.02, y+.03, .02, y+h*.97), .04, c=c, bevel=.005, uvs=1/1.6)
    if grill:
        n = max(int(w/.13), 3)
        for i in range(n+1): xx = -w/2+.03+(w-.06)*i/n; K.tube('metal', F.p(x+xx, 0, .035)+np.outer([y-.03, y+h*(1 if kind == 'rect' else .82)], UP), .008, 5, IRON)
        for yy in (y+.05, y+h*.5, y+h*(.95 if kind == 'rect' else .78)): K.tube('metal', np.array([F.p(x-w/2-.03, yy, .035), F.p(x+w/2+.03, yy, .035)]), .009, 5, IRON)
        for i in range(n):     # krullen
            cx = -w/2+.03+(w-.06)*(i+.5)/n; a = np.linspace(0, 2*np.pi, 11); rr = (w-.06)/n*.42; K.tube('metal', np.stack([F.p(x+cx+np.cos(t)*rr, y+h*.72+np.sin(t)*rr, .035) for t in a]), .006, 4, IRON, cap=False)
    if shutters:
        for sd in (-1, 1): Rm = F.R@roty(sd*.35); planks(K, Rm, F.p(x+sd*(w/2+.02+w*.24), y, .05), w*.48, h, c, th=.035); [K.slab('wood', F.p(x+sd*(w/2+.02+w*.24), y, .05)+Rm[:, 2]*.02, Rm[:, 0], UP, sg.box(-w*.21, yy, w*.21, yy+.07), .02, c=c, bevel=.005, uvs=1/1.6) for yy in (h*.12, h*.8)]
    if band: K.slab('plaster', F.p(x, 0, .02), F.U, UP, o.buffer(.10, join_style=2 if kind == 'rect' else 1).difference(o.buffer(.01)), .05, c=tint(band, dirt=0), bevel=.008, uvs=1/3.2)
    if sill: K.box('plaster', F.p(x, y-.05, .05), (w+.22, .07, .22), F.R, tint('#efe6d6', dirt=0), bevel=.015, lm=True, uvs=1/3.2)


def tileroof(F, x0, x1, y, d=.55, col='#1f6b4a'):
    """afdakje met groen geglazuurde pannen."""
    K = F.K; n = int((x1-x0)/.13); ang = .5
    for i in range(n+1):
        x = x0+(x1-x0)*i/n; a = np.linspace(0, np.pi, 6); path = [(0, 0), (d*.52, -d*.52*np.tan(ang)), (d, -d*np.tan(ang))]; r = .062; V = np.concatenate([[F.p(x+np.cos(t)*r, y+py+np.sin(t)*r*.9, pz) for t in a] for pz, py in path]); I = np.arange(18).reshape(3, 6); q = np.stack([I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]], -1).reshape(-1, 4)[:, ::-1]; c = lin(col)*K.r.uniform(.7, 1.35); K.add('glaze', V, q, None, c, crease=60); K.add('glaze', np.concatenate([V[12:], [F.p(x, y-d*np.tan(ang), d)]]), [[6, k, k+1] for k in range(5)], None, c*.35)
    K.slab('glaze', F.p((x0+x1)/2, y, 0), F.U, nz(np.array(UP*-np.tan(ang)+F.N))*-1, sg.box((x0-x1)/2, -d/np.cos(ang), (x1-x0)/2, 0), .04, c=lin(col)*.5, bevel=0, back=True)
    for i in range(int((x1-x0)/.55)+1): xx = x0+.08+(x1-x0-.16)*i/max(int((x1-x0)/.55), 1); K.box('wood', F.p(xx, y-.10-d*.25, d*.42), (.07, .09, d*.9), F.R@rotx(ang), WOODD, bevel=.008)


def awning(F, x, y, w, d=1.3, drop=.45, uv=(.5, .75, 0, .5), col=(1, 1, 1), poles=True):
    """doek op stokken, hangt licht door."""
    K = F.K; X = lambda u, v: np.stack([F.p(x+(uu-.5)*w, y-drop*vv-.10*np.sin(np.pi*uu)*np.sin(np.pi*min(vv, 1))*1.0+.012*np.sin(uu*w*9), d*vv) for uu, vv in zip(u, v)]); K.sheet('rugs', X, 12, 7, (uv[0], uv[2], uv[1], uv[3]), col, two=True)
    val = lambda u, v: np.stack([F.p(x+(uu-.5)*w, y-drop-.012*np.sin(uu*w*9)*-1-vv*(.16+.05*np.abs(np.sin(uu*w*7))), d+.01+.012*np.sin(uu*w*14)) for uu, vv in zip(u, v)]); K.sheet('rugs', val, 24, 2, (uv[0], uv[2]+.02, uv[1], uv[2]+.10), col, two=True)
    if poles:
        for sx in (-1, 1): K.tube('wood', np.array([F.p(x+sx*w*.48, y-.02, .02), F.p(x+sx*w*.48, y-drop-.01, d)]), .018, 6, WOODD); K.tube('metal', np.array([F.p(x+sx*w*.48, y-drop-.42, .03), F.p(x+sx*w*.48, y-drop-.02, d*.92)]), .009, 5, IRON)
        K.tube('wood', np.array([F.p(x-w/2, y-drop, d), F.p(x+w/2, y-drop, d)]), .017, 6, WOODD)


def lantern(K, p, s=1., glow='#ffb45a', chain=.5, col=BRASS, facets=8, wall=None):
    """opengewerkte messing lantaarn met gekleurd glas."""
    p = np.asarray(p, float); prof = [(.012, -.23), (.03, -.215), (.035, -.20), (.075, -.18), (.115, -.12)]; top = [(.115, .10), (.13, .105), (.125, .12), (.085, .175), (.045, .225), (.03, .235), (.032, .25), (.012, .27)]; K.lathe('metal', p, [(a*s, b*s) for a, b in prof], facets, col, crease=25); K.lathe('metal', p, [(a*s, b*s) for a, b in top], facets, col, crease=25); K.lathe('glow', p, [(.108*s, -.12*s), (.118*s, -.01*s), (.108*s, .10*s)], facets, lin(glow), crease=25)
    for i in range(facets): a = i/facets*2*np.pi; d = np.array([np.sin(a), 0, np.cos(a)]); K.tube('metal', p+np.array([d*.115*s-UP*.12*s, d*.125*s-UP*.01*s, d*.115*s+UP*.10*s]), .0065*s, 4, col, cap=False)
    for yy in (-.055, .04): K.lathe('metal', p, [(.118*s, (yy-.006)*s), (.126*s, yy*s), (.118*s, (yy+.006)*s)], facets, col, crease=25)
    if chain: K.tube('metal', np.array([p+UP*.27*s, p+UP*(.27*s+chain)]), .006, 4, IRON)
    K.lights.append((p, lin(glow), s))


def rug_wall(F, x, y, w, h, idx, z=.05):
    K = F.K; i, j = idx % 4, idx//4; bx = (i*.25+.004, 1-(j+1)*.5+.004, i*.25+.246, 1-j*.5-.004); ph = K.r.uniform(0, 6); K.sheet('rugs', lambda u, v: np.stack([F.p(x+(uu-.5)*w, y-h*(1-vv), z+.018*np.sin(uu*9+ph)*(1-vv)+.012*np.sin(uu*17+ph*2)*(1-vv)**2) for uu, vv in zip(u, v)]), 14, 8, bx); K.tube('wood', np.array([F.p(x-w/2-.05, y+.01, z), F.p(x+w/2+.05, y+.01, z)]), .014, 6, WOODD)


def rug_roll(K, p, ax, r, idx):
    i, j = idx % 4, idx//4; bx = (i*.25+.03, 1-(j+1)*.5+.02, i*.25+.22, 1-j*.5-.02); ax = np.asarray(ax, float); T = nz(ax); A = nz(np.cross(T, [.2, .1, 1])); B = np.cross(T, A); X = lambda u, v: p+v[:, None]*ax+r*(1-.10*np.clip(u-.92, 0, 1)*12*.1)[:, None]*(np.cos(u*6.283)[:, None]*A+np.sin(u*6.283)[:, None]*B); K.sheet('rugs', X, 19, 5, bx, flip=False); t = np.linspace(0, 9.4, 40); K.tube('cloth', p+ax+np.outer(np.cos(t)*r*(1-t/11), A)+np.outer(np.sin(t)*r*(1-t/11), B), .008, 4, lin('#d9c7a0')); K.lathe('cloth', p+ax*.992, [(r*.98, 0), (0, .001)], 14, lin('#6b4a3a'), R=np.stack([A, T, np.cross(A, T)], 1))


def rug_floor(K, c, w, h, idx, rot=0, y=.026, lift=0):
    i, j = idx % 4, idx//4; bx = (i*.25+.004, 1-(j+1)*.5+.004, i*.25+.246, 1-j*.5-.004); R = roty(rot); ph = K.r.uniform(0, 6); K.sheet('rugs', lambda u, v: np.asarray(c)+np.stack([(u-.5)*w, y+.004*np.sin(u*11+ph)+.004*np.sin(v*13+ph)+lift, (v-.5)*h], 1)@R.T, 9, 14, bx, lm=(w, h), flip=True)


def cone(K, p, r, h, col, sack=True):
    p = np.asarray(p, float); c = lin(col); pr = [(r, 0), (r*.93, h*.16), (r*.62, h*.52), (r*.28, h*.84), (r*.06, h*.99), (0, h)]; K.lathe('plain', p, pr, 16, c)
    if sack: s = lin('#b9966a'); K.lathe('cloth', p-UP*.26, [(r*.86, 0), (r*1.04, .05), (r*1.07, .16), (r*1.10, .25), (r*1.17, .285), (r*1.16, .305), (r*1.02, .295), (r*.98, .262)], 16, s, uvs=3)


def jar(K, p, h=.6, r=.2, col='#b9683f', kind=0, glaze=False, band=None):
    P = [[(.45, 0), (.62, .05), (.95, .35), (1, .52), (.82, .74), (.45, .87), (.42, .92), (.56, 1), (.50, 1), (.36, .93), (.34, .86)], [(.40, 0), (.46, .03), (.72, .20), (1, .48), (.98, .62), (.62, .82), (.34, .90), (.30, .95), (.42, 1), (.37, 1), (.25, .95)], [(.55, 0), (.60, .04), (.85, .5), (1, .94), (1.04, 1), (.95, 1), (.80, .6), (.55, .2), (0, .16)]][kind]
    cc = [lin(band) if band and .42 < y < .66 else lin(col) for _, y in P]; K.lathe('glaze' if glaze else 'clay', p, [(a*r, y*h) for a, y in P], 18, cols=np.array(cc), crease=50)


def tagine(K, p, s=1., col='#b5522f', band='#e9d9b0'):
    K.lathe('glaze', p, [(.10*s, 0), (.145*s, .02*s), (.165*s, .055*s), (.168*s, .07*s), (.150*s, .072*s)], 18, lin(col)); q = [(.150*s, .072*s), (.140*s, .085*s), (.085*s, .15*s), (.045*s, .21*s), (.024*s, .245*s), (.036*s, .265*s), (.030*s, .285*s), (0, .29*s)]; K.lathe('glaze', p, q, 18, cols=np.array([lin(col), lin(col), lin(band), lin(band), lin(col), lin(col), lin(col), lin(col)]))


def plate(K, p, r, col, ring, R=None):
    prof = [(0, 0), (.6, .0), (1.0, .05), (1, .06), (.95, .057), (.94, .056), (.80, .038), (.78, .036), (.62, .020), (.60, .019), (.42, .012), (.40, .012), (.20, .012), (.18, .012), (0, .012)]; a_, b_ = lin(col), lin(ring); cs = [b_, b_, b_, b_, b_, a_, a_, b_, b_, a_, a_, b_, b_, a_, a_]; K.lathe('glaze', p, [(a*r, y*r*2.2) for a, y in prof], 20, cols=np.array(cs), R=R, crease=50)


def shelf(K, R, o, w, ys, d=.28, col=WOODD, sides=True):
    for y in ys: K.box('wood', o+R@np.array([0, y, d/2]), (w, .035, d), R, col, bevel=.006, uvs=1/1.6)
    if sides: [K.box('wood', o+R@np.array([sx*(w/2-.02), (max(ys)+min(ys))/2, d/2]), (.04, max(ys)-min(ys)+.3, d), R, col, bevel=.006, uvs=1/1.6) for sx in (-1, 1)]


def crate(K, p, size=(.55, .28, .38), rot=0, col=WOODL):
    w, h, d = size; R = roty(rot); p = np.asarray(p, float)
    for sg_ in (-1, 1):
        for k in range(3): yy = .05+k*(h-.09)/2; K.box('wood', p+R@np.array([0, yy, sg_*(d/2)]), (w, .075, .014), R, col, bevel=.003, uvs=1/1.2); K.box('wood', p+R@np.array([sg_*(w/2), yy, 0]), (.014, .075, d), R, col, bevel=.003, uvs=1/1.2)
        for s2 in (-1, 1): K.box('wood', p+R@np.array([sg_*(w/2-.02), h/2, s2*(d/2-.02)]), (.035, h, .035), R, col*.85, bevel=.004)
    K.box('wood', p+UP*.02, (w-.02, .015, d-.02), R, col*.7, bevel=0)


def balls(K, P, r, col, jit=.10):
    a = np.linspace(0, np.pi, 7); pr = [(max(np.sin(t), 0)*r, -np.cos(t)*r) for t in a]
    for p in P: K.lathe('plain', p, pr, 9, lin(col)*K.r.uniform(1-jit, 1+jit))


def pouf(K, p, r=.26, h=.30, c1='#a8552c', c2='#e6d3ae'):
    p = np.asarray(p, float); a = np.linspace(0, 1, 9); prof = [(r*(1-abs(2*t-1)**3.2*.42)*1.0, h*t) for t in a]+[(r*.3, h*1.01), (0, h*1.0)]; prof = [(0, 0)]+prof; n = 12; an = np.linspace(0, 2*np.pi, 48, endpoint=False); q = len(prof); V = np.concatenate([np.stack([np.sin(an)*pr*(1-.05*np.abs(np.cos(an*n/2))**8), 0*an+y, np.cos(an)*pr*(1-.05*np.abs(np.cos(an*n/2))**8)], 1) for pr, y in prof])+p; I = np.arange(q*48).reshape(q, 48); J = np.roll(I, -1, 1); F = np.stack([I[:-1], J[:-1], J[1:], I[1:]], -1).reshape(-1, 4); C = np.where(((np.tile(np.arange(48), q)//4) % 2 == 0)[:, None], lin(c1), lin(c2)); star = np.repeat([k >= q-3 for k in range(q)], 48); C[star] = lin(c2); K.add('leather', V, F, None, C, crease=60)


def table(K, p, r=.38, h=.52, col=BRASS, legs=lin('#5b3b22')):
    p = np.asarray(p, float); K.lathe('metal', p+UP*h, [(r*.98, -.012), (r, 0), (r*1.0, .022), (r*.96, .024), (r*.94, .008), (r*.5, .010), (0, .012)], 28, col)
    for i in range(6): a = i/6*2*np.pi; d = np.array([np.sin(a), 0, np.cos(a)]); e = np.array([np.sin(a+2.2), 0, np.cos(a+2.2)]); K.tube('wood', np.array([p+d*r*.72, p+e*r*.72+UP*(h-.01)]), .015, 6, legs)


def stool(K, p, h=.45, col='#2f6f8f', rot=0):
    R = roty(rot); p = np.asarray(p, float); c = lin(col); K.box('wood', p+UP*h, (.36, .035, .36), R, c, bevel=.012)
    for sx in (-1, 1):
        for sz in (-1, 1): K.tube('wood', np.array([p+R@np.array([sx*.16, 0, sz*.16]), p+R@np.array([sx*.13, h, sz*.13])]), .017, 6, c)
    for y in (.16,): [K.tube('wood', np.array([p+R@np.array([a*.15, y, b*.15]), p+R@np.array([c_*.15, y, d*.15])]), .010, 5, c) for a, b, c_, d in ((-1, -1, 1, -1), (-1, 1, 1, 1), (-1, -1, -1, 1), (1, -1, 1, 1))]


def teapot(K, p, s=1., col=lin('#c9c6bd')):
    p = np.asarray(p, float); K.lathe('metal', p, [(a*s, b*s) for a, b in [(.045, 0), (.05, .008), (.068, .04), (.072, .07), (.055, .105), (.032, .122), (.036, .13), (.03, .15), (.012, .175), (.014, .19), (.006, .205), (0, .207)]], 18, col); t = np.linspace(0, 1, 7); K.tube('metal', p+np.stack([.062*s+.075*s*t, .05*s+.085*s*t**1.3, 0*t], 1), np.linspace(.016, .008, 7)*s, 7, col); a = np.linspace(-1.2, 1.35, 9); K.tube('metal', p+np.stack([-.062*s-.045*s*np.cos(a), .08*s+.045*s*np.sin(a), 0*a], 1), .0065*s, 6, col)


def glass(K, p, s=1., tea=True): K.lathe('glaze', p, [(.022*s, 0), (.024*s, .004), (.027*s, .07*s), (.0275*s, .078*s), (.025*s, .074*s), (.024*s, .06*s), (0, .06*s)], 10, cols=np.array([lin(c) for c in ['#c98a2a']*5+(['#a9651a']*2 if tea else ['#ddd']*2)]))


def pot(K, p, r=.2, h=.34, col='#b9683f'):
    p = np.asarray(p, float); K.lathe('clay', p, [(r*.66, 0), (r*.70, .01), (r*.93, h*.82), (r*1.06, h*.84), (r*1.08, h), (r*.95, h), (r*.90, h*.88)], 18, lin(col)); K.lathe('plain', p, [(r*.92, h*.88), (0, h*.90)], 12, lin('#3b2a1c'))


LEAF = dict(boug=(.0, .5, .5, 1.), olive=(.5, .5, 1., 1.), palm=(0, 0, .5, .5), herb=(.5, .0, 1., .5))
def plant(K, p, kind='herb', s=1., n=26):
    p = np.asarray(p, float); d = nz(K.r.normal(size=(n, 3))*[1, .7, 1]+[0, .55, 0]); r = K.r.uniform(.25, 1, n)**.6*.30*s; P = p+d*r[:, None]*[1, 1.25, 1]+UP*.10*s; K.cards('leaves', P, d, K.r.uniform(.26, .42, n)*s, LEAF[kind], col=np.repeat(K.r.uniform(.75, 1.2, (n, 1)), 3, 1))


def bush(K, pts, kind, size=.45, n=6, spread=.22, nrm=None, col=1.):
    """bladerdek langs een reeks punten."""
    P = np.repeat(np.asarray(pts, float), n, 0)+K.r.normal(size=(len(pts)*n, 3))*spread; D = nz(K.r.normal(size=P.shape)*.8+(np.array([0, .5, 0]) if nrm is None else np.asarray(nrm)*1.2)); K.cards('leaves', P, D, K.r.uniform(.6, 1.2, len(P))*size, LEAF[kind], col=K.r.uniform(.7, 1.2, (len(P), 1))*np.broadcast_to(col, 3), nup=None if nrm is None else np.asarray(nrm)*.8+UP*.4)


def palm(K, p, h=5.5, lean=(.5, .2), n=17, L=2.1):
    p = np.asarray(p, float); t = np.linspace(0, 1, 22); path = p+np.stack([lean[0]*t**2, h*t, lean[1]*t**2], 1); K.tube('bark', path, (.17-.05*t)*(1+.10*(np.arange(22) % 2))*np.where(t < .06, 1.35, 1), 11, lin('#9a7a58'), uvs=1.2); top = path[-1]; K.lathe('bark', top-UP*.25, [(.12, 0), (.22, .16), (.20, .34), (.08, .46), (0, .48)], 10, lin('#7d5a36'))
    for k in range(n+7):
        dead = k >= n; a = k*2.399; el = np.interp(k, [0, n], [1.15, -.10]) if not dead else -1.05-.25*K.r.random(); l = L*K.r.uniform(.85, 1.08)*(.55 if dead else 1); d = np.array([np.sin(a), 0, np.cos(a)]); u = np.linspace(0, 1, 8); bend = .95 if not dead else .2; ang = el-bend*u**1.25*1.35; q = np.c_[np.cumsum(np.r_[0, np.cos(ang[:-1])]), np.cumsum(np.r_[0, np.sin(ang[:-1])])]*l/7; C = top+UP*.12+q[:, :1]*d+q[:, 1:]*UP; sd = np.cross(d, UP); T = nz(np.gradient(C, axis=0)); up = nz(np.cross(sd, T)); w = .30*np.sin(np.pi*np.clip(u*.93+.05, 0, 1))**.6*(.6 if dead else 1); col = lin('#b79a63')*2.2 if dead else np.ones(3)*K.r.uniform(.8, 1.15)
        for sgn in (-1, 1):     # twee helften in v-vorm
            V = np.stack([C, C+sd*sgn*w[:, None]*.88+up*w[:, None]*.42], 1).reshape(-1, 3); I = np.arange(16).reshape(8, 2); F = np.stack([I[:-1, 0], I[:-1, 1], I[1:, 1], I[1:, 0]], -1); uv = np.stack([np.tile([.25, .25+sgn*.215], 8), np.repeat(.015+.47*u, 2)], 1); K.add('leaves', V, F, uv, col, n=np.repeat(nz(up*.7+UP*.5), 2, 0))
        K.tube('bark', C[:6], np.linspace(.022, .006, 6), 4, lin('#8f8a4a'), cap=False)


def tree(K, p, h=3.6, col='#8a745c', leaf='olive', crown=1.5, n=420, fruit=None):
    p = np.asarray(p, float); tips = []
    def br(a, d, l, r, k):
        t = np.linspace(0, 1, 6); w = K.r.normal(size=3)*.12*l; q = a+np.outer(t, d*l)+np.outer(np.sin(t*np.pi), w); K.tube('bark', q, r*(1-.38*t), max(9-k*2, 4), lin(col), uvs=1.4, cap=False)
        if k >= 3 or r < .012: tips.append(q[-1]); return
        if k == 2: tips.append(q[3])
        m = 3 if k < 2 else 2; ph = K.r.uniform(0, 6.3)
        for i in range(m): a2 = ph+i*6.283/m; o = nz(np.cross(d, [np.sin(a2), .2, np.cos(a2)])); br(q[-1], nz(d*.75+o*.72+UP*.18), l*K.r.uniform(.60, .74), r*.60, k+1)
    br(p, nz([.10, 1, .05]), h*.42, .13, 0); T = np.array(tips); c = T.mean(0); m = n//len(T)+1; P = np.repeat(T, m, 0)+K.r.normal(size=(len(T)*m, 3))*.24*crown/1.5; D = nz((P-c)*.8+K.r.normal(size=P.shape)*.5); dep = np.clip(np.linalg.norm(P-c, axis=1)/crown, .45, 1.1); K.cards('leaves', P, D, K.r.uniform(.34, .60, len(P)), LEAF[leaf], col=np.repeat((dep*K.r.uniform(.8, 1.15, len(P)))[:, None], 3, 1), nup=nz(P-c)*.7+UP*.25)
    if fruit is not None: balls(K, P[K.r.choice(len(P), fruit)]-UP*.10, .042, '#e8841a')
