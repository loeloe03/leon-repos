"""Fijnafstelling van Marco's hoofd op twee opgemeten foto's tegelijk (frontaal lachend, driekwart neutraal).
Een glad, symmetrisch vervormingsveld brengt de gemeten punten en contouren op hun plaats; uitkomst in marco_snap.json."""
import os, sys, json, numpy as np
from scipy.optimize import least_squares
import human as H, fitface as F, marco

# gemeten punten; B = frontale foto (breedte 900), A = driekwartfoto (eigen pixels). (x, y, gewicht)
B = {'pupR': (375.8, 906, 2), 'pupL': (535.8, 898, 2), 'eyeRo': (335.4, 910, .7), 'eyeRi': (413, 914, .7), 'eyeLi': (496, 910, .7), 'eyeLo': (576, 904, .7), 'nose': (430, 1010, 1), 'sub': (440, 1043, 1),
     'alaR': (391.5, 1016, 1.5), 'alaL': (489, 1018, 1.2), 'chin': (463, 1236, 1.2), 'earRt': (258, 864, .6), 'earRo': (247, 906, 1), 'earRb': (283, 1016, .6), 'earLt': (680, 851, .6), 'earLo': (694, 886, 1), 'earLb': (647, 1002, .6)}
BC = [(850, 300, 616), (900, 291, 626), (950, 288, 629), (1000, 289, 627), (1040, 294, 621), (1080, 303, 613), (1110, 313, 605), (1140, 326, 594), (1165, 342, 578)]
A = {'pupR': (577, 360, 2), 'pupL': (625, 352, .8), 'eyeRo': (558, 366, .7), 'eyeRi': (593, 363, .7), 'nose': (610.5, 400, 1.5), 'sub': (611, 413.5, 1), 'alaR': (592, 402, 1.2), 'mouR': (584, 421, 1), 'mouL': (637, 420, .7), 'lipT': (610, 416.5, 1), 'lipB': (610, 431, 1),
     'chin': (612, 465.5, 1.2), 'earRt': (517, 347, .6), 'earRo': (512, 363, .8), 'earRb': (536, 399, .6)}
AC = [(320, None, 649), (340, None, 650), (360, None, 649.5), (380, None, 649.5), (400, None, 648), (418, 550, 644.5), (430, 556, 639), (442, 564, 632), (452, 577, None)]
MB = {'mouR': (371.5, 1060, 1), 'mouL': (548, 1050, 1), 'lipT': (452, 1053, 1), 'lipB': (458, 1114, 1), 'teethB': (455, 1088, 1)}
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'marco_snap.json')


RIDGE = 14.
WA_ = .02      # gewicht van de driekwartfoto: alleen om de camera te vinden
YAW = 18.      # zijn verre oor is op de driekwartfoto niet te zien, dus minstens zo ver gedraaid


def field(q, C, a, r):
    d = np.linalg.norm(q[:, None]-C[None], axis=2)/r; w = np.exp(-d*d*1.4); return w@a


