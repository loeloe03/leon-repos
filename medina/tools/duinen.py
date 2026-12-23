"""Voorbereiding, nog niet in het spel: de woestijn als hoogtekaart (1024 x 1024 m, 1 m per punt): duinen, zoutvlakte, oase, rallybaan.
x loopt naar rechts, z naar beneden (naar de stad en de zee). python duinen.py <uitmap> maakt ook een voorbeeldplaatje."""
import sys, numpy as np
from scipy import ndimage as ndi
from scipy.interpolate import CubicSpline
N = 1024; O = -512.
SUN = np.array([-.72, .47, .34]); SUN = SUN/np.linalg.norm(SUN)
PLEK = dict(poort=(0, 392), garage=(20, 366), oase=(-178, 118), kasbah=(236, -36), kamp=(-262, -176), zout=(150, 212), vliegtuig=(96, -196), rots=(318, -262), top=(-58, -262), boog=(262, -318))
BAAN = np.array([(6, 336), (52, 268), (128, 226), (214, 176), (262, 92), (276, -8), (250, -92), (312, -168), (300, -262), (236, -330), (130, -330), (34, -352), (-70, -330), (-168, -300), (-226, -232), (-318, -176), (-330, -70), (-262, 6), (-226, 96), (-178, 168), (-96, 176), (-46, 246), (-22, 312)], float)
SCHANS = [(150, 214, 1.15, 4.4, 6.5, 1.55), (188, 236, 1.25, 4.4, 8.5, 2.3), (112, 196, -1.9, 4.4, 5.5, 1.2), (-60, 214, -.75, 4.4, 6.5, 1.5)]      # x, z, richting, breedte, lengte, hoogte


def noise(n, cells, rng):
    """gladde ruis op een raster, niet herhalend."""
    g = rng.standard_normal((cells+3, cells+3)); t = np.linspace(0, cells, n)+1; return ndi.map_coordinates(g, np.meshgrid(t, t, indexing='ij'), order=3, mode='nearest')


def fbm(n, cells, rng, o=4, g=.5): return sum(noise(n, cells*2**k, rng)*g**k for k in range(o))/sum(g**k for k in range(o))


sm = lambda a, b, x: (lambda t: t*t*(3-2*t))(np.clip((x-a)/(b-a), 0, 1))


def talus(h, tan, it, k=.22):
    """zand dat te steil ligt glijdt naar beneden."""
    for _ in range(it):
        d = np.zeros_like(h)
        for ax, s, l in ((0, 1, 1.), (0, -1, 1.), (1, 1, 1.), (1, -1, 1.)):
            q = h-np.roll(h, s, ax); m = np.clip(q-tan*l, 0, None)*k; d -= m; d += np.roll(m, -s, ax)
        for a, b in ((1, 1), (1, -1), (-1, 1), (-1, -1)): q = h-np.roll(h, (a, b), (0, 1)); m = np.clip(q-tan*1.4142, 0, None)*k*.5; d -= m; d += np.roll(m, (-a, -b), (0, 1))
        h = h+d
    return h


