"""Marco: hoofdpersoon. Gezicht gemodelleerd naar de foto's (morphs + geverfde huid + haarkaarten)."""
import json, os
import human as H

# profielkenmerken die frontaal niet te meten zijn (uit de driekwartfoto geschat)
PROFILE = {
    'eyebrows/eyebrows-trans-forward': .35, 'eyes/@-eye-eyefold-down': .30, 'eyes/@-eye-bag-incr': .15, 'forehead/forehead-trans-backward': .10,
    'nose/nose-scale-depth-incr': .22, 'nose/nose-greek-incr': .25, 'nose/nose-hump-incr': .10, 'chin/chin-prominent-incr': .15, 'head/head-age-decr': .20, 'torso/torso-vshape-incr': .15,
    'neck/neck-scale-vert-incr': .15,
}
_f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'marco_face.json')
FACE = json.load(open(_f))['face'] if os.path.exists(_f) else PROFILE       # gemaakt door fitface.py
HAIRLINE_M = [(0, 36), (15, 36.5), (28, 36.5), (36, 35.5), (43, 32), (48, 25), (51, 15), (53, 3), (54.5, -12), (56, -30), (57.5, -39), (62, -41), (70, -36), (77, -28), (79, -13), (88, -10), (94, -4), (98, -14), (102, -34), (108, -50), (122, -57), (145, -62), (180, -64)]      # gemeten op de foto's, met bakkebaard voor het oor
HAIRLINE = [(0, 34), (16, 34), (28, 32.5), (37, 27), (45, 13), (52, -3), (70, -12), (88, -12), (99, 4), (103, -16), (109, -40), (122, -55), (145, -62), (180, -64)]


TINT, SAT = (1.0, .952, .925), .93     # huidtint t.o.v. de MakeHuman-huid
SNAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'marco_snap.json')     # fijnafstelling op de foto's, gemaakt door likeness.py
EYES = 'MARCO'
HEADSCALE = .84      # de foto geeft verhoudingen, geen maat: 1 px = 0,4 mm via de oogafstand


def body(base):
    import numpy as np
    f = {k: w for k, w in FACE.items() if 'eye-height' not in k and k != 'eyebrows/eyebrows-trans-up'}
    f.update({'eyes/@-eye-height2-decr': .15, 'eyebrows/eyebrows-trans-down': .55, 'nose/nose-width1-incr': .12, 'nose/nose-flaring-incr': .25, 'expression/units/caucasian/eye-left-closure': .05, 'expression/units/caucasian/eye-right-closure': .05,
              'expression/units/caucasian/mouth-corner-puller': .10, 'mouth/mouth-upperlip-height-decr': .80})
    v = H.morph(base, 'male', 'young', {'caucasian': 1.0}, muscle=-.05, weight=-.08, height=.10, extra=f, proportions=.35)
    J = base.rig['joints']; v = sculpt(base, v)
    # hoofd als geheel schalen rond de schedelbasis; de hals vloeit over
    c = v[J['head____head']].mean(0); W = base.W; B = H.BI; n0 = v[J['neck01____head']].mean(0)[1]
    w = W[:, B['head']]+W[:, B['jaw']]+W[:, B['neck']]*np.clip((v[:, 1]-n0)/(c[1]-n0), 0, 1); isl = np.arange(len(v)) >= 13380; w = np.clip(w, 0, 1); w = np.where(w > .97, 1, w)
    s = (1+(HEADSCALE-1)*w)[:, None]; base._scale = s; o = c + (v-c)*s; o[:, 1] -= w*(1-HEADSCALE)*.35
    if SNAP and os.path.exists(SNAP): import likeness; o = likeness.apply(o, json.load(open(SNAP)))
    if SNAP: q = (o-(o[J['eye.L____head']].mean(0)*[0, 1, 1]))/1.2; g = np.exp(-((np.abs(q[:, 0])-.50)/.20)**2-((q[:, 1]-.40)/.30)**2-((q[:, 2]+.32)/.35)**2)*(np.arange(len(o)) < 13380); o[:, 2] += .075*g; o[:, 0] += np.sign(q[:, 0])*.022*g     # voorhoofd hoekiger (driekwartfoto)
    if NOSE: o = nose(base, o, NOSE)
    if EYES: import eyes; o = eyes.reshape(base, o, getattr(eyes, EYES))
    return o