def solve(b, v, LM, heads, verbose=True):
    J = b.rig['joints']; D = marco.morph_deltas(b)['smile']
    def at(q, k): i = LM[k]; return q[J['eye.L____head']].mean(0) if i == 'eL' else q[J['eye.R____head']].mean(0) if i == 'eR' else q[i]
    sy = lambda k: (at(v, k+'L')*[1, 1, 1] + at(v, k+'R')*[-1, 1, 1])/2
    eye = sy('pup'); u = eye[1]-at(v, 'chin')[1]; ns = at(v, 'nose')*[0, 1, 1]; body = heads
    P = lambda x, y, zmin=-9: v[body][np.argmin(np.hypot(v[body][:, 0]-x*u, (v[body][:, 1]-eye[1])-y*u) - .02*v[body][:, 2]*(v[body][:, 2] > zmin))]
    pts = [(eye, .32), ((at(v, 'eyeLo')+at(v, 'eyeRo')*[-1, 1, 1])/2, .26), ((at(v, 'eyeLi')+at(v, 'eyeRi')*[-1, 1, 1])/2, .24), (P(.16, .20), .30), (P(.42, .18), .32),
           (sy('ala'), .20), (sy('mou'), .28), (P(.25, -.22), .34), (P(.45, -.30), .40), (P(.50, -.55), .42), (P(.40, -.75), .38), (P(.24, -.92), .34), (P(.56, .10), .45), (P(.52, .45), .50), (P(.30, .55), .50),
           ((at(v, 'earLt')+at(v, 'earRt')*[-1, 1, 1])/2, .34), ((at(v, 'earLo')+at(v, 'earRo')*[-1, 1, 1])/2, .34), ((at(v, 'earLb')+at(v, 'earRb')*[-1, 1, 1])/2, .34)]
    mid = [(ns, .22), (at(v, 'sub')*[0, 1, 1], .18), (at(v, 'lipT')*[0, 1, 1], .20), (at(v, 'lipB')*[0, 1, 1], .24), (at(v, 'chin')*[0, 1, 1], .36), (P(0, .02), .24), (P(0, -.88), .34), (P(0, .55), .5)]
    C = np.array([p for p, _ in pts]+[p*[-1, 1, 1] for p, _ in pts]+[p*[0, 1, 1] for p, _ in mid]); R_ = np.array([r for _, r in pts]*2+[r for _, r in mid]); n, m = len(pts), len(mid)
    def coef(p): a = p[:3*n].reshape(n, 3)*[1, 1, 0]; c = np.c_[np.zeros(m), p[3*n:3*n+2*m].reshape(m, 2)*[1, 0]]; return np.r_[a, a*[-1, 1, 1], c]
    C0 = eye*[0, 1, 1]
    def proj(p, q): yaw, pit, rol, sc, tx, ty, ds = p; q = (q-C0) @ (H.rot([0, 0, 1], rol) @ H.rot([1, 0, 0], pit) @ H.rot([0, 1, 0], yaw)).T; f = ds/(ds-q[:, 2]); return np.c_[tx+sc*q[:, 0]*f, ty-sc*q[:, 1]*f], q[:, 2]
    def projA(p, q):      # groothoekfoto: hoofd ver boven het beeldmidden, dus verticaal opgerekt
        yaw, pit, rol, _, tx, ty, ds = p; q = (q-C0) @ (H.rot([0, 0, 1], rol) @ H.rot([1, 0, 0], pit) @ H.rot([0, 1, 0], yaw)).T; f, cx, cy = 1860., 579.5, 1288.
        x, y, z = q[:, 0]+(tx-cx)/f*ds, q[:, 1]-(ty-cy)/f*ds, ds-q[:, 2]; return np.c_[cx+f*x/z, cy-f*y/z], q[:, 2]
    PJ = {0: proj, 7: projA}
    fr = heads[v[heads, 1] > at(v, 'chin')[1]-.10]; kb, ka = list(B), list(A); mB = np.array([at(v+D*.9, k) for k in kb]); XA = np.array([at(v, k) for k in ka]); UB = np.array([B[k] for k in kb]); UA = np.array([A[k] for k in ka])
    XBn = np.array([at(v, k) for k in kb]); w = lambda q: np.exp(-(np.linalg.norm(q[:, None]-C[None], axis=2)/R_)**2*1.4); WA, WB, WF = w(XA), w(XBn), w(v[fr]); sgn = np.sign(v[fr, 0]+1e-9)
    c0 = np.r_[[-5, 1, 1, 250, 455, 903, 18], [22, 27, 0, 60, 600, 356, 23]]; p = np.r_[np.zeros(3*n+2*m), c0]; nk = 3*n+2*m; hist = []
    lo = np.r_[np.full(nk, -.30), [-25, -15, -12, 120, 350, 800, 13], [YAW, 0, -15, 30, 540, 300, 15]]; hi = np.r_[np.full(nk, .30), [25, 15, 12, 500, 560, 1000, 32], [50, 50, 15, 160, 660, 420, 40]]
    # eerst alleen de camera's
    def rc(c): a, _ = proj(c[:7], mB); d, _ = projA(c[7:], XA); return np.r_[((a-UB[:, :2])*UB[:, 2:]).ravel()/4, ((d-UA[:, :2])*UA[:, 2:]).ravel()/1.6, (c[6]-19)/4, (c[10]-60)/9]
    c = least_squares(rc, c0, bounds=(lo[nk:], hi[nk:]), x_scale=np.r_[10, 10, 10, 30, 20, 20, 5, 10, 10, 10, 10, 10, 10, 8]).x; p[nk:] = c
    if verbose: print('u', u.round(3), 'pupilafstand', (2*abs(eye[0])).round(3))
    if verbose: print('camera B', c[:7].round(2), 'A', c[7:].round(2))
    for it in range(7):
        a = coef(p); fb = v[fr]+WF@a; sb = fb+D[fr]*.9; ub, zb = proj(p[nk:nk+7], sb); ua, za = projA(p[nk+7:], fb); sel = []
        for (tab, uv, k, tol, tb) in ((BC, ub, 0, 9, 5.0), (AC, ua, 7, 3.2, 1.8)):
            for y, xr, xl in tab:
                q = np.nonzero((np.abs(uv[:, 1]-y) < tol) & (np.abs(uv[:, 0]-(455 if k == 0 else 600)) < 1e4))[0]
                bd = tb if (y > (1080 if k == 0 else 410)) else 0
                if xr is not None: j = q[np.argmin(uv[q, 0])]; sel.append((k, j, xr+bd, .9))
                if xl is not None: j = q[np.argmax(uv[q, 0])]; sel.append((k, j, xl-bd, .9))
        def res(p):
            a = coef(p); ub, _ = proj(p[nk:nk+7], mB+WB@a); ua, _ = projA(p[nk+7:], XA+WA@a); r = [((ub-UB[:, :2])*UB[:, 2:]).ravel()/4, ((ua-UA[:, :2])*UA[:, 2:]).ravel()/1.6*WA_]
            for k, s_ in ((0, 4), (7, 1.6)):
                S = [(j, x, g) for q, j, x, g in sel if q == k and (k == 0 or WA_ > .5)]
                if not S: continue
                j = np.array([s[0] for s in S]); uv, _ = PJ[k](p[nk+k:nk+k+7], v[fr[j]]+(D[fr[j]]*.9 if k == 0 else 0)+WF[j]@a); r.append((uv[:, 0]-[s[1] for s in S])*np.array([s[2] for s in S])/s_)
            return np.r_[np.concatenate(r), p[:nk]*RIDGE, (p[nk+6]-19)/2, (p[nk+13]-c[13])/.35, (p[nk+1]-c[1])/2, (p[nk+3]-c[3])/1.5, (p[nk+10]-60)/9]
        s = least_squares(res, p, bounds=(lo, hi), x_scale=np.r_[np.full(nk, .05), 10, 10, 10, 30, 20, 20, 5, 10, 10, 10, 10, 10, 10, 8], max_nfev=12); p = s.x; hist.append(round(s.cost, 1))
    a = coef(p)
    if verbose:
        print('kosten', hist); print('camera B', p[nk:nk+7].round(2), 'A', p[nk+7:].round(2)); ub, _ = proj(p[nk:nk+7], mB+WB@a); ua, _ = projA(p[nk+7:], XA+WA@a)
        print('B rest', {k: (ub[i]-UB[i, :2]).round(1).tolist() for i, k in enumerate(kb)}); print('A rest', {k: (ua[i]-UA[i, :2]).round(1).tolist() for i, k in enumerate(ka)}); mv = field(v[heads], C, a, R_); print('grootste echte verplaatsing (mm)', (np.abs(mv).max(0)*100).round(1), 'gem', (np.linalg.norm(mv, axis=1).mean()*100).round(1))
    return C, a, R_, p[nk:], C0


