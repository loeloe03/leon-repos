"""Bouwdoos voor de wereld: vlakken met gaten en afgeronde randen, draaivormen, buizen, planten; inclusief lichtkaart-uv's."""
import numpy as np
import shapely, shapely.geometry as sg, shapely.affinity as sa
from raster import vnoise, fbm, smooth

UP = np.array([0, 1., 0])


def lin(h): c = np.array([int(h[i:i+2], 16) for i in (1, 3, 5)])/255.; return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)
def nz(v): v = np.asarray(v, float); return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
def roty(a): c, s = np.cos(a), np.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rotx(a): c, s = np.cos(a), np.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def rotz(a): c, s = np.cos(a), np.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def autosmooth(V, F, crease=38):
    """hoeknormalen: gladde randen onder de vouwhoek, harde randen erboven. geeft (vertexindex, faces, normalen)."""
    fn = np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]]); un = nz(fn); nf = len(F); cv = F.T.ravel(); cf = np.tile(np.arange(nf), 3); o = np.argsort(cv, kind='stable'); sv = cv[o]; st = np.r_[0, np.nonzero(np.diff(sv))[0]+1, len(sv)]; cnt = np.diff(st)
    rep = np.repeat(cnt, cnt); A = np.repeat(np.arange(len(sv)), rep); off = np.arange(len(A))-np.repeat(np.r_[0, np.cumsum(rep)[:-1]], rep); Bx = np.repeat(np.repeat(st[:-1], cnt), rep)+off; fa, fb = cf[o[A]], cf[o[Bx]]; ok = (un[fa]*un[fb]).sum(1) > np.cos(np.radians(crease)); N = np.zeros((len(sv), 3)); np.add.at(N, A[ok], fn[fb[ok]]); N = nz(N); CN = np.zeros_like(N); CN[o] = N
    key = np.c_[cv, np.round(CN*200)]; _, i, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); return cv[i], inv.reshape(3, -1).T, CN[i]


def ring_offset(R, b):
    """ring (tegen de klok in) naar binnen verschuiven, zelfde aantal punten."""
    p, a, c = R, np.roll(R, 1, 0), np.roll(R, -1, 0); d1, d2 = nz(p-a), nz(c-p); n1, n2 = np.stack([-d1[:, 1], d1[:, 0]], 1), np.stack([-d2[:, 1], d2[:, 0]], 1); m = n1+n2; k = np.maximum((m*n1).sum(1, keepdims=True), .35); return p+m/k*b


def tris(poly):
    """driehoeken van een veelhoek met gaten, tegen de klok in."""
    P, F = [], []
    for g in getattr(poly, 'geoms', [poly]):
        if g.geom_type != 'Polygon' or g.area < 1e-7: continue
        for t in shapely.constrained_delaunay_triangles(g).geoms:
            q = np.array(t.exterior.coords)[:3]; a = np.cross(np.r_[q[1]-q[0], 0], np.r_[q[2]-q[0], 0])[2]; F.append([len(P), len(P)+1, len(P)+2] if a > 0 else [len(P), len(P)+2, len(P)+1]); P += list(q)
    if not P: return np.zeros((0, 2)), np.zeros((0, 3), int)
    P = np.array(P); _, i, inv = np.unique(np.round(P, 5), axis=0, return_index=True, return_inverse=True); F = inv.ravel()[np.array(F)]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]; return P[i], F


def grid_tris(poly, res):
    if not res: return tris(poly)
    x0, y0, x1, y1 = poly.bounds; xs, ys = np.arange(np.floor(x0/res), np.ceil(x1/res)+1)*res, np.arange(np.floor(y0/res), np.ceil(y1/res)+1)*res; out = []; pp = shapely.prepared.prep(poly)
    for i in range(len(xs)-1):
        for j in range(len(ys)-1):
            c = sg.box(xs[i], ys[j], xs[i+1], ys[j+1])
            if pp.contains(c): out.append(c)
            elif pp.intersects(c): out += [g for g in getattr(poly.intersection(c), 'geoms', [poly.intersection(c)]) if g.geom_type == 'Polygon']
    return tris(sg.MultiPolygon([o for o in out if o.area > 1e-7]) if len(out) > 1 else out[0])


