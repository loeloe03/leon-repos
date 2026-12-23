"""Hoofd: huidtexture, haar- en baardkaarten, wenkbrauwen, wimpers, ogen, tanden."""
import os
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
import human as H
from raster import bake, pad, fbm, vnoise, smooth, normalmap
from pack import tri, weld_uv

A = os.environ.get('MH_ASSETS', '')
HEADUV = (0.636, 0.144, 1.0, 0.823)       # uitsnede (u0,v0,u1,v1) van het hoofd in de MakeHuman-uv


def srgb(h): return np.array([int(h[i:i+2], 16) for i in (1, 3, 5)]) / 255.


def sample(img, uv):
    h, w = img.shape[:2]; x = np.clip(uv[..., 0]*w-.5, 0, w-1); y = np.clip((1-uv[..., 1])*h-.5, 0, h-1)
    return np.stack([ndi.map_coordinates(img[..., k], [y, x], order=3, mode='nearest', prefilter=True) for k in range(img.shape[2])], -1)


def island(base, body, uvpt):
    """faces van het uv-eiland dat het dichtst bij uvpt ligt."""
    import scipy.sparse as sp, scipy.sparse.csgraph as cg
    ft = base.ft; e = np.concatenate([ft[body][:, [i, (i+1) % 4]] for i in range(4)]); n = len(base.vt)
    _, l = cg.connected_components(sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), False)
    c = base.vt[ft].mean(1); d = np.where(body, np.hypot(c[:, 0]-uvpt[0], c[:, 1]-uvpt[1]), 9)
    return body & (l[ft[:, 0]] == l[ft[np.argmin(d), 0]])


