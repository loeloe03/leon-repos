"""De rolverdeling: wie draagt wat."""
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
import human as H, head as HD, marco as M, pack, garment as G, shoes, hats, people as PP
from persons import Person
from raster import smooth, fbm, vnoise
B = H.BI; OUT = '.'
SKIN = dict(kind='skin', map='head', normal='head_n')


def mats(K, **kw): K.h['data']['mats'] = dict(skin=SKIN, body=dict(kind='skin', map='body'), eye=dict(kind='eye', map='eye'), fiber=dict(kind='fiber'), plain=dict(kind='plain', rough=.35, env=.7), mouth=dict(kind='plain', rough=1, env=.04, dim=.30), felt=dict(kind='plain', rough=.95), glass=dict(kind='plain', rough=.12), turban=dict(kind='dye', map='turban', rough=.9, a='#24509a', lining='#1b3866'), sjaal=dict(kind='dye', map='sjaal', rough=.92, a='#23479a', b='#23479a', c='#c9b27a', lining='#1b3570'), **kw)


def attr(P, V, W, flag=0): return np.c_[PP.rest_of(P, V, W), np.full(len(V), float(flag))]


def hoodattr(z): nv, nu = z['grid']; s, u = np.meshgrid(np.linspace(0, 1, nv), np.linspace(0, 1, nu), indexing='ij'); return np.c_[u.ravel(), s.ravel(), 0*u.ravel(), 1+0*u.ravel()]


def rim(V, z, s=5, n=16):
    """capuchonrand glad trekken: de rand loopt in een vloeiende lijn, de plooien eronder schuiven mee."""
    from scipy.ndimage import gaussian_filter1d
    nv, nu = z['grid']; X = V.reshape(nv, nu, 3).copy(); w = smooth(nv-1-n, nv-1, np.arange(nv))[:, None, None]; X += (gaussian_filter1d(X, s, axis=1, mode='nearest')-X)*w; k = smooth(nv-4, nv-1, np.arange(nv))[:, None, None]
    return (X*(1-k*.6)+gaussian_filter1d(X, 2, axis=0, mode='nearest')*k*.6).reshape(-1, 3)


def slim(P, V, k=.80):
    """broekspijp naar de enkel toe smaller."""
    V = V.copy(); J = P.J
    for s in 'LR':
        a, b = J[B['shin'+s]], J[B['foot'+s]]; d = b-a; t = ((V-a)@d)/(d@d); m = (V[:, 0] > 0) == (a[0] > 0); c = a+np.clip(t, 0, 1.15)[:, None]*d; w = (1-(1-k)*smooth(.05, .95, t))[:, None]; V[m] = (c+(V-c)*w)[m]
    return V


def hoeden(P, K, h, kleding):
    """alles wat Hassan voor hoofd en hals verkoopt."""
    for fn in (hats.fez, hats.turban, hats.glasses, lambda P, h: hats.cap(P, h, 'kapje'), hats.strohoed):
        a, kw, pl = fn(P, h); K.mesh(*a, **kw)
        if pl is not None: K.h['data']['hat'][a[0]] = pl.round(5).tolist()
    a, kw = hats.sjaal(P, h, kleding); K.mesh(*a, **kw)


def open_jas(V, F, P):
    """rits open: een baan aan de voorkant eruit, naar onder iets wijder."""
    nk = P.jr()[B['neck']][1]; Q = PP.rest_of(P, V, PP.G.transfer(V, P.V[:13380], P.W[:13380])); g = np.where(Q[:, 2] > 0, np.abs(Q[:, 0])-(.052+.045*np.clip((nk-Q[:, 1])/.55, 0, 1)), .1); return G.clip(V, F, lambda p, t=cKDTree(V): g[t.query(p)[1]])