# de lach op de frontale foto, teruggerekend naar het hoofd: (x, y) in dm t.o.v. het midden van de gesloten mond
LACH = dict(
    boven=[(-.344, .101), (-.288, .115), (-.215, .121), (-.140, .117), (-.050, .106), (.040, .107), (.124, .118), (.215, .130), (.291, .139), (.351, .145), (.397, .152)],     # onderrand bovenlip
    onder=[(-.344, .101), (-.300, .053), (-.240, .017), (-.150, -.007), (-.050, -.020), (.050, -.023), (.130, -.013), (.210, .012), (.290, .048), (.350, .096), (.397, .152)],
    randb=[(-.360, .108), (-.310, .134), (-.253, .146), (-.155, .153), (-.058, .152), (0, .148), (.058, .152), (.125, .154), (.216, .158), (.306, .162), (.370, .164), (.414, .160)],      # lippenrood tot huid
    rando=[(-.360, .098), (-.300, .026), (-.255, -.002), (-.191, -.031), (-.127, -.055), (-.064, -.077), (0, -.090), (.060, -.091), (.121, -.084), (.183, -.062), (.243, -.034), (.310, .012), (.365, .082), (.414, .148)],
    plooi=[(.205, .335), (.262, .270), (.335, .215), (.405, .150), (.440, .060), (.445, -.050), (.425, -.150)], w=.9)