class Head:
    def __init__(s, base, v, W, seed=1):
        """v: rustvertices (dm). W: gewichten."""
        s.b, s.v, s.W = base, v, W; s.rng = np.random.default_rng(seed)
        body = base.groups == 'body'
        J = base.rig['joints']; jp = lambda n: v[J[n]].mean(0)
        s.eyeL, s.eyeR = jp('eye.L____head'), jp('eye.R____head'); s.eye = (s.eyeL + s.eyeR)/2
        s.sel = island(base, body, (0.8, 0.5))
        s.fv, s.ft = base.fv[s.sel], base.ft[s.sel]
        s.N = H.normals(v, base.fv[body])
        f = v[np.unique(s.fv)]
        s.top = f[:, 1].max()
        # vaste topologie: neuspunt en kin als vertexnummers op de neutrale basismesh bepalen
        i = np.unique(s.fv); q = base.v[i]; e0 = base.v[J['eye.L____head']].mean(0); m0 = (np.abs(q[:, 0]) < .02) & (q[:, 1] < e0[1]) & (q[:, 1] > e0[1]-.55)
        s.nose = v[i[m0][np.argmax(q[m0][:, 2])]]; s.nose = np.array([s.nose[0], getattr(base, '_nosey', s.nose[1]), s.nose[2]]); jt = base.v[J['jaw____tail']][0]; m1 = (np.abs(q[:, 0]) < .02) & (np.abs(q[:, 1]-jt[1]-.18) < .12)
        s.chin = v[i[m1][np.argmax(q[m1][:, 2])]].copy(); s.chin[1] = v[J['jaw____tail']][0][1]+.15; s.browh = .078; m2 = (np.abs(q[:, 0]) < .02) & (q[:, 1] < base.v[i[m0][np.argmax(q[m0][:, 2])], 1]-.06) & (q[:, 1] > base.v[i[m0][np.argmax(q[m0][:, 2])], 1]-.24)
        s.subn = (v[i[m2][np.argmin(q[m2][:, 2])], 1]-s.nose[1])/(s.eye[1]-s.chin[1])       # neusbasis
        s.u = s.eye[1] - s.chin[1]                           # maat: oog-kin
        s.C = np.array([0, s.eye[1] + .12*s.u, s.eye[2] - .82*s.u])   # middelpunt schedel
        s.fv0, s.ft0, s.v0, s.N0 = s.fv, s.ft, v, s.N; s.refine(); s.uv = (s.vt - [HEADUV[0], HEADUV[1]]) / [HEADUV[2]-HEADUV[0], HEADUV[3]-HEADUV[1]]
        if getattr(base, '_lids', None): import eyes; eyes.measure(base, s.v, s.fv)

    def refine(s):
        """één stap Catmull-Clark voor gladde contouren, bijgesteld zodat de opgemeten punten op hun plaats blijven.
        De randen (hals, oogkas, mond) liggen vast, dus er ontstaat geen kier. S: posities, L: gewone middeling (gewichten, ao)."""
        import scipy.sparse as sp
        F, T = s.fv, s.ft; nv, nt, m = len(s.v), len(s.b.vt), len(F); fi = np.repeat(np.arange(m), 4); I = sp.identity(nv, format='csr')
        def edges(F, n):
            a = np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1); u, ei, cnt = np.unique(a[:, 0]*n+a[:, 1], return_inverse=True, return_counts=True); return u//n, u % n, ei.reshape(m, 4), cnt
        ea, eb, ei, cnt = edges(F, nv); ne = len(ea); bd = cnt == 1; pin = np.ones(nv, bool); pin[np.unique(F)] = False; pin[ea[bd]] = pin[eb[bd]] = True; e_ = np.arange(ne)
        Fp = sp.csr_matrix((np.full(4*m, .25), (fi, F.ravel())), shape=(m, nv)); M = sp.csr_matrix((np.full(2*ne, .5), (np.r_[e_, e_], np.r_[ea, eb])), shape=(ne, nv))
        EF = sp.csr_matrix((1/cnt[ei.ravel()], (ei.ravel(), fi)), shape=(ne, m))@Fp; Ep = sp.diags(np.where(bd, 1., .5))@M+sp.diags(np.where(bd, 0., .5))@EF
        n = np.maximum(np.bincount(F.ravel(), minlength=nv), 1); Q = sp.csr_matrix((1/n[F.ravel()], (F.ravel(), fi)), shape=(nv, m))@Fp; k = np.maximum(np.bincount(np.r_[ea, eb], minlength=nv), 1); R = sp.csr_matrix((1/k[np.r_[ea, eb]], (np.r_[ea, eb], np.r_[e_, e_])), shape=(nv, ne))@M
        Vp = sp.diags(np.where(pin, 0, 1/n))@(Q+2*R)+sp.diags(np.where(pin, 1., (n-3)/n)); C = I
        for _ in range(4): C = C+.9*(I-Vp@C)
        s.S = sp.vstack([Vp@C, Ep@C, Fp@C]).tocsr(); s.L = sp.vstack([I, M, Fp]).tocsr(); s.pin = np.r_[pin, bd, np.zeros(m, bool)]
        q = lambda F, ei, a, b: np.concatenate([np.stack([F[:, j], a+ei[:, j], b+np.arange(m), a+ei[:, j-1]], 1) for j in range(4)])
        ta, tb, ti, _ = edges(T, nt); s.fv = q(F, ei, nv, nv+ne); s.ft = q(T, ti, nt, nt+len(ta)); s.vt = np.concatenate([s.b.vt, (s.b.vt[ta]+s.b.vt[tb])/2, s.b.vt[T].mean(1)]); s.v, s.N = s.lift(s.v, s.N)

    def lift(s, V, N):
        """posities en normalen van het basismesh -> verfijnd hoofd."""
        v = s.S@V; n = H.normals(v, s.fv); m = s.L@N; m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9); n[s.pin] = m[s.pin]; return v, n

    def notear(s, p):
        if not hasattr(s, '_ear'):
            w = sum(np.linalg.norm(s.b.target(f'ears/{c}-ear-wing-incr'), axis=1) for c in 'lr'); w[13380:] = 0; q = s.L@w; q[:len(w)] = np.maximum(q[:len(w)], w); s._ear = cKDTree(s.v[q > .22*w.max()])
        q = p.reshape(-1, 3); d = s._ear.query(q, distance_upper_bound=.2, workers=4)[0]; return smooth(.030, .075, np.minimum(d, .2)).reshape(p.shape[:-1])

    def ang(s, p):
        d = p - s.C; az = np.degrees(np.arctan2(np.abs(d[..., 0]), d[..., 2])); el = np.degrees(np.arctan2(d[..., 1], np.hypot(d[..., 0], d[..., 2])))
        return az, el

    # -- maskers in 3D ------------------------------------------------------
    def hairmask(s, p, line, soft=5.0):
        """line: [(azimut, elevatie)...] haargrens; >0.5 = behaard."""
        az, el = s.ang(p); a, e = np.array(line).T
        w = 1.5*vnoise(p, 6, 5) + 1.2*vnoise(p, 17, 6)
        return smooth(-soft, soft, el - np.interp(az, a, e) + w)*s.notear(p)

    BEARDLINE = None

    def beardmask(s, p, moust=1.0, cheek=0.0, neck=0.0, kin=None):
        u = s.u; x = np.abs(p[..., 0]) / u; y = (p[..., 1] - s.nose[1]) / u; z = (p[..., 2] - s.eye[2]) / u
        yc = (s.chin[1]-s.nose[1])/u
        n = .02*vnoise(p, 7, 3) + .012*vnoise(p, 19, 4)
        # bovengrens: langs de kaak omhoog naar een smalle bakkebaard voor het oor
        topx = np.interp(x + n, [0, .19, .25, .33, .42, .48, .53, .60], [-.43, -.41, -.24, -.23, -.17, -.05, .20, .70])
        topz = np.interp(z + n, [-.66, -.52, -.44, -.36, -.20, 0, .2], [.75, .55, .10, -.06, -.17, -.24, -.30])
        top = np.minimum(topx, topz) + cheek; soft = np.interp(x, [.2, .4, .5], [.05, .10, .07])
        jaw = smooth(soft*1.1, -soft*1.6, y + n*1.6 - top)
        under = smooth(yc-.36-neck, yc-.10-neck, y + n*2)                 # hals schoon
        jaw = jaw*under*smooth(-.735, -.655, z + n*1.5 + .16*np.clip(-y-.05, 0, .3))
        ym = (s.mouth[1]-s.nose[1])/u
        # snor: tussen neus en bovenlip, loopt om de mondhoek heen
        mt = np.interp(x, [0, .05, .12, .20, .27, .32], [.55, .62, .66, .62, .50, .30]); y0, y1 = ym+.030, s.subn       # onderkant bij de lip, bovenkant een deel van de weg naar de neus
        yt = y0+(y1-y0)*mt; mo = (z > -.5)*smooth(.315, .25, x+n)*smooth(ym+.012, ym+.040, y)*smooth(yt+.035, yt-.030, y+n*.6)*np.interp(x, [0, .035, .10, .22, .30], [.40, .52, .82, 1, .9])
        side = (z > -.5)*smooth(.215, .235, x+n)*smooth(.33, .29, x+n)*smooth(-.12, -.16, y)*smooth(ym-.25, ym-.05, y)*.9
        # kale plek naast de onderlip, sikje eronder
        lipd = np.hypot(x/.225, (y-ym+.012)/.085); nolip = smooth(.95, 1.18, lipd)
        bare = 1 - .65*np.exp(-((x-.12)/.05)**2 - ((y-ym+.115)/.035)**2)
        if s.BEARDLINE is not None:      # gemeten rand: eronder vol, erboven alleen een waas
            yb = np.interp(x, *np.array(s.BEARDLINE).T); jaw = jaw*np.maximum(.30+.70*smooth(.075, -.075, y+n*2-yb), smooth(-.40, -.48, z))
        if kin is not None:      # alleen een dun boogje langs de onderrand van de kin en een plukje onder de lip
            yk = (y-yc); ed = np.interp(x, [0, .08, .16, .23, .30], [.055, .058, .085, .150, .235]); jaw = kin*np.exp(-((yk+n*1.5-ed)/.050)**2)*smooth(.29, .20, x+n)*(z > -.6)+kin*.55*np.exp(-(x/.07)**2-((y-ym+.150)/.035)**2)*(z > -.6); side = side*0; bare = 1
        return np.clip(np.maximum(jaw*bare, np.maximum(mo, side)*moust)*nolip, 0, 1)*s.notear(p)

    BROW = None      # gemeten middellijn [(x, y)] t.o.v. het oog, in u
    BROWW = ([-.17, -.10, .05, .14, .20], [.028, .036, .035, .026, .011])

    def browc(s, bx):
        if s.BROW is not None: return np.interp(bx, *np.array(s.BROW).T)-s.browh
        return .045*(np.minimum(bx, .07)+.02) - .42*np.maximum(bx-.07, 0)**1.25

    def find_mouth(s, skin):
        """mond = roodste zone in de basistexture."""
        vi = np.unique(np.c_[s.fv.ravel(), s.ft.ravel()], axis=0); c = sample(skin, s.vt[vi[:, 1]]); p = s.v[vi[:, 0]]
        r = c[:, 0] - (c[:, 1]+c[:, 2])/2
        m = (np.abs(p[:, 0]) < .3) & (p[:, 1] < s.nose[1]-.12) & (p[:, 1] > s.chin[1]+.1) & (p[:, 2] > s.nose[2]-.55*s.u)
        q = p[m]; w = np.maximum(r[m]-np.quantile(r[m], .6), 0)+1e-6
        s.mouth = (q*w[:, None]).sum(0)/w.sum()

    def lipmask(s, p, z):
        """lippenrood: binnen de echte rand van de lippen (lus 8 rond de mond), met een zachte overgang."""
        import likeness
        import shapely
        r = s.v0[likeness.rings(s)[8]][:, :2]; o = np.zeros(p.shape[:-1], np.float32); b = (np.abs(p[..., 0]) < np.abs(r[:, 0]).max()+.05) & (p[..., 1] > r[:, 1].min()-.05) & (p[..., 1] < r[:, 1].max()+.05) & (z > -.55); q = p[b][:, :2]
        n = len(r); g = np.concatenate([r+(np.roll(r, -1, 0)-r)*t for t in np.linspace(0, 1, 8)[:-1]]); d = cKDTree(g).query(q)[0]*np.where(shapely.contains_xy(shapely.Polygon(r), q[:, 0], q[:, 1]), 1, -1); w = .006*vnoise(p[b], 9, 71); o[b] = smooth(-.008, .016, d+w); return o

    # -- huid ---------------------------------------------------------------
    def skin(s, skinfile, tint=(1, 1, 1), sat=1.0, beard=None, beardcol='#4a3422', beardamt=.8, hair=None, haircol='#2b1d14',
             flush=.5, wrinkles=.3, brow='#33231a', lip=(1, 1, 1), res=(1024, 1792), stubble=1.0, darkeye=.25, oren=0.):
        im = np.asarray(Image.open(f'{A}/skins/{skinfile}').convert('RGB')).astype(np.float32)/255
        s.find_mouth(im)
        key, vi, ti = weld_uv(s.fv, s.ft); T = tri(key)
        at = np.c_[s.v[vi], s.N[vi], s.vt[ti]]
        P, mask = bake(s.uv[ti], T, at, res); p, n, uv = P[..., :3], P[..., 3:6], P[..., 6:8]
        c = np.zeros(p.shape, np.float32); c[mask] = sample(im, uv[mask]); c = np.clip(c, 0, 1)
        g = c.mean(-1, keepdims=True); c = np.clip(g + (c-g)*sat, 0, 1) * np.array(tint)
        u = s.u; x = np.abs(p[..., 0])/u; y = (p[..., 1]-s.nose[1])/u; z = (p[..., 2]-s.eye[2])/u
        ey = (s.eye[1]-s.nose[1])/u; ex = abs(s.eyeL[0])/u; ym = (s.mouth[1]-s.nose[1])/u
        face = smooth(-.75, -.45, z)
        # vlekkerigheid, blosjes, poriën
        mo = fbm(p, 2.2, 5, 11); mo2 = fbm(p, 6, 4, 23)
        c *= (1 + .05*mo[..., None]*np.array([.6, 1.1, 1.1]) + .03*mo2[..., None])
        blush = np.exp(-((x-.36)/.17)**2 - ((y-.06)/.17)**2)*.9 + np.exp(-(x/.13)**2-((y-.02)/.11)**2)*.8
        blush += .6*np.exp(-((x-1.0)/.25)**2)*(z < -.5)
        c *= 1 - (blush*flush*face_or(face, x))[..., None]*np.array([.0, .16, .13])
        if oren: s.notear(s.v[:9]); q = np.full(x.shape, 9.); q[mask] = s._ear.query(p[mask], distance_upper_bound=.3, workers=4)[0]; c *= 1 - (oren*smooth(.07, .0, q))[..., None]*np.array([.02, .26, .26])
        l = getattr(s.b, '_lids', None); near = np.zeros_like(x)
        if l:       # huid rond de oogopening, op de echte ooglidranden
            qx, qy = np.abs(p[..., 0])-l['c'][0], p[..., 1]-l['c'][1]; U, L = l['U'], l['L']; yu, yl = np.interp(qx, U[:, 0], U[:, 1]), np.interp(qx, L[:, 0], L[:, 1]); du, dl = qy-yu, yl-qy
            zf = (p[..., 2] > l['c'][2]-.12)*1.; ends = smooth(U[0, 0]-.05, U[0, 0]+.01, qx)*smooth(U[-1, 0]+.06, U[-1, 0]-.01, qx)*zf
            eyed = np.exp(-(np.maximum(du, 0)/.10)**2)*(du > -.02)*.8 + np.exp(-(np.maximum(dl, 0)/.085)**2)*(dl > -.02)*.75; inner = 1+.55*np.exp(-((qx-U[0, 0])/.06)**2); c *= 1 - darkeye*(np.clip(eyed, 0, 1)*inner*ends)[..., None]*np.array([.50, .74, .62])
            sock = smooth(-.01, .06, du)*smooth(.30, .10, du)*smooth(U[0, 0]-.16, U[0, 0]-.02, qx)*smooth(U[-1, 0]+.06, U[-1, 0]-.10, qx)*zf*(1+.7*np.exp(-((qx-U[0, 0]+.02)/.09)**2)); c *= 1 - darkeye*.55*np.clip(sock, 0, 1.6)[..., None]*np.array([.55, .78, .74]); s.crease = np.exp(-((du-.052-.10*np.maximum(qx, 0)**2*4)/.009)**2)*ends*smooth(U[0, 0], U[0, 0]+.05, qx); c *= 1 - .34*s.crease[..., None]*np.array([.8, 1, 1])
            lash = np.exp(-(np.maximum(du-.001, 0)/.011)**2)*(du > -.03)*smooth(U[0, 0]-.004, U[0, 0]+.04, qx)*ends; c = c*(1-.80*lash[..., None]) + .80*lash[..., None]*srgb('#2a1c16')
            wat = smooth(.007, .001, dl)*(dl > -.05)*ends; c = c*(1-.72*wat[..., None]) + .72*wat[..., None]*srgb('#94594d'); low = np.exp(-((dl-.014)/.009)**2)*ends*smooth(-.06, .06, qx); c = c*(1-.34*low[..., None]) + .34*low[..., None]*srgb('#3a261d')
            bag = np.exp(-((dl-.085)/.016)**2)*ends*smooth(-.17, -.06, qx)*smooth(.14, .02, qx); s.bag = bag; c *= 1 - .10*bag[..., None]*np.array([.7, 1, 1]); near = np.maximum(np.exp(-(np.maximum(du, 0)/.05)**2)*(du > -.02), np.exp(-(np.maximum(dl, 0)/.04)**2)*(dl > -.02))*ends
        pore = fbm(p, 60, 2, 31); c *= 1 + .035*pore[..., None]
        fre = vnoise(p, 38, 77); c *= 1 - (smooth(.72, .95, fre)*.10*face)[..., None]*np.array([.6, 1, 1.2])
        # lippen
        lipm = s.lipmask(p, z); lr = np.clip(c*np.array([1.02, .70, .71])*np.array(lip), 0, 1); lr = lr*(1-.10*np.exp(-((p[..., 1]-s.mouth[1])/.022)**2)[..., None]); c = c*(1-lipm[..., None]*.80) + lipm[..., None]*.80*lr
        h = pore*.75 + .9*fbm(p, 24, 3, 41) + .5*vnoise(p, 85, 15) + lipm*1.1*vnoise(p*np.array([1, .12, .3]), 62, 9)
        # voorhoofdrimpels, kraaienpootjes
        wr = np.zeros_like(x)
        for k, (yy, amp) in enumerate([(ey+.33, 1), (ey+.42, .9), (ey+.51, .7), (ey+.60, .45)]):
            yy = yy + .018*np.sin(x*9+k) + .02*vnoise(p, 2.5, 50+k) - .10*(x-.2)**2
            wr += amp*np.exp(-((y-yy)/.011)**2)*smooth(.52, .3, x)
        for k in range(3):
            a = np.radians(-24+22*k); xx, yy = x-ex-.150, y-ey+.02
            r, tt = xx*np.cos(a)+yy*np.sin(a), -xx*np.sin(a)+yy*np.cos(a); wr += .6*np.exp(-(tt/.007)**2)*smooth(0, .03, r)*smooth(.13, .05, r)
        nl = np.interp(y, [ym-.12, ym, ym+.10, .02, .08], [.315, .305, .27, .185, .15]); fold = np.exp(-((x-nl)/.013)**2)*smooth(ym-.14, ym-.02, y)*smooth(.07, .0, y)*face
        h -= fold*1.6; c *= 1 - .10*fold[..., None]*np.array([.7, 1, 1]); h -= (s.crease*3.2 + s.bag*1.1) if l else 0
        wr *= wrinkles*face; h -= wr*5.5; c *= 1 - .13*wr[..., None]*np.array([.7, 1, 1])
        dark = lambda c, m, col: c*(1-m[..., None]) + m[..., None]*srgb(col)
        # wenkbrauw-ondertoon
        by = ey + s.browh; bx = x - ex
        bw = np.interp(bx, *s.BROWW); bc = by + s.browc(bx)
        bm = smooth(1.25, .6, np.abs(y-bc)/bw)*smooth(-.215, -.13, bx)*smooth(.235, .16, bx)*(z > -.45)
        s.browm = bm; c = dark(c, bm*.30*(.7+.3*vnoise(p, 40, 3)), brow)
        # haar en baard
        if hair is not None:
            hm = s.hairmask(p, hair, 6); st = .75+.25*vnoise(p*np.array([1, .5, 1]), 55, 8)
            c = dark(c, np.clip(hm*st*.93, 0, 1), haircol); h = h*(1-hm)
        if beard is not None:
            bm = s.beardmask(p, **beard)
            dots = vnoise(p*np.array([1, .45, 1]), 66, 12)*.5 + vnoise(p, 95, 13)*.5
            m = np.clip(bm*(.50+.55*dots*stubble)*beardamt + .10*smooth(0, .3, bm), 0, .95); c = dark(c, m, beardcol); h += bm*dots*1.5
        c, h = np.clip(c, 0, 1), h
        out = pad(np.dstack([c, h, s.notear(p)]), mask); s.c = out[..., :3]; s.h = out[..., 3]; s.earfree = out[..., 4]
        s.nm = normalmap(ndi.gaussian_filter(s.h, .7), .9)
        s.rough = None
        return s

    def strokes(s, density, flow, n, length, amt=.6, wid=.8, seed=0, lift=0):
        """schildert losse haartjes in uv-ruimte; geeft een dekkingskaart 0..1 terug."""
        rng = np.random.default_rng(seed); H_, W_ = s.c.shape[:2]; 
        fa, fb = s.fv, s.ft; T = np.concatenate([fa[:, [0, 1, 2]], fa[:, [0, 2, 3]]]); U = np.concatenate([fb[:, [0, 1, 2]], fb[:, [0, 2, 3]]])
        a, b, c = (s.v[T[:, k]] for k in range(3)); ar = np.linalg.norm(np.cross(b-a, c-a), axis=1); D = np.clip(density((a+b+c)/3), 0, 1)
        w = ar*(D+.02*(D > 0)); k = rng.choice(len(T), n, p=w/w.sum()); r = rng.random((n, 2)); m = r.sum(1) > 1; r[m] = 1-r[m]
        P = a[k] + r[:, :1]*(b-a)[k] + r[:, 1:]*(c-a)[k]; ok = rng.random(n) < density(P); k, r, P = k[ok], r[ok], P[ok]
        px = s.uv*[W_, -H_] + [0, H_]; A, B, C = px[U[k, 0]], px[U[k, 1]], px[U[k, 2]]
        E1, E2 = (b-a)[k], (c-a)[k]; d = flow(P, np.cross(E1, E2)/np.maximum(ar[k][:, None], 1e-9)); L = length(P)
        d = d + rng.normal(0, .22, d.shape); G = np.stack([(E1*E1).sum(1), (E1*E2).sum(1), (E2*E2).sum(1)], 1); y1, y2 = (d*E1).sum(1), (d*E2).sum(1)
        det = np.maximum(G[:, 0]*G[:, 2]-G[:, 1]**2, 1e-12); q1, q2 = (G[:, 2]*y1-G[:, 1]*y2)/det, (G[:, 0]*y2-G[:, 1]*y1)/det
        duv = (q1[:, None]*(B-A) + q2[:, None]*(C-A))*L[:, None]; o = A + r[:, :1]*(B-A) + r[:, 1:]*(C-A)
        lp = np.linalg.norm(duv, axis=1); keep = lp < 60; o, duv = o[keep], duv[keep]; bend = rng.normal(0, .12, len(o)); st = rng.uniform(.5, 1, len(o))
        cov = np.zeros((H_, W_), np.float32); ns = 16
        for t in np.linspace(0, 1, ns):
            q = o + duv*t + np.stack([-duv[:, 1], duv[:, 0]], 1)*(bend*t*t)[:, None]; ww = wid*(1-.6*t)
            xi, yi = np.floor(q[:, 0]).astype(int), np.floor(q[:, 1]).astype(int)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    X, Y = xi+dx, yi+dy; g = np.exp(-((X+.5-q[:, 0])**2 + (Y+.5-q[:, 1])**2)/(2*(.42*ww+.12)**2))*st*.42
                    m = (X >= 0) & (X < W_) & (Y >= 0) & (Y < H_); np.add.at(cov, (Y[m], X[m]), g[m])
        return (1-np.exp(-cov))*amt*s.earfree

    def paint(s, cov, col, bump=1.5):
        s.c = s.c*(1-cov[..., None]) + cov[..., None]*srgb(col); s.h = s.h + cov*bump; s.nm = normalmap(ndi.gaussian_filter(s.h, .7), .9)

    def mesh(s):
        key, vi, ti = weld_uv(s.fv, s.ft)
        return dict(vi=vi, f=key, uv=s.uv[ti])

    def sheen(s, p, line, beard=None):
        """kleur + alfa per vertex: onder het haar geen hemelglans en wat donkerder."""
        m = s.hairmask(p, line, 8); b = s.beardmask(p, **beard)*.85 if beard else 0; return np.c_[np.repeat(1-.35*m[:, None], 3, 1), 1-.95*np.maximum(m, b)]

    def innermouth(s, src):
        """binnenkant van de lippen donker en rood (vertexkleur)."""
        import likeness
        R = likeness.rings(s); w = np.zeros(len(s.v0)); w[R[:2].ravel()] = 1; w[R[2]] = .60; c = int(np.argmin(s.v0[R[3], 0])); n_ = R.shape[1]; w[R[:4][:, [0, 1, n_-1, c-1, c, c+1]].ravel()] = 1; k = np.clip(s.L@w, 0, 1)[src][:, None]; return 1-k*np.array([.72, .86, .86])

    # -- haarkaarten --------------------------------------------------------
    def roots(s, count, density):
        T = tri(s.fv); a, b, c = s.v[T[:, 0]], s.v[T[:, 1]], s.v[T[:, 2]]
        ar = np.linalg.norm(np.cross(b-a, c-a), axis=1)*np.clip(density((a+b+c)/3), 0, 1)
        k = s.rng.choice(len(T), count*4, p=ar/ar.sum()); r = s.rng.random((count*4, 2)); fl = r.sum(1) > 1; r[fl] = 1-r[fl]
        w = np.c_[1-r.sum(1), r]; P = (s.v[T[k]]*w[..., None]).sum(1); N = (s.N[T[k]]*w[..., None]).sum(1)
        ok = s.rng.random(len(P)) < density(P)**1.5
        # dunne uit voor gelijkmatige spreiding
        P, N = P[ok], N[ok]; t = cKDTree(P); keep = np.ones(len(P), bool); rad = 0.55*np.sqrt(ar.sum()/2/count)
        for i in range(len(P)):
            if keep[i]:
                for q in t.query_ball_point(P[i], rad):
                    if q > i: keep[q] = False
        P, N = P[keep][:count], N[keep][:count]
        return P, N/np.linalg.norm(N, axis=1, keepdims=True)

    def strands(s, P, N, flow, length, segs=5, lift=.5, grav=0., wob=.25, stiff=.55, clear=.02, seed=0, curl=0, turns=1.2):
        """integreert kaarten langs een stromingsveld; geeft (n,segs+1,3) en schedelnormalen."""
        vi = np.unique(s.fv); tr = cKDTree(s.v[vi]); sn = s.N[vi]; sv = s.v[vi]
        L = length(P)/segs; X = [P - N*.015]; nn = [N]; lf = lift(P)[:, None] if callable(lift) else lift; d = N*lf + flow(P, N)*(1-lf); d /= np.linalg.norm(d, axis=1, keepdims=True)
        ph = s.rng.random((len(P), 3))*9
        for k in range(segs):
            p = X[-1] + d*L[:, None]
            _, q = tr.query(p); h = ((p-sv[q])*sn[q]).sum(1); need = clear*(k+1)**.8 - h
            p = p + sn[q]*np.maximum(need, 0)[:, None]; X.append(p); nn.append(sn[q])
            t = flow(p, sn[q]); w = np.stack([vnoise(p*.9+ph*.35, 3.0, seed+20+a) for a in range(3)], -1)
            d = d*stiff + t*(1-stiff) + w*wob + np.array([0, -1., 0])*(grav(p)[:, None] if callable(grav) else grav); d /= np.linalg.norm(d, axis=1, keepdims=True)
        X, nn = np.stack(X, 1), np.stack(nn, 1); e = np.diff(X, axis=1); e /= np.linalg.norm(e, axis=2, keepdims=True)+1e-9; ok = (s.notear(X.reshape(-1, 3)).reshape(X.shape[:2]).min(1) > .75) & ((e[:, 1:]*e[:, :-1]).sum(2).min(1) > .1); X, nn, P = X[ok], nn[ok], P[ok]; s.kept = ok
        if curl:    # golvende lokken: buurstrengen delen hun fase
            d = np.gradient(X, axis=1); d /= np.linalg.norm(d, axis=2, keepdims=True)+1e-9; sd = np.cross(d, nn); t = np.linspace(0, 1, segs+1)[None, :, None]
            f = (vnoise(P, 2.6, seed+61)*5 + vnoise(P, 7, seed+62)*1.5)[:, None, None]; k = (turns*(1+.4*vnoise(P, 3.1, seed+63)))[:, None, None]*2*np.pi; amp = curl*(length(P)/.45)[:, None, None]*t**.8
            X = X + amp*(np.sin(f+k*t)-np.sin(f))*sd + amp*.8*np.maximum(np.cos(f+k*t)-np.cos(f), -.2)*nn
        return X, nn

    def cards(s, X, NN, width, tex=(0, 1), taper=.35, colvar=.25, rootdark=.45, twist=.6, nblend=.65, cols=4):
        """maakt van strengen een kaart-mesh: v, f, n, uv, kleur."""
        n, m = X.shape[:2]; width = np.broadcast_to(width, (len(s.kept),))[s.kept] if np.ndim(width) else np.full(n, width); d = np.gradient(X, axis=1); d /= np.linalg.norm(d, axis=2, keepdims=True)+1e-9
        side = np.cross(d, NN); side /= np.linalg.norm(side, axis=2, keepdims=True)+1e-9
        a = (s.rng.random((n, 1, 1))-.5)*2*twist; side = side*np.cos(a) + np.cross(d, side)*np.sin(a)
        t = np.linspace(0, 1, m)[None, :, None]; w = (np.asarray(width).reshape(-1, 1, 1))*(1 - (1-taper)*t**1.6)/2
        V = np.stack([X - side*w, X + side*w], 2)               # n,m,2,3
        cn = np.cross(side, d); cn *= np.sign((cn*NN).sum(2, keepdims=True)+1e-9)
        nr = NN*nblend + cn*(1-nblend); nr = nr + np.stack([-side, side], 2).transpose(2, 0, 1, 3)[0]*0
        Nn = np.stack([nr - side*.35, nr + side*.35], 2); Nn /= np.linalg.norm(Nn, axis=3, keepdims=True)
        c0 = s.rng.integers(0, cols, n); u0 = tex[0] + (tex[1]-tex[0])*c0/cols; u1 = u0 + (tex[1]-tex[0])/cols
        fl = s.rng.random(n) < .5; u0, u1 = np.where(fl, u1, u0), np.where(fl, u0, u1)
        uv = np.zeros((n, m, 2, 2)); uv[..., 0, 0] = u0[:, None]; uv[..., 1, 0] = u1[:, None]; uv[..., 1] = 1-np.linspace(0, 1, m)[None, :, None]
        shade = (1 - colvar + 2*colvar*s.rng.random((n, 1)))*(1 - rootdark*(1-t[..., 0])**1.5)
        col = np.repeat(shade[:, :, None, None], 2, 2)*np.ones(3); col = np.clip(col*.6, 0, 1)
        i = np.arange(n)[:, None]*m*2 + np.arange(m-1)[None]*2; F = np.stack([i, i+1, i+3, i+2], -1).reshape(-1, 4)
        return dict(v=V.reshape(-1, 3), f=F, n=Nn.reshape(-1, 3), uv=uv.reshape(-1, 2), c=col.reshape(-1, 3))