def boord(P, V, F, laag, hoog, uit, opening, omslag=0, n=100, nv=14):
    """opstaande kraag (jas) of omgeslagen kraag (polo) op de halsrand van een kledingstuk."""
    nk = P.J[B['neck']]; r = next(r for r in sorted(G.rings(F), key=len, reverse=True) if V[r][:, 1].max() > nk[1]-.01); r = V[r]; r = r[r[:, 1] > nk[1]-.10]; c = np.array([0, 0, (r[:, 2].min()+r[:, 2].max())/2]); a = np.arctan2(r[:, 0], r[:, 2]-c[2]); o = np.argsort(a); a, r = a[o], r[o]; per = np.r_[a-2*np.pi, a, a+2*np.pi]; t = np.linspace(opening, 2*np.pi-opening, n); tt = np.where(t > np.pi, t-2*np.pi, t); from scipy.ndimage import gaussian_filter1d
    b = np.stack([gaussian_filter1d(np.interp(tt, per, np.tile(r[:, k], 3)), 3, mode='nearest') for k in range(3)], 1); out = np.c_[np.sin(tt), 0*tt, np.cos(tt)]; X = []
    for s in np.linspace(0, 1, nv):
        if omslag: h_, u_ = np.interp(s, [0, .45, .55, 1], [laag, hoog, hoog, hoog-omslag]), np.interp(s, [0, .45, .55, 1], [0, .002, .007, uit])
        else: h_, u_ = laag+(hoog-laag)*s, uit*s
        X.append(b+out*u_+[0, 1, 0]*np.full((n, 1), h_))
    X = np.array(X).reshape(-1, 3); i = np.arange(n*nv).reshape(nv, n); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4); T = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); f = (G.trinormals(X, T)*np.tile(out, (nv, 1))).sum(1).mean(); T = T if (f > 0) else T[:, ::-1]; s, u = np.meshgrid(np.linspace(0, 1, nv), np.linspace(0, 1, n), indexing='ij'); return X, T, G.smooth_weights(G.transfer(X, P.V[:13380], P.W[:13380], 8), T, 10), np.c_[u.ravel(), s.ravel(), 0*u.ravel(), 1+0*u.ravel()]


def vriend(naam, jas, broek, jack_paint, eigen, open_=False, schoen=None, capuchon=False):
    """Leon en Justin: eigen jas of hoodie, verder dezelfde kledingkast als Marco."""
    P = Person(naam); MOD = __import__(naam); st = {**M.STYLE, 'hs': .80, **MOD.STYLE}; K = pack.Pack()
    mats(K, jacket=dict(kind='dye', map='jacket', **jas), jeans=dict(kind='dye', map='jeans', rough=.92, **broek), sneaker=dict(kind='shoe', map='sneaker', rough=.75), babouche=dict(kind='shoe', map='babouche', rough=.55), tee=dict(kind='dye', map='tee', rough=.8, a='#b3141f', b='#0d5a37', c='#efece4', lining='#8d1019'), polo=dict(kind='dye', map='polo', rough=.9, a='#eceff2', b='#d9dde2', c='#23262e', lining='#dfe2e6'), djel=dict(kind='dye', map='djel', rough=.95, a='#e2d6bd', b='#8d7a5e', c='#a98c55', lining='#b9ab91')); PP.skeleton(P, K); K.h['data'].update(wie=naam, eigen=eigen)
    body = (P.V, P.bF); hemy = P.jr()[B['hips']][1]-.045; L = lambda n: PP.load(P, n); JV, JF, JW, _ = L('jacket'); TV, TF, TW, _ = L('tee')
    if open_:
        V2, F2, _ = open_jas(JV, JF, P); JV2, JF2 = V2, F2; JW2 = G.transfer(JV2, JV, JW, 4)
    else: JV2, JF2, JW2 = JV, JF, JW
    def person():
        h, prt, gd = M.build_head(P.b, P.v, P.W, OUT, st); PP.base_person(P, K, h, prt, gd, st['tint'], st['sat'], st['skin']); K.h['data']['hat'] = {}; hoeden(P, K, h, [JV, TV, L('djellaba')[0]])
    def jacket():
        pc = [(JV2, JF2, JW2, attr(P, JV2, JW2))]
        if capuchon: hV, hF, hW, hz = L('hood_soft'); pc.append((rim(hV, hz), hF, hW, hoodattr(hz)))
        else: pc.append(boord(P, JV, JF, -.006, .040, .010, .55))
        return PP.garment(P, 'jacket', pc, 12500, 1536, jack_paint(P, hemy), 'jacket', [body])
    def jeans(): V, F, W, z = L('jeans'); V = slim(P, V, .92); jn = G.trinormals(JV, JF); m = V[:, 1] > hemy-.004; V[m] = PP.under(V[m], JV, jn, .0075, .035); return PP.garment(P, 'jeans', [(V, F, W, attr(P, V, W))], 7500, 1024, PP.jeans_paint(P), 'jeans', [body, (JV, JF)])
    def tee(): Q = attr(P, TV, TW); nk = P.jr()[B['neck']][1]; return PP.garment(P, 'tee', [(TV, TF, TW, Q)], 7000, 1024, PP.tee_paint(P, PP.ringdist(Q[:, :3], TF, lambda r: r[:, 1].mean() > nk-.14)), 'tee', [body])
    def polo():
        nk = P.J[B['neck']]; V, F, _ = G.clip(TV, TF, lambda p: np.minimum(np.minimum(.17-np.abs(p[:, 0]), p[:, 1]-(P.J[B['hips']][1]+.035)), np.maximum(p[:, 2]-nk[2]-.01, p[:, 1]-nk[1]+.10))); V = PP.under(V, JV, G.trinormals(JV, JF), .006, .05); W = G.transfer(V, TV, TW, 4); kr = boord(P, TV, TF, -.004, .034, .014, .30, .030); return PP.garment(P, 'polo', [(V, F, W, attr(P, V, W)), kr], 4200, 1024, PP.polo_paint(P), 'polo', [body, (JV2, JF2)])
    def djel(): V, F, W, z = L('djellaba'); hV, hF, hW, hz = L('hood_djellaba'); hV = rim(hV, hz); return PP.garment(P, 'djel', [(V, F, W, attr(P, V, W)), (hV, hF, hW, hoodattr(hz))], 12500, 1024, PP.djel_paint(P), 'djel', [body])
    PP.together(K, person, [jacket, djel, tee, jeans]+([polo] if open_ else [])+[lambda: PP.shoe_pair(P, 'sneaker', shoes.sneaker, lambda F: shoes.sneaker_paint(F, schoen), 2600), lambda: PP.shoe_pair(P, 'babouche', shoes.babouche, shoes.babouche_paint, 1500)]); print(round(K.save(f'{OUT}/pack.bin')/1e6, 2), 'MB')