def baan(k=2400):
    P = np.vstack([BAAN, BAAN[:1]]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; c = CubicSpline(s, P, bc_type='periodic'); t = np.linspace(0, s[-1], k, endpoint=False); return c(t)


def terrein(seed=5):
    rng = np.random.default_rng(seed); X, Z = np.meshgrid(O+np.arange(N), O+np.arange(N)); base = fbm(N, 5, rng, 3)*5.5
    # dwarsduinen: flauwe loefzijde, steile lijzijde, met golvende kammen
    w1 = fbm(N, 7, rng, 3)*.55; w2 = noise(N, 18, rng)*.10; a = .42; u = (X*np.cos(a)+Z*np.sin(a))
    def ridge(lam, ph, c=.74): t = np.mod(u/lam+ph, 1); up = np.clip(t/c, 0, 1); return np.where(t < c, up**1.45*(1.25-.25*up), 1-(t-c)/(1-c))
    amp = 4+13*sm(-.6, 1.3, fbm(N, 6, rng, 2)+.35); h = base+ridge(118, w1*1.25+w2)*amp+ridge(41, w1*3.1+w2*3+.4)*1.6*sm(3, 12, amp)
    # grote sterduin met drie armen
    cx, cz = PLEK['top']; r = np.hypot(X-cx, Z-cz); th = np.arctan2(Z-cz, X-cx)+.35*np.sin(r/38.); arm = (.5+.5*np.cos(3*th+.6))**1.6; star = 46*np.exp(-(r/(46+74*arm))**1.35); h = np.maximum(h*(1-.75*np.exp(-(r/120)**2)), h*.25+star+2)
    def flat(h, x, z, r0, r1, y=None, k=1.): d = np.hypot(X-x, Z-z)+noise(N, 40, rng)*3.5; m = sm(r1, r0, d)*k; y = float(h[int(z-O), int(x-O)]) if y is None else y; return h*(1-m)+y*m
    # zoutvlakte, oase, kasbah op een heuvel, kamp, vliegtuig
    d = np.hypot((X-150)/1.5, Z-212); m = sm(98, 58, d+noise(N, 14, rng)*9); h = h*(1-m)+(1.2+.05*fbm(N, 60, rng, 2))*m; zout = m
    x, z = PLEK['oase']; d = np.hypot(X-x, (Z-z)*1.15)+noise(N, 22, rng)*4; m = sm(74, 34, d); h = h*(1-m)+3.2*m; h -= 2.9*sm(21, 9, d); oase = sm(50, 24, d)
    x, z = PLEK['kasbah']; d = np.maximum(abs(X-x), abs(Z-z)); h = h*(1-sm(62, 30, d))+(9.5)*sm(62, 30, d)
    x, z = PLEK['kamp']; h = flat(h, x, z, 25, 52, 7.5); x, z = PLEK['vliegtuig']; h = flat(h, x, z, 16, 42, None, .85)
    # stadsrand: vlak plein voor de poort, daarachter het strand en de zee
    m = sm(292, 340, Z+noise(N, 12, rng)*10-abs(X)*.05); h = h*(1-m)+(.9+.35*fbm(N, 50, rng, 2))*m; m = sm(330, 372, Z)*sm(290, 150, abs(X)); h = h*(1-m)+.6*m; h = h*(1-sm(452, 486, Z))-4.*sm(452, 486, Z)
    h = talus(h, .60, 170); h = ndi.gaussian_filter(h, .55)
    # rallybaan: glad gereden strook met opstaande randen
    B = baan(); hb = ndi.map_coordinates(ndi.gaussian_filter(h, 5), [B[:, 1]-O, B[:, 0]-O], order=1); hb = ndi.gaussian_filter1d(hb, 14, mode='wrap'); from scipy.spatial import cKDTree; D, I = cKDTree(B).query(np.stack([X.ravel(), Z.ravel()], 1), distance_upper_bound=26); D = np.where(np.isfinite(D), D, 26).reshape(N, N); I = np.where(I < len(B), I, 0).reshape(N, N); hh = ndi.gaussian_filter(np.where(D < 25.9, hb[I], h), 1.2); m = sm(17, 6.2, D); h = h*(1-m)+hh*m+.38*np.exp(-((D-7.4)/1.5)**2)*(1-zout*.8)*(Z < 330); pad = sm(7.4, 4.6, D+noise(N, 200, rng)*.5)
    for x, z, a, w, l, H in SCHANS: h = flat(h, x+np.sin(a)*8, z+np.cos(a)*8, 7, 17)      # vlak landen en aanrijden
    h = ndi.gaussian_filter(h, .5); hard = np.clip(np.maximum(pad, zout), 0, 1); hard = np.maximum(hard, sm(300, 352, Z)*sm(300, 120, abs(X))*.85)
    return h.astype(np.float32), dict(hard=hard, zout=zout, oase=oase, pad=pad)


def zon(h, d=SUN, soft=.045):
    """zonzicht (0..1) met zachte rand: langs de zonrichting lopend maximum van de horizon."""
    k = 1/max(abs(d[0]), abs(d[2])); sx, sz, sy = d[0]*k, d[2]*k, d[1]*k; o = np.ones_like(h); mx = np.full_like(h, -9.); n = int(75/ sy)+1; jj, ii = np.mgrid[0:N, 0:N].astype(np.float32); L = np.hypot(sx, sz)
    for s in range(1, n, 1): q = ndi.map_coordinates(h, [jj+sz*s, ii+sx*s], order=1, mode='nearest'); mx = np.maximum(mx, (q-h)/(s*L))
    e = sy/L; return sm(e+soft, e-soft, mx)


def lucht(h, R=46):
    """hoeveel hemel zie je (0..1)."""
    s = np.zeros_like(h); jj, ii = np.mgrid[0:N, 0:N].astype(np.float32)
    for a in np.arange(12)*np.pi/6:
        m = np.zeros_like(h)
        for r in (1.5, 3, 6, 11, 19, 31, R): m = np.maximum(m, (ndi.map_coordinates(h, [jj+np.sin(a)*r, ii+np.cos(a)*r], order=1, mode='nearest')-h)/r)
        s += 1/(1+m*m)
    return s/12


def helling(h): gz, gx = np.gradient(h); n = np.stack([-gx, np.ones_like(h), -gz], -1); return n/np.linalg.norm(n, axis=-1, keepdims=True)


if __name__ == '__main__':
    from PIL import Image
    h, M = terrein(); s = zon(h); l = lucht(h); n = helling(h); E = s[..., None]*np.clip(n@SUN, 0, 1)[..., None]*np.array([1, .78, .52])*4.6+l[..., None]*np.array([.45, .6, .95])*1.1; alb = np.array([.56, .32, .165])*(1-M['zout'][..., None])+np.array([.74, .66, .56])*M['zout'][..., None]; im = (np.clip(E*alb/3.1, 0, 1)**(1/2.2)*255).astype(np.uint8); B = baan()
    for b in B[::4]: im[int(b[1]-O), int(b[0]-O)] = (255, 40, 40)
    for k, (x, z) in PLEK.items(): im[int(z-O)-3:int(z-O)+4, int(x-O)-3:int(x-O)+4] = (30, 90, 255)
    Image.fromarray(im).save(sys.argv[1]+'/duinen.png'); print('hoogte', h.min(), h.max(), 'baan', round(np.linalg.norm(np.diff(B, axis=0), axis=1).sum()), 'm', 'max helling', np.degrees(np.arccos(n[..., 1])).max())