def arch(kind, w, h, x=0, y=0, n=22):
    """opening: breedte w op de dorpel, totale hoogte h."""
    if kind == 'rect': return sg.box(x-w/2, y, x+w/2, y+h)
    if kind == 'round': R = w/2; cy = h-R; a = np.linspace(0, np.pi, n); p = np.stack([np.cos(a)*R, cy+np.sin(a)*R], 1)
    if kind == 'horseshoe': R = w/2*1.13; a0 = np.arcsin(np.clip(-np.sqrt(R*R-(w/2)**2)/R, -1, 0)); cy = h-R*1.05; a = np.linspace(a0, np.pi-a0, n); s = np.sin(a); p = np.stack([np.cos(a)*R, cy+np.where(s > 0, s*R*1.05, s*R)], 1)
    if kind == 'pointed': R = w*.78; c = R-w/2; t = np.arccos(c/R); ys = h-R*np.sin(t); a = np.linspace(0, t, n//2); r = np.stack([-c+R*np.cos(a), ys+R*np.sin(a)], 1); p = np.concatenate([r, (r*[-1, 1])[::-1][1:]])
    if kind == 'foil':     # gelobde boog
        R = w/2; cy = h-R*1.06; k = 7; a = np.linspace(0, np.pi, k*6+1); lob = np.abs(np.sin(a*k)); rr = R*(.93+.11*lob); p = np.stack([np.cos(a)*rr, cy+np.sin(a)*rr*1.03], 1); p[0, 0], p[-1, 0] = R, -R
    q = np.concatenate([[[w/2, 0]], p, [[-w/2, 0]]]); return sg.Polygon(q+[x, y]).buffer(0)


class Kit:
    def __init__(s, seed=1): s.p = []; s.occ = []; s.r = np.random.default_rng(seed); s.chunk = 'a'; s.lights = []

    def add(s, mat, v, f, uv=None, c=(1, 1, 1), n=None, lm=None, crease=38, dens=1., aux=None, alpha=1.):
        """lm: uv in meters voor de lichtkaart; zonder lm wordt het licht per vertex gebakken."""
        v, f = np.asarray(v, float), np.asarray(f, int)
        if f.shape[1] == 4: f = np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]])
        a = np.linalg.norm(np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]]), axis=1); f = f[a > 1e-9]
        if not len(f): return
        c = np.asarray(c(v) if callable(c) else c, float); c = np.repeat(c[None], len(v), 0) if c.ndim == 1 else c; uv = np.zeros((len(v), 2)) if uv is None else np.asarray(uv, float)
        if n is None: i, f, n = autosmooth(v, f, crease); v, uv, c, lm = v[i], uv[i], c[i], None if lm is None else np.asarray(lm)[i]
        s.p.append(dict(mat=mat, v=v, f=f, n=nz(n), uv=uv, c=c, lm=lm, chunk=s.chunk, dens=dens))

    def block(s, v, f):
        """alleen schaduwgever tijdens het bakken."""
        f = np.asarray(f); s.occ.append((np.asarray(v, float), np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]) if f.shape[1] == 4 else f))

    # --- plaat met gaten: voorkant, afgeronde randen en dagkanten
    def slab(s, mat, o, U, V, poly, depth, c=(1, 1, 1), bevel=.02, res=None, noise=0., nfreq=.7, uvs=1., uvo=(0, 0), keep=None, front=True, dens=1., sidemat=None, sidec=None, ns=2, back=False, crease=50):
        o, U, V = (np.asarray(a, float) for a in (o, U, V)); N = np.cross(U, V); poly = sg.polygon.orient(poly.buffer(0) if poly.geom_type == 'Polygon' else poly); x0, y0, x1, y1 = poly.bounds
        W = lambda xy, z: o+xy[:, :1]*U+xy[:, 1:2]*V+np.asarray(z, float).reshape(-1, 1)*N
        def disp(xy, z): q = W(xy, 0*xy[:, 0]); return W(xy, z+(noise*vnoise(q, nfreq, 3)*(1+z/depth) if noise else 0))
        for g in getattr(poly, 'geoms', [poly]):
            rs = [np.array(g.exterior.coords)[:-1]]+[np.array(r.coords)[:-1] for r in g.interiors]; hidden = lambda a, b: keep is not None and not keep(a, b)
            b = min(bevel, depth*.5); off = [ring_offset(r, b) if b else r for r in rs]
            for r, of in zip(rs, off):        # randen die niet zichtbaar zijn niet afschuinen
                if b and keep is not None:
                    hs = np.array([hidden(r[i], r[(i+1) % len(r)]) for i in range(len(r))]); pv = np.roll(hs, 1)
                    for i in np.nonzero(hs | pv)[0]:
                        a, p, q = r[i-1], r[i], r[(i+1) % len(r)]
                        if hs[i] and pv[i]: of[i] = p
                        else: d = nz(q-p) if hs[i] else nz(a-p); of[i] = p+d*b      # schuif langs de verborgen rand
            if front:
                f2 = sg.Polygon(off[0], off[1:]) if b else g; f2 = f2 if f2.is_valid else f2.buffer(0); p, f = grid_tris(f2, res); len(f) and s.add(mat, disp(p, 0*p[:, 0]), f, (p+uvo)*uvs, c, lm=p-p.min(0), dens=dens, crease=60)
            if back: p, f = tris(g); s.add(mat, W(p, 0*p[:, 0]-depth), f[:, ::-1], (p*[-1, 1]+uvo)*uvs, c, lm=p-p.min(0), dens=dens*.6)
            for r, of in zip(rs, off):
                n = len(r); vis = [not hidden(r[i], r[(i+1) % n]) for i in range(n)]; runs = []; st = 0 if all(vis) else next((i for i in range(n) if vis[i] and not vis[i-1]), None)
                if st is None: continue
                cur = []; ln = 0
                for k in range(n):
                    i = (st+k) % n
                    if vis[i]:
                        l = np.linalg.norm(r[(i+1) % n]-r[i])
                        if cur and ln+l > 5: runs.append(cur); cur, ln = [], 0
                        cur.append(i); ln += l
                    elif cur: runs.append(cur); cur, ln = [], 0
                if cur: runs.append(cur)
                prof = [(1-np.sin(t), -b*(1-np.cos(t))) for t in np.linspace(0, np.pi/2, ns+1)] if b else [(0, 0.)]; prof = prof+[(0, -depth)]; dv = np.r_[0, np.cumsum([np.hypot((prof[i+1][0]-prof[i][0])*b, prof[i+1][1]-prof[i][1]) for i in range(len(prof)-1)])]
                for run in runs:
                    ix = np.array(run+[(run[-1]+1) % n]); a, e = r[ix], of[ix]; cl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))]; m, q = len(ix), len(prof); P = np.concatenate([disp(a+(e-a)*k, z+0*cl) for k, z in prof]); I = np.arange(m*q).reshape(q, m); F = np.stack([I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]], -1).reshape(-1, 4)
                    uu = np.stack([np.tile(cl, q), np.repeat(dv, m)], 1); s.add(sidemat or mat, P, F, (uu+uvo)*uvs, sidec if sidec is not None else c, lm=uu, crease=crease, dens=dens)

    def wall(s, mat, a, b, y0, y1, th=.4, cut=(), side=1, **k):
        """muur van a naar b (x,z); kijkt naar links van de looprichting als side=1. cut: openingen in (s, y)."""
        a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b-a); U = np.array([(b-a)[0]/L, 0, (b-a)[1]/L]); N = np.cross(U, UP); o = np.array([a[0], 0, a[1]])
        if N @ np.array([U[2], 0, -U[0]])*side < 0: o = np.array([b[0], 0, b[1]]); U = -U; fl = True
        else: fl = False
        P = sg.box(0, y0, L, y1)
        for c in cut: P = P.difference(sa.scale(c, -1, 1, origin=(L/2, 0)) if fl else c)
        e = 1e-4; edge = k.pop('edge', ''); keep = lambda p, q: not ((abs(p[1]-y0) < e and abs(q[1]-y0) < e) or ('l' not in edge and abs(p[0]) < e and abs(q[0]) < e) or ('r' not in edge and abs(p[0]-L) < e and abs(q[0]-L) < e))
        s.slab(mat, o, U, UP, P, th, keep=keep, **k); return o, U, np.cross(U, UP), L, fl

    def box(s, mat, c, size, R=None, col=(1, 1, 1), bevel=.012, lm=False, uvs=1., ns=1, skip='', dens=1., grain=None):
        """afgerond blok. c = midden."""
        w, h, d = size; R = np.eye(3) if R is None else R; c = np.asarray(c, float); b = min(bevel, min(size)*.45); X, Y, Z = np.eye(3); uo = s.r.uniform(0, 7, 2)
        for k, (U, V, a, e, t) in dict(f=(X, Y, w, h, d), b=(-X, Y, w, h, d), r=(-Z, Y, d, h, w), l=(Z, Y, d, h, w), t=(X, -Z, w, d, h), u=(X, Z, w, d, h)).items():
            if k in skip: continue
            N = np.cross(U, V); q = np.array([[-a/2+b, -e/2+b], [a/2-b, -e/2+b], [a/2-b, e/2-b], [-a/2+b, e/2-b]]); P = q[:, :1]*U+q[:, 1:]*V+N*t/2; uv = q if (e >= a) else q[:, ::-1]
            if lm: P2 = np.concatenate([P, P+0]); s.add(mat, c+P@R.T, [[0, 1, 2, 3]], (uv+uo)*uvs, col, lm=q-q.min(0), dens=dens)
            else: s.add(mat, c+P@R.T, [[0, 1, 2, 3]], (uv+uo)*uvs, col)
        if b > 0:     # randen en hoeken
            H = np.array([w, h, d])/2-b; V_, F_ = [], []; m = 0
            for ax in range(3):
                u, v = (ax+1) % 3, (ax+2) % 3
                for su in (-1, 1):
                    for sv in (-1, 1):
                        an = np.linspace(0, np.pi/2, ns+1); p = np.zeros((2*(ns+1), 3)); p[:, ax] = np.repeat([-H[ax], H[ax]], ns+1); p[:, u] = su*(H[u]+b*np.tile(np.cos(an), 2)); p[:, v] = sv*(H[v]+b*np.tile(np.sin(an), 2))
                        for i in range(ns): q = [m+i, m+i+ns+1, m+i+ns+2, m+i+1]; F_.append(q if su*sv < 0 else q[::-1])
                        V_.append(p); m += len(p)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    for sz in (-1, 1): S = np.array([sx, sy, sz]); V_.append(S*(H+b*np.eye(3))); F_.append([m, m+1, m+2, m+2] if sx*sy*sz > 0 else [m, m+2, m+1, m+1]); m += 3
            V_ = np.concatenate(V_); s.add(mat, c+V_@R.T, F_, (V_[:, :2]+V_[:, 2:]+uo)*uvs, col, crease=80, n=None)

    def lathe(s, mat, o, prof, seg=20, col=(1, 1, 1), R=None, uvs=1., crease=38, squash=None, cols=None):
        """prof [(r, y)] van onder naar boven aan de buitenkant."""
        prof = np.array(prof, float); a = np.linspace(0, 2*np.pi, seg+1); q = len(prof); P = np.stack([np.outer(prof[:, 0], np.sin(a)), np.repeat(prof[:, 1:], seg+1, 1), np.outer(prof[:, 0], np.cos(a))], -1).reshape(-1, 3); I = np.arange(q*(seg+1)).reshape(q, seg+1); F = np.stack([I[:-1, :-1], I[:-1, 1:], I[1:, 1:], I[1:, :-1]], -1).reshape(-1, 4)
        l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]; uv = np.stack([np.tile(a*max(prof[:, 0].max(), .02), q), np.repeat(l, seg+1)], 1)*uvs; Pn = P.copy()
        if squash is not None: Pn = Pn*squash
        if R is not None: Pn = Pn@R.T
        w = np.arange(len(P)); w[(w+1) % (seg+1) == 0] -= seg; C = np.repeat(np.asarray(cols), seg+1, 0) if cols is not None else np.repeat(np.asarray(col, float)[None], len(P), 0); i, f, n = autosmooth(Pn, w[np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])], crease)
        s.add(mat, Pn[i]+o, f, uv[i], C[i], n=n)

    def tube(s, mat, path, r, seg=8, col=(1, 1, 1), uvs=1., cap=True, up=(0, 0, 1)):
        path = np.asarray(path, float); m = len(path); r = np.broadcast_to(r, m).astype(float); T = nz(np.gradient(path, axis=0)); A = np.zeros_like(path); u = np.asarray(up, float)
        for i in range(m): u = u-T[i]*(u@T[i]); u = u/max(np.linalg.norm(u), 1e-6) if np.linalg.norm(u) > 1e-4 else nz(np.cross(T[i], [.3, .9, .2])); A[i] = u
        Bn = np.cross(T, A); a = np.linspace(0, 2*np.pi, seg, endpoint=False); P = (path[:, None]+r[:, None, None]*(np.cos(a)[None, :, None]*A[:, None]+np.sin(a)[None, :, None]*Bn[:, None])).reshape(-1, 3); I = np.arange(m*seg).reshape(m, seg); J = np.roll(I, -1, 1); F = np.stack([I[:-1], J[:-1], J[1:], I[1:]], -1).reshape(-1, 4); F = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
        if cap: F = np.concatenate([F]+[np.stack([np.full(seg-2, I[k, 0]), I[k, 1:-1], I[k, 2:]], 1)[:, ::d] for k, d in ((0, -1), (m-1, 1))])
        l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; s.add(mat, P, F, np.stack([np.tile(a*r.max(), m)+s.r.uniform(0, 5), np.repeat(l, seg)], 1)*uvs, col, crease=70)

    def sheet(s, mat, fn, nu, nv, uvbox=(0, 0, 1, 1), col=(1, 1, 1), lm=None, two=False, flip=False):
        """vlak fn(u, v) -> punten (n, 3)."""
        u, v = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv)); u, v = u.ravel(), v.ravel(); P = np.asarray(fn(u, v)); I = np.arange(nu*nv).reshape(nv, nu); F = np.stack([I[:-1, :-1], I[:-1, 1:], I[1:, 1:], I[1:, :-1]], -1).reshape(-1, 4); F = F[:, ::-1] if flip else F; x0, y0, x1, y1 = uvbox; UV = np.stack([x0+(x1-x0)*u, y0+(y1-y0)*v], 1); s.add(mat, P, F, UV, col, crease=75, lm=None if lm is None else np.stack([u*lm[0], v*lm[1]], 1))
        if two: s.add(mat, P, F[:, ::-1], UV, col, crease=75)

    def cards(s, mat, P, D, size, cell, col=None, up=None, cup=.18, nup=None):
        """blaadjes/bloemen: kaartjes op P, richting D (n,3); cell = uv-vak (x0,y0,x1,y1)."""
        n = len(P); D = nz(D); size = np.broadcast_to(size, n); A = nz(np.cross(D, s.r.normal(size=(n, 3)))) if up is None else nz(np.cross(D, up)); Bv = np.cross(D, A); q = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])*.5; V = P[:, None]+size[:, None, None]*(q[None, :, :1]*A[:, None]+q[None, :, 1:]*Bv[:, None]); V = V.reshape(-1, 3); I = np.arange(n*4).reshape(-1, 4); x0, y0, x1, y1 = cell; uv = np.tile([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], (n, 1)); N = nz(D*.45+(nup if nup is not None else UP*.55)); c = np.ones((n, 3)) if col is None else np.asarray(col); s.add(mat, V, I, uv, np.repeat(np.broadcast_to(c, (n, 3)), 4, 0), n=np.repeat(N, 4, 0))

    def put(s, mesh, T, col=None, mat=None):
        """bestaande mesh dict(v, f, n, uv, c, mat) plaatsen met (R, t, schaal)."""
        R, t, k = T; s.p.append(dict(mat=mat or mesh['mat'], v=(mesh['v']*k)@R.T+t, f=mesh['f'], n=nz(mesh['n']@R.T), uv=mesh['uv'], c=mesh['c'] if col is None else mesh['c']*np.asarray(col), lm=None, chunk=s.chunk, dens=1.))

    # --- lichtkaart indelen
    def layout(s, size=2048, pad=2, dens=None):
        L = [p for p in s.p if p['lm'] is not None]; wh = np.array([p['lm'].max(0)-p['lm'].min(0) for p in L]); de = np.array([p['dens'] for p in L])
        def pack(d):
            q = np.maximum(np.ceil(wh*d*de[:, None]), 1)+1+2*pad; ro = q[:, 1] > q[:, 0]; q[ro] = q[ro][:, ::-1]; o = np.lexsort((-q[:, 0], -q[:, 1])); pos = np.zeros_like(q); sh = []; y = 0      # planken: laagste passende
            for i in o:
                w, h = q[i]
                if w > size: return None
                k = next((k for k in sh if k[1]+w <= size), None)
                if k is None:
                    if y+h > size: return None
                    k = [y, 0, h]; sh.append(k); y += h
                pos[i] = k[1], k[0]; k[1] += w
            return pos, ro
        lo, hi = 1., 400.
        for _ in range(22): m = (lo+hi)/2; lo, hi = (m, hi) if pack(m) else (lo, m)
        d = lo; pos, ro = pack(d)
        for p, o, r, k in zip(L, pos, ro, de): q = (p['lm']-p['lm'].min(0))*d*k; q = q[:, ::-1] if r else q; p['uv2'] = (o+pad+.5+q)/size
        print(f'lichtkaart {size}: {d:.1f} texels/m, {len(L)} vlakken'); return d

    def merged(s, sel):
        ps = [p for p in s.p if sel(p)]; n = np.cumsum([0]+[len(p['v']) for p in ps]); g = lambda k: np.concatenate([p[k] for p in ps]); return dict(v=g('v'), f=np.concatenate([p['f']+o for p, o in zip(ps, n)]), n=g('n'), uv=g('uv'), c=g('c'), uv2=np.concatenate([p['uv2'] for p in ps]) if ps[0].get('uv2') is not None else None, mat=np.concatenate([[p['mat']]*len(p['f']) for p in ps]))