NOSE = dict(diep=.32, laag=.034, breed=.36, lach=.15)     # nagemeten op de foto's: punt 6 mm verder naar voren, 3 mm lager, vleugels 9 mm breder


def nose(base, v, S):
    """vergroot het reliëf van de neus t.o.v. het gezichtsvlak en maakt de zijwanden schuin; de lach zet de vleugels verder uit."""
    import numpy as np
    from raster import smooth
    J = base.rig['joints']; e = (v[J['eye.L____head']].mean(0)+v[J['eye.R____head']].mean(0))/2; q = v-e; x, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]; sk = np.arange(len(v)) < 13380
    base._nosey = float(v[sk][np.argmax(np.where((x < .02) & (y > -.6), z, -9)[sk]), 1]); d = np.zeros_like(v)
    zb = np.interp(y, [-.66, -.575, -.43, -.25, -.09], [.300, .272, .238, .213, .200]); r = np.maximum(z-zb, 0); in_ = smooth(.26, .17, x)*smooth(-.625, -.565, y)*smooth(-.05, -.13, y)*sk
    d[:, 2] = r*S['diep']*in_; d[:, 1] = -S['laag']*np.clip(r/.18, 0, 1.2)**1.6*smooth(-.24, -.42, y)*in_
    zr = np.interp(y, [-.60, -.57, -.53, -.50, -.46, -.42, -.35, -.27, -.19, -.13, -.09], [.274, .280, .312, .372, .408, .419, .400, .346, .284, .231, .210]); k = np.clip((zr-z)/np.maximum(zr-.165, .03), 0, 1.3)       # 0 = neusrug, 1 = wang
    wy = np.interp(y, [-.62, -.57, -.54, -.49, -.44, -.38, -.30, -.20, -.12], [0, .30, .72, 1, 1, .92, .66, .30, 0]); m = np.minimum(x, .135)*wy*smooth(.08, .72, k)*smooth(.36, .16, x)*(z > .02)*sk
    d[:, 0] = np.sign(q[:, 0])*m*S['breed']; g = m*S['lach']; base._nosesmile = np.stack([np.sign(q[:, 0])*g, -d[:, 1]*.55+m*.06, -r*in_*.03], 1); return v+d


def sculpt(base, v):
    """handmatige correctie op de fit: smallere, rondere kin (gemeten op de contour in de foto)."""
    import numpy as np
    J = base.rig['joints']; W = base.W; e = (v[J['eye.L____head']].mean(0)+v[J['eye.R____head']].mean(0))/2; u = e[1]-v[J['jaw____tail'][0]][1]
    t = (e[1]-v[:, 1])/u; z = (v[:, 2]-e[2])/u; w = np.clip(W[:, H.BI['head']]+W[:, H.BI['jaw']], 0, 1)*np.clip((z+.80)/.35, 0, 1)
    k = np.interp(t, [.50, .62, .73, .845, .92, 1.0, 1.12, 1.35], [0, .008, .045, .155, .205, .20, .13, 0]); k = np.where(np.arange(len(v)) < 13380, k, 0)
    v = v.copy(); v[:, 0] *= 1-k*w; v[:, 1] += w*(np.arange(len(v)) < 13380)*.055*np.interp(t, [.70, .85, 1.0, 1.15, 1.4], [0, .45, 1, .9, 0]); return v


# stijl van hoofd en haar; andere personages passen hier waarden van aan
STYLE = dict(
    nbrow=1500, gsegs=(10, 6),
    skin='young_caucasian_male/textures/young_lightskinned_male_diffuse2.png', tint=TINT, sat=SAT, flush=.75, wrinkles=.26, lip=(1.0, .93, .95), hairline=HAIRLINE, beard=dict(moust=.85, cheek=0.0, neck=0.02), beardcol='#4a3626', beardamt=.60, beardpaint=('#35261b', '#6a4e38'), nbeard=12500, beardlen=1.0,
    beardcols=('#2a2019', '#33271e', '#3e2f24', '#231a14', '#4d3c2c'), scalp='#2a1c14', brow='#33241b', browcols=('#33261d', '#443226'), hair=('#1b1613', '#231c18', '#2b231d', '#362b23', '#171311', '#463729'), down=('#3a2d24', '#4a3a2e', '#5c4938'), length=1.0, sidelen=1.0, curl=(.085, 1.05), sidecurl=(.05, .8), ntop=760, nside=720, per=(19, 20), segs=(9, 4), hs=HEADSCALE, lashes=48, iris=(.215, .118, .062), beardw=.0030)