def fibers(s, P, N, flow, length, width, col, lift=.4, seed=0, wmax=.0050):
    """echte losse haartjes: per haar een smalle driehoek die in de shader naar de camera draait (tg = richting + halve breedte)."""
    rng = np.random.default_rng(seed); n = len(P); d = flow(P, N) + rng.normal(0, .22, P.shape); d = d*(1-lift) + N*lift*rng.uniform(.5, 1.4, (n, 1)); d /= np.linalg.norm(d, axis=1, keepdims=True); L = length(P)[:, None]
    w = np.clip(width/wmax*rng.uniform(.7, 1.3, n), 0, 1); V = np.stack([P-N*.006, P-N*.006, P+d*L], 1).reshape(-1, 3)
    c = np.asarray(col)[rng.integers(0, len(col), n)]**2.2*rng.uniform(.7, 1.35, (n, 1))     # lineaire kleur
    F = np.arange(n*3).reshape(-1, 3); nn = np.repeat(N + d*.25, 3, 0); nn /= np.linalg.norm(nn, axis=1, keepdims=True)
    tg = np.repeat(np.c_[d, np.zeros(n)], 3, 0); tg[0::3, 3] = -w; tg[1::3, 3] = w
    return dict(v=V, f=F, n=nn, tg=tg, c=np.clip(np.repeat(c, 3, 0)*np.tile([.8, .8, 1.25], n)[:, None]*FGAIN, 0, 1))