def rings(h):
    """de lussen van 38 punten rond de mond, van binnen naar buiten; begint bij zijn linkermondhoek en loopt over de bovenlip."""
    F, v = h.fv0, h.v0; a = np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1); e, c = np.unique(a, axis=0, return_counts=True); b = e[c == 1]; q = v[b].mean(1); u = h.u
    b = b[(np.abs(q[:, 0]) < .33*u) & (q[:, 1] < h.eye[1]-.5*u) & (q[:, 1] > h.eye[1]-.95*u) & (q[:, 2] > h.eye[2]-.1*u)]; adj, nb = {}, {}
    for i, j in e: adj.setdefault(i, set()).add(j); adj.setdefault(j, set()).add(i)
    for i, j in b: nb.setdefault(i, []).append(j); nb.setdefault(j, []).append(i)
    st = max(nb, key=lambda i: v[i, 0]); L = [st, max(nb[st], key=lambda i: v[i, 1])]
    while True:
        n = [i for i in nb[L[-1]] if i != L[-2]][0]
        if n == st: break
        L.append(n)
    R, seen = [L], set(L)
    while len(R) < 10:
        n = [[j for j in adj[i] if j not in seen] for i in R[-1]]
        if any(len(k) != 1 for k in n): break
        R.append([k[0] for k in n]); seen |= set(R[-1])
    return np.array(R)