MARCO = {**STYLE, 'lach': True, 'boven': (.36, .08, .32, .12), 'opzij': (.22, .30, .60), 'browlen': .027, 'browhair': .0011, 'darkeye': .46, 'wing': .10, 'toplen': [.29, .49, .61, .45], 'sidelen': 1.2, 'hairline': HAIRLINE_M, 'gsegs': (16, 10), 'curl': (.100, 1.2), 'sidecurl': (.055, 1.15), 'segs': (11, 7), 'strand': dict(clump=(.60, .62), frizz=(.0020, .0022), stray=(.012, .012), rad=(.0092, .0095)), 'flush': .55, 'browpaint': .45,
         'brow': '#3a2a20', 'browcols': ('#3a2b21', '#4a382b', '#2f231b'), 'beardpaint': ('#3c2b20', '#6e5340'), 'beardamt': .50, 'nbeard': 20000, 'beardw': .0014, 'nbrow': 3400,
         'beardcols': ('#43342a', '#524034', '#614c3d', '#392c23', '#705846'), 'hair': ('#1f1915', '#28201a', '#322720', '#3f3128', '#1a1512', '#574536'),
         'browline': [(-.21, .078), (-.15, .094), (-.09, .104), (-.03, .110), (.03, .113), (.10, .113), (.16, .105), (.21, .090)], 'browwidth': ([-.21, -.15, -.05, .05, .12, .20], [.017, .031, .035, .032, .025, .010]),
         'beardline': [(0, -.586), (.11, -.58), (.21, -.54), (.28, -.50), (.355, -.42), (.40, -.32), (.46, -.20), (.50, -.085), (.548, -.02), (.60, .10)]}


