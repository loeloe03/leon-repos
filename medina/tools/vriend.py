"""Een vriend nabouwen uit één foto. De meetpunten zelf staan in een eigen module (niet in de repo), hier staat alleen het gereedschap.
Zo'n module maakt een Vriend(...) aan; `python <naam>.py` past het gezicht en schrijft <naam>_face.json en <naam>_snap.json."""
import os, sys, json, numpy as np
from scipy.optimize import least_squares
import human as H, marco, fitface as F, likeness as LK

D_ = os.path.dirname(os.path.abspath(__file__))


class Vriend:
    def __init__(s, naam, punten, contour, fixed, base, lens, foto, lip, nose, eye, mond=None, pupil=.64, maat=.62, spier=3.0, **kw):
        """punten/contour in fotopixels; lens = (brandpunt, midden x, midden y) in fotopixels; mond: gemeten liplijnen van de lach."""
        s.naam, s.lip, s.nose, s.eye, s.mond, s.pupil, s.maat0, s.foto = naam, lip, nose, eye, mond, pupil, maat, foto; s.FACE, s.SNAP = (os.path.join(D_, f'{naam}_{k}.json') for k in ('face', 'snap'))
        a, b = np.array(punten['pupR'][:2]), np.array(punten['pupL'][:2]); s.K = K = 160/np.linalg.norm(b-a); m = (a+b)/2; s.X, s.Y = X, Y = (lambda x: (x-m[0])*K+456), (lambda y: (y-m[1])*K+902); s.base = base; s.lens_px = lens
        opt = lambda f, v: None if v is None else f(v)
        s.SET = dict(PTS={k: (X(x), Y(y), w) for k, (x, y, w) in punten.items()}, CONT=[(Y(y), opt(X, l), opt(X, r)) for y, l, r in contour], FIXED=fixed, base=dict(base, proportions=.35), lens=(lens[0]*K, X(lens[1]), Y(lens[2])), xhi={k: .01 for k in F.EXPR}, gewicht=.42, **kw)      # neutrale mond is teruggerekend, dus geen uitdrukking in de passing

    # ---- glad symmetrisch veld dat de overgebleven afwijkingen wegneemt, alleen in het vlak van de foto
    def veld(s, b, v, LM, heads, expr, cam, streng=34):
        J = b.rig['joints']; tg = lambda n: sum(b.target(n.replace('@', c)) for c in 'lr') if '@' in n else b.target(n); ex = sum(w*tg(k) for k, w in expr.items() if k[0] != '=')*b._scale
        at = lambda q, k: q[J['eye.L____head']].mean(0) if LM[k] == 'eL' else q[J['eye.R____head']].mean(0) if LM[k] == 'eR' else q[LM[k]]
        pair = lambda k: (at(v, k.replace('#', 'L'))+at(v, k.replace('#', 'R'))*[-1, 1, 1])/2; eye = pair('pup#'); u = eye[1]-at(v, 'chin')[1]; vb = v[heads]
        P = lambda x, y: vb[np.argmin(np.hypot(vb[:, 0]-x*u, vb[:, 1]-eye[1]-y*u)-.02*vb[:, 2])]
        pts = [(eye, .30), (pair('eye#o'), .24), (pair('eye#i'), .22), (P(.18, .20), .28), (P(.45, .18), .32), (pair('ala#'), .19), (pair('mou#'), .26), (P(.27, -.24), .32), (P(.48, -.30), .38), (P(.50, -.55), .38), (P(.40, -.75), .34), (P(.24, -.92), .32), (P(.58, .10), .42), (P(.52, .45), .48), (pair('ear#t'), .32), (pair('ear#o'), .32), (pair('ear#b'), .32)]
        mid = [(at(v, k)*[0, 1, 1], r) for k, r in (('nose', .20), ('sub', .17), ('lipT', .18), ('lipB', .22), ('chin', .34))]+[(P(0, .02), .22), (P(0, .5), .5)]
        C = np.array([p for p, _ in pts]+[p*[-1, 1, 1] for p, _ in pts]+[p for p, _ in mid]); R = np.array([r for _, r in pts]*2+[r for _, r in mid]); n, m = len(pts), len(mid); nk = 2*n+m
        coef = lambda p: np.r_[(a := np.c_[p[:2*n].reshape(n, 2), np.zeros(n)]), a*[-1, 1, 1], np.c_[np.zeros(m), p[2*n:nk], np.zeros(m)]]
        C0 = eye*[0, 1, 1]; s.C0 = C0; proj = s.proj
        ks = [k for k in s.SET['PTS'] if k not in ('top', 'browR', 'browL')]; U = np.array([s.SET['PTS'][k] for k in ks]); w = lambda q: np.exp(-(np.linalg.norm(q[:, None]-C[None], axis=2)/R)**2*1.4)
        A0 = np.array([at(v, k) for k in ks]); AE = np.array([at(v+ex, k) for k in ks]); WA = w(A0); WH = w(vb); he = (v+ex)[heads]; p = np.r_[np.zeros(nk), cam]; c0 = np.array(cam)
        rc = lambda c: np.r_[((proj(c, AE)-U[:, :2])*U[:, 2:]).ravel()/4, (c[:3]-c0[:3])/4]; p[nk:] = least_squares(rc, c0, x_scale=[10, 10, 10, 30, 20, 20]).x; c1 = p[nk:].copy()
        for _ in range(6):
            uv = proj(p[nk:], he+WH@coef(p)); sel = []
            for y, a, b_ in s.SET['CONT']:
                q = np.nonzero(np.abs(uv[:, 1]-y) < 9)[0]
                if len(q): sel += ([(q[np.argmin(uv[q, 0])], a)] if a is not None else [])+([(q[np.argmax(uv[q, 0])], b_)] if b_ is not None else [])
            j, x = np.array([t[0] for t in sel]), np.array([t[1] for t in sel])
            def res(p): a = coef(p); return np.r_[((proj(p[nk:], AE+WA@a)-U[:, :2])*U[:, 2:]).ravel()/4, (proj(p[nk:], he[j]+WH[j]@a)[:, 0]-x)/5, p[:nk]*streng, (p[nk:nk+3]-c1[:3])/1.5, (p[nk+3]-c1[3])/3]
            t = least_squares(res, p, bounds=(np.r_[np.full(nk, -.28), np.full(6, -np.inf)], np.r_[np.full(nk, .28), np.full(6, np.inf)]), x_scale=np.r_[np.full(nk, .05), 10, 10, 10, 30, 20, 20], max_nfev=12); p = t.x
        a = coef(p); print('kosten', round(t.cost, 1), 'camera', p[nk:].round(2)); print('rest (px, 0,4 mm)', {k: r for k, r in zip(ks, (proj(p[nk:], AE+WA@a)-U[:, :2]).round(1).tolist())}); return C, a, R, p[nk:], C0

    def _rot(s, c): return H.rot([0, 0, 1], c[2]) @ H.rot([1, 0, 0], c[1]) @ H.rot([0, 1, 0], c[0])
    def proj(s, c, q): f, cx, cy = s.SET['lens']; sc, tx, ty = c[3:]; q = (q-s.C0) @ s._rot(c).T; z = f/sc-q[:, 2]; return np.c_[cx+f*(q[:, 0]+(tx-cx)/sc)/z, cy-f*(q[:, 1]-(ty-cy)/sc)/z]

    def body(s, base, snap=True, shape=True):
        d = json.load(open(s.FACE)); J = base.rig['joints']; v = H.morph(base, **s.base, extra={**d['face'], **s.lip}, proportions=.35); e = lambda q: q[J['eye.L____head']].mean(0)[0]*2
        s0 = d.get('maat', s.maat0)/e(v)
        c = v[J['head____head']].mean(0); W, B = base.W, H.BI; n0 = v[J['neck01____head']].mean(0)[1]; w = np.clip(W[:, B['head']]+W[:, B['jaw']]+W[:, B['neck']]*np.clip((v[:, 1]-n0)/(c[1]-n0), 0, 1), 0, 1); w = np.where(w > .97, 1, w)
        k = (1+(s0-1)*w)[:, None]; base._scale = k; o = c+(v-c)*k; o[:, 1] -= w*(1-s0)*.35; base._hs0 = s0
        if snap and os.path.exists(s.SNAP): o = LK.apply(o, json.load(open(s.SNAP)))
        if shape: import eyes; o = marco.nose(base, o, s.nose); o = eyes.reshape(base, o, s.eye)
        return o

    def cam_view(s, b, v, cam):
        """de camera van de foto in meters t.o.v. de voeten, voor vergelijking in de browser."""
        yaw, pit, rol, sc, tx, ty = cam; f, cx, cy = s.SET['lens']; J = b.rig['joints']; e = s.C0; R = s._rot(cam); g = v[:13380, 1].min(); o = np.array([(tx-cx)/sc, -(ty-cy)/sc, -f/sc]); w = lambda q: (q-[0, g, 0])/10; c = e-R.T@o; t = c+R.T@[0, 0, -10.]
        return ','.join(f'{x:.5f}' for x in [*w(c), *w(t), *(R.T@[0, 1., 0]), np.degrees(2*np.arctan(s.foto[1]/2/s.lens_px[0]))])

    def lach(s, b, cam):
        """gemeten liplijnen op de foto -> (x, y) in dm t.o.v. het midden van de gesloten mond, op de diepte van de lachende lippen."""
        import head as HD
        v = s.body(b); b._v = v; h = HD.Head(b, v, b.W, seed=4); from PIL import Image; h.find_mouth(np.asarray(Image.open(os.environ['MH_ASSETS']+'/skins/young_caucasian_male/textures/young_lightskinned_male_diffuse.png').convert('RGB')).astype(np.float32)/255); m = h.mouth*[0, 1, 1]
        J = b.rig['joints']; e = s.C0; R = LK.rings(h); D = marco.morph_deltas(b)['smile']; q = (v+D)[R[3]]; o = np.argsort(np.abs(q[:, 0])); xz = np.abs(q[o, 0]), q[o, 2]; k = np.polyfit(xz[0]**2, xz[1], 1)
        f, cx, cy = s.SET['lens']; sc, tx, ty = cam[3:]; Rm = s._rot(cam); out = {}
        for n, L in s.mond.items():
            U = np.array([(s.X(x), s.Y(y)) for x, y in L]); r = []
            for ux, uy in U:
                z = m[2]
                for _ in range(8):      # punt op de kijkstraal met diepte z(x)
                    d = np.array([(ux-cx)/f, -(uy-cy)/f, -1.])@Rm; o_ = np.array([-(tx-cx)/sc, (ty-cy)/sc, f/sc])@Rm; t = (z-e[2]-o_[2])/d[2]; p = o_+t*d+e; z = np.polyval(k, min(p[0]**2, .2)) if n != 'plooi' else m[2]-.10-.5*p[0]**2
                r.append((p-m)[:2])
            r = np.array(r); out[n] = (np.abs(r) if n == 'plooi' else r[np.argsort(r[:, 0])]).round(4).tolist() if n != 'plooi' else np.c_[np.abs(r[:, 0]), r[:, 1]].round(4).tolist()
        for a in ('boven', 'onder'): out[a][0], out[a][-1] = out['boven'][0], out['boven'][-1]
        out['w'] = .92; return out

    def pas(s):
        """alles passen: morphs, veld, camera en liplijnen."""
        if 'maat' not in sys.argv: o, e, c = F.fitted(M=s.SET); json.dump(dict(face=o, expr=e, cam=c, maat=s.maat0), open(s.FACE, 'w'), indent=1)
        d = json.load(open(s.FACE)); b, LM, heads = F.fitted(only=True, M=s.SET); J = b.rig['joints']
        for it in range(3):
            v = s.body(b, False, False); c = d['cam']; c = [*c[:3], c[3]/b._hs0, *c[4:]]; C, a, r, cam, C0 = s.veld(b, v, LM, heads, d['expr'], c); S = dict(C=C.round(4).tolist(), a=a.round(4).tolist(), r=r.round(3).tolist(), cam=cam.round(4).tolist(), C0=C0.round(4).tolist()); w = LK.apply(v, S); pd = 2*w[J['eye.L____head']].mean(0)[0]
            print('schaal', round(b._hs0, 3), 'pupilafstand', round(pd, 3), 'hoofdhoogte', round(w[:13380, 1].max()-w[LM['chin'], 1], 3), 'lengte', round((w[:13380, 1].max()-w[:13380, 1].min())/10, 3))
            if it < 2: d['maat'] = round(d['maat']*s.pupil/pd, 4)
            json.dump(d, open(s.FACE, 'w'), indent=1)
        S['view'] = s.cam_view(b, w, cam); json.dump(S, open(s.SNAP, 'w'))
        if s.mond: S['lach'] = s.lach(b, cam); json.dump(S, open(s.SNAP, 'w')); print('lach', S['lach'])

    def stijl(s, st):
        """hoofdstijl met de gemeten lach erbij."""
        S = json.load(open(s.SNAP)) if os.path.exists(s.SNAP) else {}; L = dict(S.get('lach', {}))
        for k in ('boven', 'onder', 'randb', 'rando'):      # iets ingetogener dan op de foto: in het spel zie je de lach langer en van alle kanten
            if k in L: L[k] = [(x*.84, y*(.80 if k in ('boven', 'randb') else .92)) for x, y in L[k]]
        return {**st, 'lach': {**LK.LACH, **L}, 'tand': .86}