def smile(base, h, D, M, L=LACH):
    """zet de lippen in de lach op de gemeten lijnen; D: basismesh, M: verfijnd hoofd."""
    from scipy.interpolate import RBFInterpolator, PchipInterpolator
    R = rings(h); w = L['w']; m = h.mouth*[0, 1, 1]; p = h.v+M*w; c = int(np.argmin(p[R[3], 0])); up = np.zeros(R.shape[1], bool); up[1:c] = True; C, V = [], []
    for k, (bo, on) in {3: ('boven', 'onder'), 8: ('randb', 'rando')}.items():
        q = p[R[k]]-m; x0, x1 = q[c, 0], q[0, 0]; A, B = np.array(L[bo]), np.array(L[on]); s = np.clip((q[:, 0]-x0)/(x1-x0), 0, 1); x = A[0, 0]+s*(A[-1, 0]-A[0, 0]); y = np.where(up, PchipInterpolator(*A.T)(x), PchipInterpolator(*B.T)(x)); y[0], y[c] = A[-1, 1], A[0, 1]
        d = np.c_[x-q[:, 0], y-q[:, 1], -.55*np.maximum(np.abs(x)-np.abs(q[:, 0]), 0)*np.clip(np.abs(x)/.3, 0, 1)**2]
        e = np.exp(-(np.minimum(s, 1-s)/.05)**2)
        for r in ((0, 1, 2, 3) if k == 3 else (8,)):      # binnenste lussen achter de lippenrand langs: vloeiende U en nette mondhoek
            b = max(3-r, 0); w_ = 1-e; dy = np.where(up, .0035, -.0035)*b*w_ if k == 3 else 0*x; o_ = (h.v[R[r]]-h.v[R[k]])*[1, 0, 1]*w_[:, None]+np.c_[-np.sign(x)*.012*b*e, dy, -.020*b*e-.004*b]; C.append(p[R[r]]); V.append(p[R[k]]+d+o_-p[R[r]])
    C, V = np.concatenate(C), np.concatenate(V); hv = np.unique(h.fv); o = p[R[8]]; t = np.sqrt(((p[hv][:, None]-o[None])**2).sum(2)).min(1); q = p[hv]-m; far = hv[(t > .24) & (t < .60) & (q[:, 2] > -.75)]
    nose = hv[(np.abs(q[:, 0]) < .23) & (q[:, 1] > .195) & (q[:, 1] < .5)]; pick = lambda i, n: i[np.linspace(0, len(i)-1, min(n, len(i))).astype(int)]; an = np.r_[pick(far, 150), pick(nose, 70)]
    _, i = np.unique(C.round(5), axis=0, return_index=True); C, V = C[i], V[i]; f = RBFInterpolator(np.r_[C, p[an]], np.r_[V, np.zeros((len(an), 3))], kernel='linear', smoothing=1e-5)
    def fix(P, pin=None):
        q = P-m; k = (np.abs(q[:, 0]) < .95) & (q[:, 1] > -.95) & (q[:, 1] < .5) & (q[:, 2] > -.75); o = np.zeros_like(P); t = np.full(len(P), 9.); t[k] = np.sqrt(((P[k][:, None]-p[R[8]][None])**2).sum(2)).min(1); k &= t < .5; o[k] = f(P[k])*np.clip((.5-t[k])/.2, 0, 1)[:, None]; return o
    dD = fix(h.v0+D*w); M2 = M+(h.S@dD)/w;      # op het basismesh; de verfijning maakt er gladde lippen van
    p2 = h.v+M2*w
    # neus-lippenplooi en bolle wang, op het verfijnde hoofd
    K = np.array(L['plooi']); g = np.concatenate([np.stack([np.linspace(a, b, 12) for a, b in zip(K[i], K[i+1])], 1) for i in range(len(K)-1)]); z = p2-m; ax, k = np.c_[np.abs(z[:, 0]), z[:, 1]], (z[:, 2] > -.62) & (np.abs(z[:, 0]) > .1) & (np.abs(z[:, 1]) < .6); d = np.sqrt(((ax[k][:, None]-g[None])**2).sum(2)); i = d.argmin(1); d = d.min(1)
    T = np.gradient(g, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); side = (ax[k]-g[i])@np.eye(2); out_ = (side[:, 0]*-T[i][:, 1]+side[:, 1]*T[i][:, 0]); fade = np.interp(i/len(g), [0, .12, .55, 1], [.35, 1, .9, 0]); sg = np.sign(out_)
    n_ = H.normals(p2, h.fv)[k]; amp = -.026*np.exp(-(d/.026)**2)*fade + np.where(sg > 0, .030*np.exp(-((d-.085)/.075)**2), 0)*np.interp(i/len(g), [0, .3, .8, 1], [1, 1, .5, 0]); M2[k] += n_*amp[:, None]*L.get('plooikracht', 1)/w; return D+dD/w, M2


def apply(v, S, w=1.0):
    """veld op alle punten van hoofd en hals; oogbollen verschuiven als geheel."""
    C, a, r = (np.array(S[k]) for k in ('C', 'a', 'r')); m = v[:, 1] > C[:, 1].min()-.8; o = v.copy(); o[m] += field(v[m], C, a, r)*w; return o


if __name__ == '__main__':
    marco.SNAP = None; b, LM, heads = F.fitted(only=True); v = marco.body(b); C, a, r, cam, C0 = solve(b, v, LM, heads)
    json.dump(dict(C=C.round(4).tolist(), a=a.round(4).tolist(), r=r.round(3).tolist(), cam=cam.round(4).tolist(), C0=C0.round(4).tolist()), open(OUT, 'w')); print('->', OUT)