def build_head(base, v, W, out, S=STYLE):
    """bouwt alle hoofdonderdelen (dm, rustpose) -> lijst (naam, mesh, materiaal, gewichten-bron)."""
    import numpy as np, head as HD
    from PIL import Image
    h = HD.Head(base, v, W, seed=4)
    beard = S['beard']; HAIRLINE = S['hairline']
    base._v = v
    if S.get('lach'): import likeness; h.smilefit = likeness.LACH
    if S.get('zacht'): h.softfit = S['zacht']
    h.hairline, h.beardp = HAIRLINE, beard
    for k, q in (('BROW', 'browline'), ('BROWW', 'browwidth'), ('BEARDLINE', 'beardline')):
        if q in S: setattr(h, k, S[q])
    h.skin(S['skin'], tint=S['tint'], sat=S['sat'], beard=beard, beardcol=S['beardcol'], beardamt=S['beardamt'],
           hair=HAIRLINE, haircol=S['scalp'], flush=S['flush'], wrinkles=S['wrinkles'], brow=S['brow'], lip=S['lip'], darkeye=S.get('darkeye', .25), oren=S.get('oren', 0.))
    base._mouth, base._hs, base._iris, base._tand = h.mouth, S['hs'], S['iris'], S.get('tand', 1)
    def H_up(p, n): t = np.stack([-.35-.2*p[:, 0], .9+0*p[:, 0], -.6+0*p[:, 0]], 1); t -= n*(t*n).sum(1, keepdims=True); return t/np.linalg.norm(t, axis=1, keepdims=True)
    # losse haartjes schilderen: baard, wenkbrauwen, opgeschoren zijkanten
    bm = lambda p: h.beardmask(p, **beard)
    def bflow(p, n):
        t = np.stack([p[:, 0]*.12, -np.ones(len(p)), .15+0*p[:, 0]], 1); mo = (p[:, 1] > h.mouth[1]-.02) & (np.abs(p[:, 0]) < .33*h.u)
        t[mo] = np.stack([np.sign(p[mo, 0])*.8, -.8*np.ones(mo.sum()), .15*np.ones(mo.sum())], 1)
        t -= n*(t*n).sum(1, keepdims=True); return t/np.linalg.norm(t, axis=1, keepdims=True)
    cst = lambda a, b: (lambda p: np.random.default_rng(len(p)).uniform(a, b, len(p)))
    soft = lambda p: h.beardmask(p, **{**beard, 'cheek': .05})**.8
    if beard: h.paint(h.strokes(soft, bflow, 17000, cst(.05, .10), .66, .9, 1), S['beardpaint'][0])
    if beard: h.paint(h.strokes(bm, bflow, 5000, cst(.05, .11), .34, .8, 2), S['beardpaint'][1])
    def browd(p):
        x, y = np.abs(p[:, 0])/h.u, (p[:, 1]-h.eye[1])/h.u - h.browh; bx = x-abs(h.eyeL[0])/h.u; bc = h.browc(bx)
        bw = np.interp(bx, *h.BROWW)
        return HD.smooth(1.25, .5, np.abs(y-bc)/bw)*HD.smooth(-.215, -.12, bx)*HD.smooth(.225, .15, bx)*(p[:, 2] > h.eye[2]-.45*h.u)
    def browf(p, n): bx = np.abs(p[:, 0])/h.u-abs(h.eyeL[0])/h.u; t = np.stack([np.sign(p[:, 0]), np.interp(bx, [-.22, -.16, -.08, .02, .12, .2], [1.6, .9, .35, .12, -.18, -.40]), -.3+0*p[:, 0]], 1); t -= n*(t*n).sum(1, keepdims=True); return t/np.linalg.norm(t, axis=1, keepdims=True)
    h.paint(h.strokes(browd, browf, 2600, cst(.055, .10), .62, .85, 3), S['brow'])
    edge = lambda p: h.hairmask(p, [(a, e-1.5) for a, e in HAIRLINE], 4)*HD.smooth(75, 25, np.abs(h.ang(p)[1]-np.interp(h.ang(p)[0], *np.array(HAIRLINE).T))*6)
    h.paint(h.strokes(edge, lambda p, n: H_up(p, n), 3800, cst(.08, .20), .6, 1.0, 8), S['scalp'])
    side = lambda p: h.hairmask(p, HAIRLINE, 7)*HD.smooth(30, 5, h.ang(p)[1])
    h.paint(h.strokes(side, bflow, 9000, cst(.08, .16), .8, 1.0, 6), S['scalp'])
    sv = lambda a, f, q=88: Image.fromarray((np.clip(a, 0, 1)*255).astype(np.uint8)).save(f'{out}/{f}', quality=q)
    sv(h.c, 'head.webp'); sv(h.nm, 'head_n.webp', 85)
    top = h.top; u = h.u
    # --- haar: gidslokken; naar achteren/omhoog gekamd met kruin achter, golvend, wind van links
    crown = np.array([.06, top-.11, h.C[2]-.55])
    def flow(p, n):
        d = p - crown; r = np.linalg.norm(d, axis=1, keepdims=True); rad = d/np.maximum(r, .05)
        az, el = h.ang(p); f = HD.smooth(80, 45, az)*HD.smooth(24, 44, el)            # voorste kuif
        swirl = np.cross(np.array([0, 1., 0]), rad)*.45
        side = np.stack([np.sign(p[:, 0])*.05, -np.ones(len(p)), -.55+.50*HD.smooth(70, 60, az)*HD.smooth(16, 4, el)], 1)
        s = (HD.smooth(56, 28, el)*HD.smooth(36, 54, az))[:, None]
        fr = np.stack([-.62-.25*p[:, 0], .55+0*az, -.40+0*az], 1)                      # kuif naar achteren en naar zijn rechterkant
        if 'kuif' in S: fr = S['kuif'](p)
        t = (rad*.9 + swirl)*(1-s) + side*s; t = t*(1-f[:, None]) + fr*f[:, None]
        t -= n*(t*n).sum(1, keepdims=True)*.6; return t/np.linalg.norm(t, axis=1, keepdims=True)
    dens = lambda p: h.hairmask(p, HAIRLINE, 3.0)
    hl = np.array(HAIRLINE).T; above = lambda p: h.ang(p)[1]-np.interp(h.ang(p)[0], *hl)
    topw = lambda p: HD.smooth(14, 34, h.ang(p)[1])
    def ltop(p): return np.interp(h.ang(p)[1], [20, 32, 50, 80], S.get('toplen', [.20, .33, .54, .56]))*np.interp(above(p), [0, 5, 14], S.get('aanzet', [.62, .85, 1]))*S['length']*(1+.30*HD.smooth(95, 135, h.ang(p)[0])*HD.smooth(62, 40, h.ang(p)[1]))*(.72+.56*h.rng.random(len(p)))
    tp, sp = S.get('boven'), S.get('opzij', (.12, .05, .50))
    P, N = h.roots(S['ntop'], lambda p: dens(p)*topw(p)*(1+1.2*np.exp(-(np.linalg.norm(p-crown, axis=1)/.45)**2)+S.get('voor', 0)*HD.smooth(62, 40, h.ang(p)[0])*HD.smooth(66, 50, h.ang(p)[1]))); X, NN = h.strands(P, N, flow, ltop, S['gsegs'][0], lift=(lambda p: tp[0]+tp[1]*HD.smooth(66, 50, h.ang(p)[1])*HD.smooth(75, 50, h.ang(p)[0])) if tp else .44, wob=.24, stiff=.62, clear=S.get('vrij', .030), seed=7, grav=(lambda p: tp[2]+tp[3]*HD.smooth(38, 72, h.ang(p)[0])+S.get('val', 0)*HD.smooth(75, 50, h.ang(p)[0])*HD.smooth(58, 44, h.ang(p)[1])) if tp else .10, curl=S['curl'][0], turns=S['curl'][1])
    cols = [HD.srgb(c).round(3).tolist() for c in S['hair']]; edge = lambda P: HD.smooth(9, 0, above(P))[h.kept]
    hs = {**dict(clump=(.24, .42), frizz=(.0009, .0010), stray=(.04, .05), rad=(.0078, .0085), width=.00066, root=(.45, .35)), **S.get('strand', {})}
    guides = {'top': (X, NN, dict(per=S['per'][0], rad=hs['rad'][0], clump=hs['clump'][0], segs=S['segs'][0], width=hs['width'], cols=cols, seed=11, frizz=hs['frizz'][0], root=hs['root'][0], stray=hs['stray'][0], edge=edge(P)))}
    lside = lambda p: np.interp(h.ang(p)[1], [-50, -30, -8, 10, 28, 44], [.09, .11, .13, .145, .18, .25])*S['sidelen']*(1+S.get('wing', .75)*HD.smooth(95, 135, h.ang(p)[0])*HD.smooth(-42, 0, h.ang(p)[1]))*(.65+.7*h.rng.random(len(p)))
    burn = lambda p: HD.smooth(68, 64, h.ang(p)[0])*HD.smooth(8, 1, h.ang(p)[1]) if S.get('lach') else 0*p[:, 0]
    inl = lambda p: 1.*(h.hairmask(p, HAIRLINE, .8) > .6) if S.get('lach') else 1.
    if S.get('lokken'):      # losse krullen die over het voorhoofd vallen
        P, N = h.roots(S['lokken'], lambda p: HD.smooth(-3, 1, above(p))*HD.smooth(17, 10, above(p))*HD.smooth(56, 44, h.ang(p)[0])*np.where(np.abs(p[:, 0]-.16) < .11, .04, np.where(p[:, 0] < .1, 1., .75))); X, NN = h.strands(P, N, flow, lambda p: S['loklen']*(.7+.5*h.rng.random(len(p)))*np.where(p[:, 0] > .15, 1.0, 1.05), S['gsegs'][0], lift=.42, wob=.18, stiff=.66, clear=.012, seed=21, grav=.62, curl=S['lokkrul'][0], turns=S['lokkrul'][1])
        guides['lok'] = (X, NN, dict(per=S['per'][0], rad=hs['rad'][0]*.95, clump=.80, segs=S['segs'][0]+3, width=hs['width'], cols=cols, seed=13, frizz=.0012, root=hs['root'][0], stray=.012, edge=np.zeros(len(X))))
    P, N = h.roots(S['nside'], lambda p: dens(p)*HD.smooth(50, 34, h.ang(p)[1])*(1-burn(p))*inl(p)); X, NN = h.strands(P, N, flow, lside, S['gsegs'][1], lift=sp[0], wob=.20, stiff=sp[2], clear=.011, seed=9, grav=sp[1], curl=S['sidecurl'][0], turns=S['sidecurl'][1])
    guides['side'] = (X, NN, dict(per=S['per'][1], rad=hs['rad'][1], clump=hs['clump'][1], segs=S['segs'][1], width=hs['width'], cols=cols, seed=12, frizz=hs['frizz'][1], root=hs['root'][1], stray=hs['stray'][1], edge=edge(P)))
    # --- baard, wenkbrauwen: echte losse haartjes bovenop de geschilderde laag
    full = lambda p: bm(p)**1.7*np.maximum(HD.smooth(h.mouth[1]+.02, h.mouth[1]-.22, p[:, 1]), 1.0*(np.abs(p[:, 0]) < .34*u)) + bm(p)*np.maximum(.10, .85*HD.smooth(-.40, -.48, (p[:, 2]-h.eye[2])/u))
    blen = lambda p: (.032+.020*np.exp(-((p[:, 0]/u)/.24)**2)*HD.smooth(h.mouth[1]-.05, h.mouth[1]-.22, p[:, 1]))*(.6+.7*h.rng.random(len(p)))
    if beard: P, N = h.roots(S['nbeard'], full)
    cols = [HD.srgb(c) for c in S['beardcols']]
    B = HD.fibers(h, P, N, bflow, lambda p: blen(p)*S['beardlen'], S['beardw'], cols, lift=.26, seed=5)
    P, N = h.roots(S['nbrow'], browd); B2 = HD.fibers(h, P, N, browf, lambda p: S.get('browlen', .036)+S.get('browlen', .036)*.9*h.rng.random(len(p)), S.get('browhair', .0016), [HD.srgb(c) for c in S['browcols']], lift=.10, seed=6)
    # donshaar langs de haarlijn: geen harde rand
    lin = lambda p: h.hairmask(p, [(a, e-1.0) for a, e in HAIRLINE], 4)*HD.smooth(7, 1, above(p))*(h.ang(p)[0] < 57)
    P, N = h.roots(2200, lin); hc = [HD.srgb(c) for c in S['down']]
    if S['down']: B3 = HD.fibers(h, P, N, lambda p, n: flow(p, n), lambda p: .10+.12*h.rng.random(len(p)), .0020, hc, lift=.10, seed=8)
    if S.get('lach'):
        P, N = h.roots(2600, lambda p: h.hairmask(p, HAIRLINE, 2)*HD.smooth(-37, -22, h.ang(p)[1])*np.maximum(burn(p), .5*HD.smooth(12, 4, h.ang(p)[1])*(h.ang(p)[0] < 70))); B = HD.join(B, HD.fibers(h, P, N, lambda p, n: np.stack([.05*np.sign(p[:, 0]), -np.ones(len(p)), .02-.12*h.rng.random(len(p))], 1), lambda p: .062+.050*h.rng.random(len(p)), .0021, [HD.srgb(c) for c in S['hair'][:4]], lift=.13, seed=15))
    B = HD.join(*([B] if beard else []), B2, *([B3] if S['down'] else []), *([lashes(base, v, h, S['lashes'])] if S['lashes'] else []))
    m = h.mesh(); parts = [('head', dict(v=h.v[m['vi']], f=m['f'], n=h.N[m['vi']], uv=m['uv'], src=m['vi']), 'skin'),
                           ('beard', B, 'fiber')]
    return h, parts, guides