FGAIN = 3.0     # donkere haarkleuren benutten zo het hele 8-bits bereik; de shader deelt terug


def face_or(face, x): return np.maximum(face, (x > .6)*1.0)


def join(*ms):
    o = 0; r = {k: [] for k in ms[0]}
    for m in ms:
        for k in r: r[k].append(m[k] + o if k == 'f' else m[k])
        o += len(m['v'])
    return {k: np.concatenate(x) for k, x in r.items()}


def teeth(center, width, depth, h=.085, n=12, lower=False, arc=0., col=(.45, .375, .280)):
    """gebitsboog (dm) van losse, bolle tanden met afgeronde hoeken en een randje tandvlees. center = voorkant-midden bij de bijtrand."""
    size = np.array([.083, .064, .074, .069, .067, .100]) if not lower else np.array([.054, .060, .070, .070, .072, .100]); size = size*width/.55; tot = size.sum(); V, F, C = [], [], []; o = 0; nu, nv = 7, 9; up = -1 if lower else 1; rng = np.random.default_rng(5)
    def arch(t): a = t*1.45; return np.sin(a)*width*.5/np.sin(1.45), -depth*(1-np.cos(a))/(1-np.cos(1.45)), a
    for sg in (-1, 1):
        x = 0
        for k in range(n//2):
            w = size[k]; cx = x+w/2; x += w; px, pz, a = arch(cx/tot); hh = h*[1, .87, .98, .86, .80, .76][k]*rng.uniform(.97, 1.03); rot_ = rng.normal(0, .06)
            u, v = np.meshgrid(np.linspace(-1, 1, nu), np.r_[0, .03, .10, .25, .45, .68, .88, 1.0, 1.35]); gum = v > .99; hw = w*.5*np.where(gum, 1.03, (.985-.13*np.clip(v-.25, 0, 1)**1.5)*np.sqrt(np.clip(1-[.40, .60, .62, .42, .36, .30][k]*np.clip((.17-v)/.17, 0, 1)**2, 0, 1)))
            lx = u*hw; ly = v*hh+(1-v)**6*(.010*np.abs(u)**3+(.010*np.abs(u) if k == 2 else 0))+np.where((v > .8) & ~gum, .012*u*u-.004, 0)*hh/.12; lz = -.016*u*u-.012*np.abs(u)**6-.020*np.abs(v-.42)**1.8*(1-gum)-.012*gum-.012*(v < .01)
            ca, sa = np.cos(a+rot_), np.sin(a+rot_); P = np.stack([sg*(px+lx*ca+lz*sa), up*ly+arc*(cx/tot)**2+lx*arc*2*(cx/tot)/tot*.9, pz-lx*sa+lz*ca], -1).reshape(-1, 3)+center
            i = np.arange(nu*nv).reshape(nv, nu); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4); q = q[:, ::-1] if (sg > 0) == lower else q
            t = cx/tot; sh = (1-.80*t**1.35)*(1-.30*smooth(.55, 1., v))*(1-.55*np.abs(u)**6)*(.90+.10*smooth(0, .15, v))*rng.uniform(.96, 1.03); c = np.array(col)*sh.ravel()[:, None]*np.array([1, 1-.03*k**.5, 1-.07*k**.5]); c = np.where(gum.ravel()[:, None], np.array([.36, .125, .115])*(1-.6*t), c)
            V.append(P); F.append(q+o); C.append(c); o += nu*nv
    V = np.concatenate(V); F = np.concatenate(F); return dict(v=V, f=F, n=H.normals(V, F), uv=np.zeros((len(V), 2)), c=np.concatenate(C))


