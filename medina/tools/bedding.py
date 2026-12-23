"""Deken over de slapende Hendrik Jan: echte stofsimulatie over zijn lichaam en het matras."""
import os
import numpy as np
from scipy.spatial.transform import Rotation as Ro
import human as H, garment as G
from persons import Person
from raster import smooth, vnoise
from kit import autosmooth, lin

# zelfde getallen als POSES.slaap in src/person.js (graden, volgorde YXZ)
SLAAP = dict(hips=[0, 0, 0], thighL=[-3, 10, 5], thighR=[-9, -12, -8], shinL=[6, 0, 0], shinR=[16, 0, 0], footL=[26, 0, 0], footR=[24, 0, 0], spine=[4, 0, 0], chest=[8, 0, 0], neck=[12, 0, 0], head=[4, 14, 3], uparmL=[6, 0, 7], uparmR=[6, 0, -7], loarmL=[-128, -34, 0], loarmR=[-126, 34, 0], handL=[24, 0, 0], handR=[24, 0, 0], fingL=[12, 0, 30], fingR=[12, 0, -30], thumbL=[0, 0, 0], thumbR=[0, 0, 0], clavL=[0, 0, 5], clavR=[0, 0, -5])
LIG = np.array([[-1., 0, 0], [0, 0, 1], [0, 1, 0]]).T            # lichaam -> bed: hoofd naar +z, gezicht omhoog
VOET = np.array([0., .672, .06])                                   # oorsprong (voetzolen) in de kamer
OUT = os.environ.get('SP', '.')+'/build/deken.npz'


def lying(P, V=None, W=None):
    M = {}; J = P.J
    for b in H.BONES:
        p = H.PARENT[b]; e = SLAAP.get(b, [0, 0, 0]); R = Ro.from_euler('YXZ', [e[1], e[0], e[2]], degrees=True).as_matrix(); L = np.eye(4); L[:3, :3] = R; L[:3, 3] = J[H.BI[b]]-(0 if p is None else J[H.BI[p]]); M[b] = L if p is None else M[p]@L
    A = np.stack([M[b]@np.block([[np.eye(3), -J[H.BI[b]][:, None]], [np.zeros((1, 3)), np.ones((1, 1))]]) for b in H.BONES]); V = P.V[:13380] if V is None else V; W = P.W[:13380] if W is None else W; T = np.einsum('vb,bij->vij', W, A); return (np.einsum('vij,vj->vi', T[:, :3, :3], V)+T[:, :3, 3])@LIG.T+VOET


def box(x0, y0, z0, x1, y1, z1, n=10):
    """afgerond matras als botsing."""
    u, v = np.meshgrid(np.linspace(-np.pi, np.pi, 65), np.linspace(-np.pi/2, np.pi/2, 25)); f = lambda a, e: np.sign(a)*np.abs(a)**e; q = np.stack([f(np.cos(v), .12)*f(np.cos(u), .12), f(np.sin(v), .12), f(np.cos(v), .12)*f(np.sin(u), .12)], -1).reshape(-1, 3); c, s = np.array([x0+x1, y0+y1, z0+z1])/2, np.array([x1-x0, y1-y0, z1-z0])/2; I = np.arange(len(q)).reshape(u.shape); F = np.stack([I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]], -1).reshape(-1, 4); return q*s+c, F