def leon(): vriend('leon', dict(rough=.55, a='#a9b795', b='#16181c', c='#8f8c84', lining='#59664f'), dict(a='#5d6068', b='#2b2c31', c='#7f7d7a', lining='#3a3b40'), PP.puffer_paint, ['jacket', 'polo', 'jeans'], True)
def justin(): vriend('justin', dict(rough=.93, a='#eef1f2', b='#2a2560', c='#ffffff', lining='#dfe3e6'), dict(a='#3a3c43', b='#2c2e34', c='#3c3e45', lining='#26272c'), PP.hoodie_paint, ['jacket', 'jeans'], schoen={'#dcd8d0': '#1b1b1e', '#8b7b6d': '#141416', '#cfcac1': '#1f1f22', '#ece8df': '#232326', '#b9a283': '#d8d6d0'}, capuchon=True)


def marco():
    P = Person('marco'); K = pack.Pack(); mats(K, jacket=dict(kind='dye', map='jacket', rough=.72, a='#d0b596', b='#17171a', c='#b9b4aa', lining='#33353c'), jeans=dict(kind='dye', map='jeans', rough=.92, a='#56585e', b='#222226', c='#8f8d8a', lining='#33343a'), sneaker=dict(kind='shoe', map='sneaker', rough=.75), babouche=dict(kind='shoe', map='babouche', rough=.55), tee=dict(kind='dye', map='tee', rough=.8, a='#b3141f', b='#0d5a37', c='#efece4', lining='#8d1019'), djel=dict(kind='dye', map='djel', rough=.95, a='#e2d6bd', b='#8d7a5e', c='#a98c55', lining='#b9ab91')); PP.skeleton(P, K)
    body = (P.V, P.bF); hemy = P.jr()[B['hips']][1]-.045; L = lambda n: PP.load(P, n); JV, JF, JW, _ = L('jacket')
    def person():
        h, prt, gd = M.build_head(P.b, P.v, P.W, OUT, M.MARCO); PP.base_person(P, K, h, prt, gd, M.TINT, M.SAT); K.h['data']['hat'] = {}
        hoeden(P, K, h, [JV]+[PP.load(P, n)[0] for n in ('tee', 'djellaba')])
    def jacket(): hV, hF, hW, hz = L('hood_soft'); hV = rim(hV, hz); return PP.garment(P, 'jacket', [(JV, JF, JW, attr(P, JV, JW)), (hV, hF, hW, hoodattr(hz))], 12500, 1536, PP.jacket_paint(P, hemy), 'jacket', [body])
    def jeans(): V, F, W, z = L('jeans'); V = slim(P, V); jn = G.trinormals(JV, JF); m = V[:, 1] > hemy-.004; V[m] = PP.under(V[m], JV, jn, .0075, .035); return PP.garment(P, 'jeans', [(V, F, W, attr(P, V, W))], 7500, 1024, PP.jeans_paint(P), 'jeans', [body, (JV, JF)])
    def tee(): V, F, W, z = L('tee'); Q = attr(P, V, W); nk = P.jr()[B['neck']][1]; return PP.garment(P, 'tee', [(V, F, W, Q)], 7000, 1024, PP.tee_paint(P, PP.ringdist(Q[:, :3], F, lambda r: r[:, 1].mean() > nk-.14)), 'tee', [body])
    def djel(): V, F, W, z = L('djellaba'); hV, hF, hW, hz = L('hood_djellaba'); hV = rim(hV, hz); return PP.garment(P, 'djel', [(V, F, W, attr(P, V, W)), (hV, hF, hW, hoodattr(hz))], 12500, 1024, PP.djel_paint(P), 'djel', [body])
    PP.together(K, person, [jacket, djel, tee, jeans, lambda: PP.shoe_pair(P, 'sneaker', shoes.sneaker, shoes.sneaker_paint, 2600), lambda: PP.shoe_pair(P, 'babouche', shoes.babouche, shoes.babouche_paint, 1500)])
    print(round(K.save(f'{OUT}/pack.bin')/1e6, 2), 'MB')