def lashes(base, v, h, n=48, col=('#1d1511', '#2c211a')):
    """losse wimpers op de ooglidranden: boven lang en licht gekruld, onder kort en dun."""
    import numpy as np, head as HD
    l = base._lids; rng = np.random.default_rng(3); out = []
    for M, m, ln, up in ((l['U'], int(n*2.6), .056, 1), (l['L'], int(n*.9), .019, -1)):
        x0, x1 = M[0, 0], M[-1, 0]; t = .10+.88*rng.random(m)**.85; x = x0+(x1-x0)*t; f = lambda k: np.interp(x, M[:, 0], M[:, k])
        P = np.stack([x, f(1)+up*.003, f(2)+.004], 1); L = ln*np.interp(t, [0, .25, .7, 1], [.45, .8, 1.0, .8])*rng.uniform(.7, 1.1, m)
        N = np.stack([x*2.6+.10, np.full(m, .30*up), np.full(m, 1.0)], 1); N /= np.linalg.norm(N, axis=1, keepdims=True)
        for sg in (1, -1):
            S = np.array([sg, 1, 1.]); C = l['c']*S
            for seg, (lift, fl) in enumerate(((.62, .55 if up > 0 else -.35),)):
                out.append(HD.fibers(h, P*S+C, N*S, lambda p, k, S=S: np.stack([(x*3.2+.12)*S[0], np.full(m, fl), np.full(m, .55)], 1), lambda p: L, .0011 if up > 0 else .0006, [HD.srgb(c) for c in col], lift=lift, seed=9+up))
    return HD.join(*out)