def make(nu=112, nv=100):
    P = Person('hendrik'); B = lying(P); hw = P.W[:13380][:, [H.BI[b+s] for b in ('hand', 'fing', 'thumb') for s in 'LR']].sum(1); head = P.W[:13380][:, [H.BI['head'], H.BI['jaw'], H.BI['neck']]].sum(1); bf = P.bF[(hw[P.bF] < .4).all(1) & (head[P.bF] < .5).all(1)]; print('lichaam', B.min(0).round(2), B.max(0).round(2), 'handen z', B[hw > .8][:, 2].min().round(2), B[hw > .8][:, 2].max().round(2), 'y', B[hw > .8][:, 1].max().round(2))
    mv, mf = box(-.85, .10, .10, .85, .56, 2.16); CV = np.concatenate([B, mv]); CF = np.concatenate([bf, mf+len(B)]); wr = B[hw > .5]; ze = wr[:, 2].min()+.03; z0, z1, w = -.10, ze+.30, 1.16; u, v = np.meshgrid(np.linspace(-w, w, nu), np.linspace(0, 1, nv)); X = np.stack([u, 0*u+B[:, 1].max()+.05, z0+(z1-z0)*v], -1).reshape(-1, 3); X = X+np.stack([vnoise(X, 3.5, k) for k in range(3)], 1)*[.01, .018, .01]; I = np.arange(nu*nv).reshape(nv, nu); q = np.stack([I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]], -1).reshape(-1, 4); F = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    pin = np.zeros(len(X)); V = G.simulate([X, X], F, [CV, CV], CF, pin, frames=(2, 50), slack=.0, bend=3.0, tension=14, quality=5, mass=.5, dist=.016, self_col=False, log='deken'); V[:, 1] = np.maximum(V[:, 1], .16)
    from scipy.spatial import cKDTree
    bn = H.normals(np.concatenate([B, np.zeros((len(P.V)-len(B), 3))]), P.bF)[:len(B)]; use = np.unique(bf); tr = cKDTree(B[use])
    for _ in range(3): d, i = tr.query(V); i = use[i]; e = ((V-B[i])*bn[i]).sum(1); m = (e < .014) & (d < .05); V[m] += bn[i[m]]*(.014-e[m])[:, None]
    g = V.reshape(nv, nu, 3).copy()
    for _ in range(2): g[1:-1, 1:-1] = .5*g[1:-1, 1:-1]+.125*(g[:-2, 1:-1]+g[2:, 1:-1]+g[1:-1, :-2]+g[1:-1, 2:])
    # rechte bovenrand: rijen voorbij de handen afknippen, over de lengte van de deken opnieuw verdelen
    s = np.concatenate([np.zeros((1, nu)), np.cumsum(np.linalg.norm(np.diff(g, axis=0), axis=2), 0)]); top = np.array([np.interp(ze, g[:, k, 2], s[:, k]) if g[-1, k, 2] > ze else s[-1, k] for k in range(nu)]); print('bovenrand', g[-1, :, 2].min().round(2), g[-1, :, 2].max().round(2)); g = np.stack([[np.interp(np.linspace(0, top[k], nv), s[:, k], g[:, k, c]) for k in range(nu)] for c in range(3)], -1).transpose(1, 0, 2)
    # omgeslagen laken: laatste rijen terugvouwen
    n = np.cross(np.gradient(g, axis=1), np.gradient(g, axis=0)); n /= np.linalg.norm(n, axis=-1, keepdims=True); n = n*np.sign(n[..., 1].mean()); k = 11; fold = [g[-1]+n[-1]*.010+np.array([0, .004, .008]), g[-1]+n[-1]*.022]; fold += [g[-1-i]+n[-1-i]*(.022-.0006*i) for i in range(1, k)]+[g[-k]+n[-k]*.004]; np.savez(OUT, g=g, fold=np.array(fold), B=B, F=P.bF); print('deken', g.reshape(-1, 3).min(0).round(2), g.reshape(-1, 3).max(0).round(2))


def add(K):
    if not os.path.exists(OUT): make()
    z = np.load(OUT); g, fo = z['g'], z['fold']
    def grid(g, mat, uvb, col):
        nv, nu = g.shape[:2]; V = g.reshape(-1, 3); I = np.arange(nu*nv).reshape(nv, nu); F = np.stack([I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]], -1).reshape(-1, 4); a, b = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv)); uv = np.stack([uvb[0]+(uvb[2]-uvb[0])*a.ravel(), uvb[1]+(uvb[3]-uvb[1])*b.ravel()], 1); K.add(mat, V, F, uv, col, crease=80)
    s = g[:, ::1]; grid(s[::1], 'deken', (.504, .504, .746, .996), (1, 1, 1)); grid(fo, 'laken', (0, 0, 8, 1.2), lin('#e6e0d2'))


if __name__ == '__main__':
    make(); from PIL import Image, ImageDraw
    z = np.load(OUT); g, B = z['g'], z['B']; V = np.concatenate([g.reshape(-1, 3), B, z['fold'].reshape(-1, 3)]); nv, nu = g.shape[:2]; I = np.arange(nu*nv).reshape(nv, nu); F1 = np.stack([I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]], -1).reshape(-1, 4); f2 = z['F']; f2 = np.concatenate([f2[:, [0, 1, 2]], f2[:, [0, 2, 3]]]) if f2.shape[1] == 4 else f2; m = z['fold'].shape[0]; I = np.arange(nu*m).reshape(m, nu); F3 = np.stack([I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]], -1).reshape(-1, 4); T = lambda f: np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]); F = np.concatenate([T(F1), f2+nu*nv, T(F3)+nu*nv+len(B)]); C = np.concatenate([np.tile([.75, .3, .2], (2*len(F1), 1)), np.tile([.9, .7, .6], (len(f2), 1)), np.tile([.95, .95, .9], (2*len(F3), 1))]); im = Image.new('RGB', (1500, 700), (60, 60, 70)); d = ImageDraw.Draw(im)
    for ox, R in ((375, Ro.from_euler('xy', [-35, 35], degrees=True)), (1125, Ro.from_euler('xy', [-62, 150], degrees=True))):
        Q = R.inv().as_matrix().T@np.eye(3); q = (V-[0, .6, 1])@Ro.from_euler('yx', [35 if ox < 700 else 200, 35], degrees=True).as_matrix().T; n = np.cross(q[F[:, 1]]-q[F[:, 0]], q[F[:, 2]]-q[F[:, 0]]); n /= np.linalg.norm(n, axis=1, keepdims=True)+1e-9; s = np.abs(n@np.array([.4, .75, .5])); o = np.argsort(q[F][:, :, 2].mean(1)); P2 = np.stack([ox+q[:, 0]*270, 360-q[:, 1]*270], 1)
        for i in o: d.polygon([tuple(p) for p in P2[F[i]]], fill=tuple((C[i]*(60+195*s[i])).astype(int)))
    im.save(os.environ['SP']+'/deken.png')