BROWN = (.62, .47, .36)      # tint over de lichte huidtextuur


def folk(name, S, robe=None, hat=None, scarf=None, pyjama=False, ntri=7000, res=1024, dye=None, plane=None, shoesin=True, nose=None):
    """bijfiguren: zelfde bouwstenen als Marco, zuiniger."""
    P = Person(name); K = pack.Pack(); d = dye or {}; body = (P.V, P.bF); L = lambda n: PP.load(P, n); hood = robe == 'hood'
    mats(K, babouche=dict(kind='shoe', map='babouche', rough=.55), djel=dict(kind='dye', map='djel', rough=.95, **d), pyjama=dict(kind='dye', map='pyjama', rough=.9, **d), broek=dict(kind='dye', map='broek', rough=.9, **d), scarf=dict(kind='dye', map='scarf', rough=.85, **(scarf or {}))); PP.skeleton(P, K); st = {**M.STYLE, 'hs': 1.0, **S}
    def person():
        h, prt, gd = M.build_head(P.b, P.v, P.W, OUT, st); gd = gd if st['ntop'] or st['nside'] else {}; PP.base_person(P, K, h, prt, gd, st['tint'], st['sat'], st['skin']); K.h['data']['hat'] = {}
        if hat: a, kw, pl = getattr(hats, hat)(P, h); K.mesh(*a, **kw); K.h['data']['hat'][a[0]] = pl.round(5).tolist()
        if pyjama: K.h['data'].update(wie=name, eigen=['pyjama', 'broek', 'bust']); hoeden(P, K, h, [PP.load(P, 'pyjama')[0]])
        if scarf: a, kw = hats.scarf(P, h); K.mesh(*a, **kw)
    def djel():
        V, F, W, z = L('djellaba'); pc = [(V, F, W, attr(P, V, W))]
        if hood: hV, hF, hW, hz = L('hood_djellaba'); hV = rim(hV, hz); pc.append((hV, hF, hW, hoodattr(hz)))
        return PP.garment(P, 'djel', pc, ntri, res, PP.djel_paint(P), 'djel', [body], q=84)
    def pyj(): V, F, W, z = L('pyjama'); Q = attr(P, V, W); nk = P.jr()[B['neck']][1]; return PP.garment(P, 'pyjama', [(V, F, W, Q)], ntri, res, PP.tee_paint(P, PP.ringdist(Q[:, :3], F, lambda r: r[:, 1].mean() > nk-.14), True), 'pyjama', [body], q=84)
    def broek(): V, F, W, z = L('broek'); JV, JF, JW, _ = L('pyjama'); jn = G.trinormals(JV, JF); m = V[:, 1] > JV[:, 1].min()-.004; V[m] = PP.under(V[m], JV, jn, .0075, .035); return PP.garment(P, 'broek', [(V, F, W, attr(P, V, W))], 5000, res, PP.broek_paint(P), 'broek', [body, (JV, JF)], q=84)
    PP.together(K, person, ([pyj, broek] if pyjama else [djel])+([lambda: PP.shoe_pair(P, 'babouche', shoes.babouche, shoes.babouche_paint, 1100)] if shoesin else []), 2); print(round(K.save(f'{OUT}/pack.bin')/1e6, 2), 'MB')