def extras(base, v, h, P, tf, out, mor):
    """ogen, wimpers, wenkbrauwen, tanden."""
    import numpy as np, os, head as HD
    from PIL import Image
    A = os.environ['MH_ASSETS'] + '/proxies'; W = {}
    for n, path, mat in (('eyes', 'eyes/HighPolyEyes/HighPolyEyes.json', 'eye'),):
        p = H.proxy(f'{A}/{path}'); pv = H.fit(p, v); N = H.normals(pv, p['fv'])
        if n == 'eyes': g = p['vt'][p['ft']].mean(1); q = ~((g[:, 0] > .85) & (g[:, 1] < .15)); p['fv'], p['ft'] = p['fv'][q], p['ft'][q]   # doorzichtig hoornvlies weg
        k, vi, ti = HD.weld_uv(p['fv'], p['ft'])
        P.mesh(n, tf(pv[vi]), k, N[vi], uv=p['vt'][ti], color=eyeshade(base, pv[vi]), mat=mat); W[n] = H.proxy_weights(p, base.W)[vi]
    # gebit: bovenkaak vast, onderkaak beweegt mee met de open mond
    D = morph_deltas(base); mv = h.mouth; hw = .74*getattr(base, '_hs', HEADSCALE)*getattr(base, '_tand', 1)
    lf = hasattr(h, 'smilefit'); up = HD.teeth(np.array([0, mv[1]+(-.009 if lf else -.046), mv[2]-(.085 if lf else .070)]), hw*(1.06 if lf else 1), .30 if lf else .28, h=.160*getattr(base, '_tand', 1) if lf else .125, arc=.090 if lf else .055); lo = HD.teeth(np.array([0, mv[1]-.066, mv[2]-.110]), hw*.9, .30, h=.085, lower=True)
    jaw = base.target(E+'mouth-open')[base.rig['joints']['jaw____tail'][0]]
    P.mesh('teethU', tf(up['v']), up['f'], up['n'], color=up['c'], mat='plain')
    P.mesh('teethL', tf(lo['v']), lo['f'], lo['n'], color=lo['c'], mat='plain', morphs={k: np.repeat((jaw*{'open': 1, 'smile': .16}.get(k, 0))[None], len(lo['v']), 0)/10 for k in D})
    bodyf = base.groups == 'body'; q = HD.island(base, bodyf, (.84, .07)); mf = base.fv[q]; mi = np.unique(mf)
    P.mesh('mouth', tf(v), mf, H.normals(v, base.fv[bodyf]), color=np.tile([.26, .055, .050], (len(v), 1))*np.clip(1+(v[:, 2:3]-mv[2]+.10)*2.6, .06, 1), mat='mouth', morphs=mor(v, np.arange(len(v))))
    e = Image.open(f'{A}/eyes/HighPolyEyes/textures/brownlight_eye.png').convert('RGB'); a = np.asarray(e).astype(float)/255
    H_, W_ = a.shape[:2]; yy, xx = np.mgrid[:H_, :W_]/W_*512.; g = a.mean(-1)
    for cx, cy in ((150, 360), (361, 152)):                                         # beide irissen (raster 512)
        r = np.hypot(xx-cx, yy-cy)/(58*IRIS); an = np.arctan2(yy-cy, xx-cx); m = HD.smooth(1.04, .96, r)[..., None]
        ray = np.clip((g-g[r < 1].mean())*1.1+1, .5, 1.6); base_ = np.array(getattr(base, '_iris', [.215, .118, .062]))*(1.25-.35*np.abs(r-.62)/.4).clip(.6, 1.3)[..., None]*ray[..., None]
        base_ = base_*(1-.75*HD.smooth(.80, 1.0, r))[..., None]; base_ = base_*HD.smooth(.27, .36, r)[..., None] + .008; a = a*(1-m)+m*base_
    a = np.where(np.hypot(xx-478, yy-478)[..., None] < 32, a, a*np.array([.93, .90, .88])); Image.fromarray((a.clip(0, 1)*255).astype(np.uint8)).save(f'{out}/eye.webp', quality=88)
    return W


