"""Procedurele, naadloos herhalende texturen voor de medina. python textures.py <uitmap>"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi
from raster import smooth

R = np.random.default_rng(11)


def pn(n, lo, hi, beta=1.6, seed=0, aniso=(1, 1)):
    """periodieke ruis: gefilterd in het frequentiedomein, genormeerd op std 1."""
    r = np.random.default_rng(seed); f = np.fft.fft2(r.normal(size=(n, n))); y, x = np.meshgrid(np.fft.fftfreq(n)*n, np.fft.fftfreq(n)*n, indexing='ij'); k = np.hypot(y*aniso[0], x*aniso[1])
    k[0, 0] = 1; g = k**-beta*(k >= lo)*(k <= hi); g[0, 0] = 0; o = np.fft.ifft2(f*g).real; return o/o.std()


def nrm(h, s):
    gx = (np.roll(h, -1, 1)-np.roll(h, 1, 1))*.5*s; gy = (np.roll(h, -1, 0)-np.roll(h, 1, 0))*.5*s; n = np.dstack([-gx, gy, np.ones_like(h)]); return n/np.linalg.norm(n, axis=2, keepdims=True)*.5+.5


def col(*c): return np.array(c)/255.
def mix(a, b, m): return a*(1-m[..., None])+b*m[..., None]
def save(o, name, a, q=84): Image.fromarray((np.clip(a, 0, 1)*255+.5).astype(np.uint8)).save(f'{o}/{name}.webp', quality=q, method=6)


def cobble(o, n=1024, m=2.0):
    """kasseien in lopende rijen, met zand in de voegen."""
    H = np.full((n, n), 0.); ID = np.zeros((n, n)); px = n/m; rows = 14; rh = n/rows; r = np.random.default_rng(5); k = 0; wob = pn(n, 2, 8, 1.5, 3)*3
    Y, X = np.mgrid[0:n, 0:n]; tone = np.zeros((n, n)); edge = np.zeros((n, n)); tilt = np.zeros((n, n))
    for i in range(rows):
        w = []; s = 0
        while s < n: a = r.uniform(.105, .19)*px; w.append(a); s += a
        w = np.array(w)*n/s; x = r.uniform(0, n) if i % 2 else 0
        for a in w:
            cx, cy = x+a/2, (i+.5)*rh + r.normal(0, 1.8); x += a; k += 1; hw, hh = a/2-r.uniform(2.5, 5), rh/2-r.uniform(2.5, 5); an = r.normal(0, .025); R0 = r.uniform(9, 17)
            ys, xs = np.arange(int(cy-rh*.75), int(cy+rh*.75)+1), np.arange(int(cx-a*.65-4), int(cx+a*.65)+5); yy, xx = np.meshgrid(ys, xs, indexing='ij'); W = wob[yy % n, xx % n]
            dx, dy = (xx-cx)+W*.8, (yy-cy)+np.roll(W, 9, 1)*.8; u, v = dx*np.cos(an)+dy*np.sin(an), -dx*np.sin(an)+dy*np.cos(an); qx, qy = np.abs(u)-hw+R0, np.abs(v)-hh+R0
            d = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))+np.minimum(np.maximum(qx, qy), 0)-R0; h = smooth(2.5, -9, d)*(.78+.22*smooth(0, -30, d)) ; h = h*r.uniform(.86, 1)+(u/hw*r.normal(0, .06)+v/hh*r.normal(0, .06))*(h > .2)
            sel = h > H[yy % n, xx % n]; yy, xx = yy[sel] % n, xx[sel] % n; H[yy, xx] = h[sel]; tone[yy, xx] = r.normal(); ID[yy, xx] = k; edge[yy, xx] = d[sel]
    stone = smooth(.12, .45, H); f1, f2, f3 = pn(n, 3, 60, 1.4, 21), pn(n, 40, 400, .8, 22), pn(n, 2, 10, 1.5, 23)
    pits = smooth(1.5, 2.6, pn(n, 60, 300, .4, 24)); H2 = H*.9 + stone*(f1*.018+f2*.020-pits*.10) + (1-stone)*f2*.025
    base = mix(np.ones((n, n, 3))*col(128, 114, 98), col(104, 97, 90), smooth(-.6, 1.0, tone+f3*.35)); base = mix(base, col(150, 128, 102), smooth(.7, 1.8, -tone+.3*f3)*.8)
    base *= (1+.07*f1+.055*f2)[..., None]; base = mix(base, col(70, 63, 56), pits*.5); joint = np.ones((n, n, 3))*col(112, 95, 74)*(1+.10*f2+.08*f1)[..., None]
    c = mix(joint, base, stone); c = mix(c, col(150, 130, 104), smooth(.4, 1.8, f3)*.18*(1-.4*stone)); occ = ndi.gaussian_filter(H, 7, mode='wrap'); c *= (1-.45*np.clip(occ-H, 0, 1))[..., None]
    save(o, 'cobble', c); save(o, 'cobble_n', nrm(H2, 9), 86)


def cracks(n, cells, seed, wid=1.2):
    r = np.random.default_rng(seed); p = r.random((cells, 2))*n; P = np.concatenate([p+[i*n, j*n] for i in (-1, 0, 1) for j in (-1, 0, 1)]); from scipy.spatial import cKDTree
    Y, X = np.mgrid[0:n, 0:n]; wx, wy = pn(n, 3, 40, 1.5, seed+1)*9, pn(n, 3, 40, 1.5, seed+2)*9; d, _ = cKDTree(P).query(np.c_[(Y+wy).ravel(), (X+wx).ravel()], k=2, workers=4); return np.clip(1-(d[:, 1]-d[:, 0]).reshape(n, n)/wid/2, 0, 1)


def plaster(o, n=1024):
    a, b, c_, big = pn(n, 3, 80, 1.7, 31), pn(n, 60, 480, .7, 32), pn(n, 6, 200, 1.2, 33, (1, 3)), pn(n, 1, 6, 1.6, 34); cr = cracks(n, 16, 35)*smooth(.35, 1.4, pn(n, 1, 7, 1.4, 36))
    chip = smooth(1.62, 1.84, big*.55+a*.75+.10*b); h = a*.10+c_*.075+b*.022-cr*.45-chip*.42+.05*chip*b
    c = np.ones((n, n, 3))*.86; c *= (1+.030*a+.022*c_+.018*b)[..., None]; c = mix(c, c*col(222, 205, 180), smooth(.1, 1.9, big+.4*a)*.6); c = mix(c, col(176, 146, 112)*(1+.08*b)[..., None], chip*.85); c = mix(c, col(110, 92, 74), cr*.55)
    st = smooth(.8, 2.2, pn(n, 1, 40, 1.3, 37, (2.5, .25))); c = mix(c, c*col(205, 190, 170), st*.5); save(o, 'plaster', c); save(o, 'plaster_n', nrm(h, 11), 86)


def rough(o, n=1024):
    """ruw, verweerd zeemuur-pleisterwerk met putjes en krassen, zoals op de foto."""
    a, b, big = pn(n, 3, 100, 1.3, 41), pn(n, 50, 500, .55, 42), pn(n, 1, 7, 1.5, 43); g = pn(n, 14, 90, .7, 44); pit = smooth(.7, 2.0, g+.35*b)*smooth(-.9, .8, big); coarse = smooth(-.1, 1.3, big+.3*a)
    im = Image.new('L', (n, n)); D = ImageDraw.Draw(im); r = np.random.default_rng(45)
    for _ in range(95):      # ingekraste tekens
        x, y = r.random(2)*n; s = r.uniform(8, 26); p = [(x, y)]
        for _ in range(r.integers(2, 5)): p.append((p[-1][0]+r.normal(0, s), p[-1][1]+r.normal(0, s)))
        for ox in (-n, 0, n):
            for oy in (-n, 0, n): D.line([(q[0]+ox, q[1]+oy) for q in p], fill=int(r.uniform(90, 230)), width=int(r.integers(1, 4)))
    sc = np.asarray(im.filter(ImageFilter.GaussianBlur(.8)))/255.*(1-coarse*.6); h = a*.10+b*.05*(.5+coarse)+coarse*g*.12-pit*.42-sc*.30
    c = np.ones((n, n, 3))*col(214, 188, 146); c = mix(c, col(190, 158, 112), smooth(-.4, 1.6, big)*.7); c = mix(c, col(228, 208, 172), smooth(.2, 1.8, -a+.2*b)*.6); c = mix(c, col(122, 98, 68), pit*.62); c = mix(c, col(150, 122, 84), sc*.5); c *= (1+.05*b+.04*a)[..., None]
    c = mix(c, col(146, 138, 112), smooth(.9, 2.1, pn(n, 2, 30, 1.3, 47))*.45); save(o, 'rough', c); save(o, 'rough_n', nrm(h, 12), 86)


def wood(o, n=1024):
    """8 verticale planken; neutraal genoeg om te tinten."""
    Y, X = np.mgrid[0:n, 0:n]; np_ = 8; pw = n//np_; pid = X//pw; r = np.random.default_rng(51); off = r.integers(0, n, np_); g = pn(n, 2, 300, 1.05, 52, (1.0, .05)); fine = pn(n, 60, 500, .4, 53, (1, .06)); G = np.zeros((n, n)); Fi = np.zeros((n, n))
    for p in range(np_): s = pid == p; G[s] = np.roll(g, off[p], 0)[s]; Fi[s] = np.roll(fine, off[p], 0)[s]
    e = np.minimum(X % pw, pw-1-X % pw); gap = smooth(5, 1.5, e); tone = r.normal(0, 1, np_)[pid]; h = -gap*.9+G*.055+Fi*.035; wear = smooth(.4, 2.2, pn(n, 2, 60, 1.2, 54, (1, .4))+.3*G)
    c = np.ones((n, n, 3))*col(196, 160, 118); c *= (1+.10*G+.07*Fi+.07*tone)[..., None]; c = mix(c, c*col(228, 212, 196), wear*.6); c = mix(c, col(48, 34, 22), gap*.9); save(o, 'wood', c); save(o, 'wood_n', nrm(h, 9), 86)


def zellige(o, n=1024, reps=4):
    """achtpuntige-sterpatroon (khatam) met glazuurvariatie en voegen."""
    S = 2; N = n*S; c = N//reps; im = Image.new('RGB', (N, N), (232, 226, 210)); D = ImageDraw.Draw(im); idm = Image.new('I', (N, N)); D2 = ImageDraw.Draw(idm); k = [0]; r = np.random.default_rng(61)
    P = {'b': (24, 66, 128), 'g': (22, 104, 82), 'w': (236, 230, 216), 'o': (196, 132, 44), 'k': (28, 30, 38), 't': (52, 142, 156)}
    def poly(p, cc): k[0] += 1; D.polygon(p, fill=P[cc], outline=(198, 190, 172), width=4); D2.polygon(p, fill=k[0])
    for i in range(-1, reps+1):
        for j in range(-1, reps+1):
            cx, cy = i*c+c/2, j*c+c/2; ro = c*.30; ri = ro*.765; star = lambda R1, R2, m, a0, x=0, y=0: [(cx+x+(R1 if q % 2 == 0 else R2)*np.cos(a0+q*np.pi/m), cy+y+(R1 if q % 2 == 0 else R2)*np.sin(a0+q*np.pi/m)) for q in range(2*m)]
            for q in range(8):     # punten rond de ster
                a = q*np.pi/4; f = lambda rr, t: (cx+rr*np.cos(t), cy+rr*np.sin(t)); poly([f(ro, a), f(ri, a+np.pi/8), f(c*.42, a+np.pi/8), f(c*.485, a), f(c*.42, a-np.pi/8), f(ri, a-np.pi/8)], 'bg'[(q) % 2])
            poly(star(ro, ri, 8, 0), 'w'); poly(star(ro*.72, ro*.55, 8, np.pi/8), 'o' if (i+j) % 2 else 't'); poly(star(ro*.38, ro*.29, 8, 0), 'k')
    for i in range(reps+1):
        for j in range(reps+1): cx, cy = i*c, j*c; poly([(cx+c*.13*np.cos(q*np.pi/4+np.pi/8), cy+c*.13*np.sin(q*np.pi/4+np.pi/8)) for q in range(8)], 'o'); poly([(cx+c*.065*np.cos(q*np.pi/2), cy+c*.065*np.sin(q*np.pi/2)) for q in range(4)], 'b')
    c_ = np.asarray(im.resize((n, n), Image.LANCZOS))/255.; ids = np.asarray(idm)[::S, ::S]; tn = r.normal(0, 1, k[0]+2); ids = np.minimum(ids, k[0]+1); T = tn[ids]
    ed = (np.abs(ids-np.roll(ids, 1, 0))+np.abs(ids-np.roll(ids, 1, 1)) > 0)*1.; ed = np.clip(ndi.gaussian_filter(ed, 1.2, mode='wrap')*2.2, 0, 1); f = pn(n, 8, 200, 1.0, 62); c_ = c_*(1+.10*T+.035*f)[..., None]; c_ = mix(c_, col(176, 166, 146), ed*.6)
    tx, ty = r.normal(0, 1, k[0]+2)[ids], r.normal(0, 1, k[0]+2)[ids]; Y, X = np.mgrid[0:n, 0:n]; nm = nrm(-ed*.6+f*.012, 6); nm[..., 0] += tx*.018; nm[..., 1] += ty*.018; save(o, 'zellige', c_, 86); save(o, 'zellige_n', nm, 80)


def rugs(o, n=1024):
    """atlas 4x2: zes berber-/kelimkleden, een gestreepte luifel en een gestreepte djellabastof."""
    A = np.zeros((n, n, 3)); w, h = n//4, n//2; r = np.random.default_rng(71)
    pal = [[(142, 28, 24), (28, 26, 32), (206, 150, 60), (224, 208, 176)], [(214, 200, 172), (34, 30, 28), (120, 84, 56), (180, 60, 40)], [(24, 52, 98), (214, 196, 160), (176, 52, 38), (214, 154, 62)], [(196, 96, 30), (92, 24, 30), (232, 206, 150), (30, 60, 66)], [(96, 22, 34), (222, 190, 130), (26, 44, 80), (190, 74, 44)], [(38, 84, 76), (226, 210, 178), (176, 60, 40), (212, 150, 58)]]
    def rug(p):
        im = np.zeros((h, w), int); Y, X = np.mgrid[0:h, 0:w]; cx = np.abs(X-w/2+.5); st = 4; X4, Y4 = (cx//st)*st, (Y//st)*st; typ = r.integers(0, 3); d = 64 if typ else 86
        z = X4/(w/2)*1.0; dm = np.abs((Y4 % d)-d/2)/(d/2)+X4/(w*.34); im[:] = 0; im[dm < 1.0] = 2; im[dm < .74] = 1; im[dm < .48] = 3; im[dm < .22] = 0
        zz = np.abs((Y4 % 24)-12)+X4; im[(zz % 40 < 6) & (dm > 1.08)] = 3
        b = np.minimum(np.minimum(X, w-1-X), np.minimum(Y, h-1-Y)); im[b < 34] = 1; tri = ((np.minimum(X, w-1-X) < 34)*(np.abs((Y//3*3 % 24)-12) < (np.minimum(X, w-1-X)//3*3-6)*.75)) | ((np.minimum(Y, h-1-Y) < 34)*(np.abs((X//3*3 % 24)-12) < (np.minimum(Y, h-1-Y)//3*3-6)*.75)); im[(b < 34) & tri] = 2; im[b < 6] = 0; im[(b > 30) & (b < 34)] = 3
        c = np.array(p)[im]/255.; fr = (Y < 5) | (Y > h-6); c[fr] = col(220, 206, 176); return c
    for k in range(6): i, j = k % 4, k//4; A[j*h:j*h+h, i*w:i*w+w] = rug(pal[k])
    X = np.arange(w); s = np.zeros((h, w, 3)); 
    for a, cc in ((0, (226, 210, 178)), (1, (170, 60, 40)), (2, (226, 210, 178)), (3, (44, 78, 104))): s[:, (X//16) % 4 == a] = np.array(cc)/255.
    A[h:, 2*w:3*w] = s; s = np.ones((h, w, 3))*.92; x8 = X % 32; s[:, (x8 > 11) & (x8 < 15)] = .62; s[:, (x8 > 19) & (x8 < 21)] = .70; A[h:, 3*w:] = s
    wv = pn(n, 180, 512, 0, 72); Y, Xx = np.mgrid[0:n, 0:n]; knit = .5+.5*np.sin(Y*np.pi/1.5); A *= (1+.045*wv+.05*(knit-.5)+.05*pn(n, 2, 50, 1.2, 73))[..., None]; save(o, 'rugs', A, 86); save(o, 'cloth_n', nrm(pn(n, 120, 500, .2, 74)*.05+pn(n, 3, 40, 1.4, 75)*.05, 6), 80)


def leaves(o, n=512):
    """bladatlas 2x2: bougainville, olijfblad, palmblad, muntplant."""
    S = 3; N = n*S; im = Image.new('RGBA', (N, N), (0, 0, 0, 0)); D = ImageDraw.Draw(im); r = np.random.default_rng(81); h = N//2
    def leaf(x, y, a, L, w, c, fold=True):
        t = np.linspace(0, 1, 12); ww = np.sin(t**.8*np.pi)*w; ca, sa = np.cos(a), np.sin(a); L1 = [(x+ca*L*q-sa*v, y+sa*L*q+ca*v) for q, v in zip(t, ww)]; L2 = [(x+ca*L*q+sa*v, y+sa*L*q-ca*v) for q, v in zip(t, ww)]; mid = [(x+ca*L*q, y+sa*L*q) for q in t]
        c2 = tuple(int(v*.80) for v in c); D.polygon(L1+mid[::-1], fill=c+(255,)); D.polygon(L2+mid[::-1], fill=c2+(255,)); D.line(mid, fill=tuple(min(255, int(v*1.2)) for v in c)+(255,), width=S)
    clamp = lambda c: tuple(int(np.clip(v, 0, 255)) for v in c)
    for i in range(210):     # bougainville
        a = r.uniform(0, 6.28); q = h*.42*np.sqrt(r.random()); x, y = h/2+q*np.cos(a), h/2+q*np.sin(a)
        if i < 70: leaf(x, y, r.uniform(0, 6.28), 26*S, 9*S, clamp((52+r.normal(0, 8), 88+r.normal(0, 12), 40)))
        else:
            b = r.uniform(0, 6.28); c = clamp((204+r.normal(0, 18), 36+r.normal(0, 12), 122+r.normal(0, 16)))
            for k in range(3): leaf(x, y, b+k*2.09, 15*S, 7*S, c)
    for i in range(170):     # olijf / citrus
        a = r.uniform(0, 6.28); q = h*.40*np.sqrt(r.random()); g = r.normal(0, 10); leaf(h*1.5+q*np.cos(a), h/2+q*np.sin(a), a+r.normal(0, .9), r.uniform(20, 32)*S, r.uniform(5, 8)*S, clamp((66+g, 92+g, 46+g*.6)))
    for i in range(46):      # palmblad (langs de y-as)
        y = h+h*(.04+.92*i/46); L = h*.47*np.sin((i/46)**.7*2.7+.35)
        for s in (-1, 1): g = r.normal(0, 8); leaf(h/2, y, (np.pi/2 if s > 0 else np.pi/2)-s*(1.05-.5*i/46), max(L, 20), 4.5*S, clamp((92+g, 112+g, 58+g*.5)))
    D.line([(h/2, h), (h/2, 2*h)], fill=(140, 124, 72, 255), width=4*S)
    for i in range(130):     # munt/plant
        a = r.uniform(-2.9, -.2); q = h*.42*r.random()**.6; g = r.normal(0, 14); leaf(h*1.5+q*np.cos(a)*.7, 2*h-20*S+q*np.sin(a)*1.0, a+r.normal(0, .6), 26*S, 9*S, clamp((58+g, 116+g, 50+g*.5)))
    a = np.asarray(im.resize((n, n), Image.LANCZOS)).astype(float)/255; m = a[..., 3] > .5; d, (iy, ix) = ndi.distance_transform_edt(~m, return_indices=True); a[..., :3] = np.where(m[..., None], a[..., :3], a[iy, ix, :3]); a[..., :3] *= (1+.05*pn(n, 10, 200, .8, 82))[..., None]
    Image.fromarray((a.clip(0, 1)*255).astype(np.uint8), 'RGBA').save(f'{o}/leaves.webp', quality=88, exact=True)


def signs(o):
    """uithangborden: elk bord op zijn eigen verhouding getekend en in een strook geperst."""
    from PIL import ImageFont
    A = Image.new('RGB', (1024, 1024)); D = '/usr/share/fonts/truetype/dejavu/'; F = lambda n, s: ImageFont.truetype(D+n+'.ttf', s)
    B = [('#1d4f86', '#f3ead2', 'GELDAUTOMAAT', '\u0635\u0631\u0627\u0641 \u0622\u0644\u064a', 2.96), ('#1c5f57', '#f2d999', 'CHEZ HASSAN', '\u0639\u0646\u062f \u062d\u0633\u0646', 4.03), ('#7a2f22', '#f3e2b8', 'THEEHUIS', '\u0623\u062a\u0627\u064a \u0628\u0627\u0644\u0646\u0639\u0646\u0627\u0639', 3.6), ('#3a2016', '#e9b75a', 'RIAD', '\u0631\u064a\u0627\u0636', 2.58), ('#7d4a16', '#f7e7c0', 'SPECERIJEN', '\u062a\u0648\u0627\u0628\u0644', 4.), ('#5b1f1f', '#f3e2b8', 'TAPIJTEN', '\u0632\u0631\u0627\u0628\u064a', 4.), ('#23406b', '#f3ead2', 'AARDEWERK', '\u0641\u062e\u0627\u0631', 4.), ('#4a2a14', '#ffd27a', 'LANTAARNS', '\u0641\u0648\u0627\u0646\u064a\u0633', 4.)]
    for i, (bg, fg, a, b, r) in enumerate(B):
        h = 256; w = int(h*r); m = Image.new('RGB', (w, h), bg); d = ImageDraw.Draw(m); d.rectangle([12, 12, w-13, h-13], outline=fg, width=6); d.rectangle([24, 24, w-25, h-25], outline=fg, width=2)
        def fit(t, font, W, H, y):
            s = 200
            while True:
                f = F(font, s); q = d.textbbox((0, 0), t, font=f)
                if q[2]-q[0] <= W and q[3]-q[1] <= H: break
                s -= 4
            d.text((w/2-(q[0]+q[2])/2, y-(q[1]+q[3])/2), t, font=f, fill=fg)
        fit(a, 'DejaVuSerif-Bold', w-90, 84, 88); fit(b, 'DejaVuSans-Bold', w-110, 74, 186)
        for sx in (46, w-46): d.regular_polygon((sx, 186, 13), 8, fill=fg)
        A.paste(m.resize((1024, 128), Image.LANCZOS), (0, i*128))
    a = np.asarray(A).astype(float)/255; n = pn(1024, 2, 300, 1.2, 91); a = a*(1+.05*n)[..., None]; a = mix(a, a*.6+.13, smooth(1.5, 2.4, pn(1024, 6, 200, 1.1, 92))*.6); save(o, 'signs', a, 88)


if __name__ == '__main__':
    o = sys.argv[1]; os.makedirs(o, exist_ok=True); from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(2) as e: [f.result() for f in [e.submit(g, o) for g in (cobble, plaster, rough, wood, zellige, rugs, leaves)]]