HL = lambda up=0, back=0: [(a, e+(up if a < 60 else back)) for a, e in M.HAIRLINE]
def hassan(): folk('hassan', dict(skin='old_caucasian_male/textures/old_lightskinned_male_diffuse.png', tint=(.86, .72, .60), sat=1.0, flush=.35, wrinkles=.5, lip=(.9, .82, .82), beard=dict(moust=1.0, cheek=.25, neck=.12), beardcol='#8f8a84', beardamt=.7, beardpaint=('#77716a', '#c9c4bc'), nbeard=9000, beardlen=2.1, beardw=.0042, beardcols=('#b9b4ac', '#d8d4cc', '#928c84', '#eeeae2', '#6d665f'), scalp='#7f7973', brow='#6b645d', browcols=('#8a847c', '#b9b4ac'), hair=('#8d8780', '#b9b4ac', '#6d665f', '#d2cdc4', '#77716a', '#a39d95'), down=(), length=.42, sidelen=.75, ntop=200, nside=480, per=(9, 12), segs=(5, 3), lashes=30, iris=(.13, .075, .045)), robe='plain', hat='cap', dye=dict(a='#6d5338', b='#3f2d1d', c='#d9c39a', lining='#4b3826'))
def omar(): folk('omar', dict(skin='young_caucasian_male/textures/young_lightskinned_male_diffuse2.png', tint=(.74, .59, .48), sat=1.05, flush=.25, wrinkles=.12, lip=(.85, .74, .74), beard=dict(moust=.6, cheek=-.05, neck=0.0), beardcol='#1a1310', beardamt=.75, beardpaint=('#140f0c', '#2a1f18'), nbeard=7000, beardlen=.7, beardw=.0036, beardcols=('#16110e', '#211914', '#120e0b'), scalp='#0f0b09', brow='#120d0a', browcols=('#17110d', '#211814'), hair=('#0f0c0b', '#171210', '#201915', '#0c0a09', '#1b1512', '#2a211b'), down=('#1a1512', '#241c17'), length=.34, sidelen=.6, curl=(.12, 2.6), sidecurl=(.08, 1.5), ntop=700, nside=420, per=(11, 11), segs=(6, 3), lashes=34, iris=(.10, .055, .032)), robe='hood', dye=dict(a='#3e5a78', b='#1f3147', c='#dfe3e0', lining='#2b3f56'))
def fatima(): folk('fatima', dict(skin='young_caucasian_female/textures/young_lightskinned_female_diffuse.png', tint=(.84, .70, .59), sat=1.0, flush=.4, wrinkles=.06, lip=(.95, .74, .74), beard=None, brow='#17110d', browcols=('#1b1410', '#261c16'), scalp='#120d0a', ntop=0, nside=0, down=(), lashes=60, iris=(.12, .066, .038)), robe='plain', scarf=dict(a='#8c2f46', lining='#5d1d2e'), dye=dict(a='#2f7d72', b='#1e5a52', c='#e3c06a', lining='#1f5650'))
def hendrik(): import hendrik as HJ; folk('hendrik', {**HJ.STYLE, 'hs': .82}, pyjama=True, shoesin=True, dye=dict(a='#eef0f3', b='#8b93a8', c='#8b93a8', lining='#dfe3ea'))