IRIS = 1.20     # iris 11,5 mm op deze oogbol


def eyeshade(base, p):
    import numpy as np, head as HD
    l = base._lids; q = np.c_[np.abs(p[:, 0]), p[:, 1:]]-l['c']; U, L = l['U'], l['L']; x = q[:, 0]; du = np.interp(x, U[:, 0], U[:, 1])-q[:, 1]; dl = q[:, 1]-np.interp(x, L[:, 0], L[:, 1])
    k = (.22+.78*HD.smooth(-.004, .046, du))*(.62+.38*HD.smooth(-.004, .022, dl))*(.55+.45*HD.smooth(U[-1, 0], U[-1, 0]-.06, x)); c = np.repeat(k[:, None], 3, 1)
    w = HD.smooth(U[0, 0]+.050, U[0, 0]+.022, x)[:, None]*.8; return np.clip(c*(1-w)+np.array([.62, .30, .26])*(.5+.5*c)*w, 0, 1)


E = 'expression/units/caucasian/'
MORPHS = {   # naam -> {target: gewicht}
    'blink': {E+'eye-left-closure': 1, E+'eye-right-closure': 1},
    'smile': {E+'mouth-corner-puller': .70, E+'mouth-upward-retraction': .95, E+'mouth-retraction': 1.15, E+'mouth-parling': .55, E+'eye-left-closure': .13, E+'eye-right-closure': .13, 'cheek/l-cheek-trans-up': .5, 'cheek/r-cheek-trans-up': .5, 'cheek/l-cheek-volume-incr': .35, 'cheek/r-cheek-volume-incr': .35},
    'soft': {E+'mouth-corner-puller': .80, E+'mouth-retraction': .50, E+'mouth-upward-retraction': .12, 'cheek/l-cheek-trans-up': .3, 'cheek/r-cheek-trans-up': .3, 'cheek/l-cheek-volume-incr': .2, 'cheek/r-cheek-volume-incr': .2},      # glimlach met gesloten lippen
    'open': {E+'mouth-open': 1.0},
    'brows': {E+'eyebrows-left-up': .8, E+'eyebrows-right-up': .8, E+'eyebrows-left-inner-up': .3, E+'eyebrows-right-inner-up': .3},
    'frown': {E+'eyebrows-left-down': 1, E+'eyebrows-right-down': 1},
}


def morph_deltas(base):
    """gezichtsuitdrukkingen op het basismesh (dm)."""
    import numpy as np
    D = {k: sum(base.target(t)*w for t, w in d.items())*base._scale for k, d in {**MORPHS, **getattr(base, '_morphs', {})}.items()}
    if getattr(base, '_lids', None) and hasattr(base, '_v'): D['smile'] = D['smile'] - sum(base.target(E+f'eye-{a}-closure') for a in ('left', 'right'))*.13*base._scale      # knijpen doet eyes.squint
    if getattr(base, '_nosesmile', None) is not None: D['smile'] = D['smile']+base._nosesmile; D['soft'] = D['soft']+base._nosesmile*.4
    if hasattr(base, '_mouth'):       # onderlip in de lach: U- in plaats van V-vorm
        v, m = base._v, base._mouth; x = np.abs(v[:, 0]); d = m[1]-.004-v[:, 1]; xc = .262
        cur = np.interp(x, [0, .063, .108, .179, .214, .243, xc], [-.067, -.052, -.032, .015, .041, .068, .100]); want = .100-.160*(1-np.clip(x/xc, 0, 1)**2.7)
        w = np.where(d > 0, np.exp(-(d/.13)**2), np.exp(-(d/.012)**2))*(v[:, 2] > m[2]-.35)*(x < xc)*(np.abs(d) < .45); D['smile'][:, 1] += (want-cur)*w
    return D


def head_morphs(base, h):
    """uitdrukkingen op het verfijnde hoofd: {naam: (verplaatsing, normaalverschil)}, plus de bijgewerkte basisversie voor de mondholte."""
    import numpy as np, eyes, likeness
    D = morph_deltas(base); M = {k: h.S@d for k, d in D.items()}
    if getattr(base, '_lids', None): M['blink'] = eyes.close(base, h.v)*(~h.pin)[:, None]; sq = eyes.squint(base, h.v)*(~h.pin)[:, None]; M['smile'] = M['smile']+sq; M['soft'] = M['soft']+sq*.75
    if hasattr(h, 'smilefit'): D['smile'], M['smile'] = likeness.smile(base, h, D['smile'], M['smile'], h.smilefit)
    if hasattr(h, 'softfit'): D['soft'], M['soft'] = likeness.smile(base, h, D['soft'], M['soft'], h.softfit)
    n0 = h.N; out = {}
    for k, d in M.items(): _n = H.normals(h.v+d, h.fv)-H.normals(h.v, h.fv); _n[h.pin] = 0; out[k] = (d, _n)
    return out, D
