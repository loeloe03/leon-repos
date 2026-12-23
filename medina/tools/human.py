"""Mens-bibliotheek: MakeHuman-basismesh (CC0) + morph targets -> geposeerd, geskind lichaam.
Eenheden: meters, Y omhoog, gezicht naar +Z, linkerkant van de persoon = +X."""
import json, os, re
import numpy as np

MH = os.environ.get('MH_DATA', '/home/user/makehumancommunity/makehuman/makehuman/data')
PX = os.environ.get('MH_ASSETS', '')   # map met proxies/ en skins/ (npm: makehuman-data/public/data)

# --- vereenvoudigd skelet ------------------------------------------------
BONES = ['hips', 'spine', 'chest', 'neck', 'head', 'jaw']
for s in 'LR':
    BONES += [b + s for b in ('clav', 'uparm', 'loarm', 'hand', 'fing', 'thumb', 'thigh', 'shin', 'foot', 'toe')]
PARENT = {'hips': None, 'spine': 'hips', 'chest': 'spine', 'neck': 'chest', 'head': 'neck', 'jaw': 'head'}
for s in 'LR':
    PARENT.update({'clav'+s: 'chest', 'uparm'+s: 'clav'+s, 'loarm'+s: 'uparm'+s, 'hand'+s: 'loarm'+s,
                   'fing'+s: 'hand'+s, 'thumb'+s: 'hand'+s, 'thigh'+s: 'hips', 'shin'+s: 'thigh'+s,
                   'foot'+s: 'shin'+s, 'toe'+s: 'foot'+s})
BI = {b: i for i, b in enumerate(BONES)}
HEADJ = {'hips': 'spine05', 'spine': 'spine04', 'chest': 'spine02', 'neck': 'neck01', 'head': 'head', 'jaw': 'jaw'}
for s in 'LR':
    d = '.' + s
    HEADJ.update({'clav'+s: 'clavicle'+d, 'uparm'+s: 'upperarm01'+d, 'loarm'+s: 'lowerarm01'+d, 'hand'+s: 'wrist'+d,
                  'fing'+s: 'finger3-1'+d, 'thumb'+s: 'finger1-1'+d, 'thigh'+s: 'upperleg01'+d, 'shin'+s: 'lowerleg01'+d,
                  'foot'+s: 'foot'+d, 'toe'+s: 'toe2-1'+d})


def _map_bone(b):
    s = b[-1] if b.endswith(('.L', '.R')) else ''
    n = b[:-2] if s else b
    if n in ('root', 'spine05', 'pelvis'): return 'hips'
    if n in ('spine04', 'spine03'): return 'spine'
    if n in ('spine02', 'spine01', 'breast'): return 'chest'
    if n == 'clavicle' or n == 'shoulder01': return 'clav' + s
    if n.startswith('neck'): return 'neck'
    if n.startswith('upperarm'): return 'uparm' + s
    if n.startswith('lowerarm'): return 'loarm' + s
    if n == 'wrist' or n.startswith('metacarpal'): return 'hand' + s
    if n.startswith('finger1'): return 'thumb' + s
    if n.startswith('finger'): return 'fing' + s
    if n.startswith('upperleg'): return 'thigh' + s
    if n.startswith('lowerleg'): return 'shin' + s
    if n == 'foot': return 'foot' + s
    if n.startswith('toe'): return 'toe' + s
    if n in ('jaw', 'oris04', 'oris06', 'oris07', 'oris02') or n.startswith(('tongue', 'special04')): return 'jaw'
    return 'head'


class Base:
    def __init__(self):
        v, vt, faces, groups = [], [], [], []
        g = None
        for l in open(f'{MH}/3dobjs/base.obj'):
            p = l.split()
            if not p: continue
            if p[0] == 'v': v.append([float(x) for x in p[1:4]])
            elif p[0] == 'vt': vt.append([float(x) for x in p[1:3]])
            elif p[0] == 'g': g = p[1]
            elif p[0] == 'f':
                a = [q.split('/') for q in p[1:]]
                faces.append(([int(q[0])-1 for q in a], [int(q[1])-1 for q in a])); groups.append(g)
        self.v = np.array(v); self.vt = np.array(vt)
        self.groups = np.array(groups)
        q = [f if len(f[0]) == 4 else (f[0]+f[0][-1:], f[1]+f[1][-1:]) for f in faces]
        self.fv = np.array([f[0] for f in q]); self.ft = np.array([f[1] for f in q])
        self.rig = json.load(open(f'{MH}/rigs/default.mhskel'))
        wj = json.load(open(f'{MH}/rigs/default_weights.mhw'))['weights']
        W = np.zeros((len(v), len(BONES)))
        for b, l in wj.items():
            a = np.array(l)
            if len(a): np.add.at(W[:, BI[_map_bone(b)]], a[:, 0].astype(int), a[:, 1])
        self.W = W / np.maximum(W.sum(1, keepdims=True), 1e-9)
        self._t = {}

    def target(self, name):
        if name not in self._t:
            d = np.zeros_like(self.v)
            for l in open(f'{MH}/targets/{name}.target'):
                p = l.split()
                if len(p) == 4 and p[0][0] != '#': d[int(p[0])] = [float(x) for x in p[1:]]
            self._t[name] = d
        return self._t[name]


def morph(base, gender='male', age='young', race=None, muscle=0.0, weight=0.0, height=0.0, extra=None, proportions=0.0):
    """muscle/weight/height in -1..1. extra: {targetnaam: gewicht}; '@' in de naam = beide zijden (l/r)."""
    v = base.v.copy()
    ages = age if isinstance(age, dict) else {age: 1.0}
    race = race or {'caucasian': 1.0}
    lv = lambda x, lo, hi: [(lo if x < 0 else hi, abs(x)), ('average' + lo[3:], 1 - abs(x))]
    for a, wa in ages.items():
        for r, wr in race.items(): v += base.target(f'macrodetails/{r}-{gender}-{a}') * wa * wr
        for m, wm in lv(muscle, 'minmuscle', 'maxmuscle'):
            for w, ww in lv(weight, 'minweight', 'maxweight'):
                if wm * ww * wa < 1e-6: continue
                v += base.target(f'macrodetails/universal-{gender}-{a}-{m}-{w}') * wa * wm * ww
                if height:
                    v += base.target(f'macrodetails/height/{gender}-{a}-{m}-{w}-{"min" if height<0 else "max"}height') * wa*wm*ww*abs(height)
                if proportions:
                    v += base.target(f'macrodetails/proportions/{gender}-{a}-{m}-{w}-{"uncommon" if proportions<0 else "ideal"}proportions') * wa*wm*ww*abs(proportions)
    for k, w in (extra or {}).items():
        for n in ([k.replace('@', 'l'), k.replace('@', 'r')] if '@' in k else [k]): v += base.target(n) * w
    return v


def relax_hands(base, v, adduct=.72, curl=(14, 20, 16), thumb=14):
    """vingers uit de spreidstand: dichter bij elkaar en licht gekromd (op meshniveau, met de volledige vingergewichten)."""
    J = base.rig['joints']; wj = json.load(open(f'{MH}/rigs/default_weights.mhw'))['weights']; v = v.copy()
    for s in 'LR':
        jp = lambda n: v0[J[f'{n}.{s}____head']].mean(0); tail = lambda n: v0[J[f'{n}.{s}____tail']].mean(0); v0 = v.copy(); w = jp('wrist'); k = {f: jp(f'finger{f}-1') for f in (2, 3, 4, 5)}
        n = np.cross(k[2]-w, k[5]-w); n /= np.linalg.norm(n); bend = sum((tail(f'finger{f}-3')-k[f]) - (jp(f'finger{f}-2')-k[f])*np.linalg.norm(tail(f'finger{f}-3')-k[f])/np.linalg.norm(jp(f'finger{f}-2')-k[f]) for f in (2, 3, 4, 5)); n = n*np.sign(n@bend)      # n wijst naar de handpalm
        d3 = tail('finger3-3')-k[3]; d3 -= n*(d3@n); d3 /= np.linalg.norm(d3)
        for f in (1, 2, 3, 4, 5):
            P = [jp(f'finger{f}-{i}') for i in (1, 2, 3)]; d = tail(f'finger{f}-3')-P[0]; M = np.eye(3); T = np.zeros(3); dv = np.zeros_like(v); wt = np.zeros(len(v))
            if f > 1: dp = d-n*(d@n); dp /= np.linalg.norm(dp); a = np.degrees(np.arctan2(np.cross(dp, d3)@n, dp@d3))*adduct; ax = np.cross(d/np.linalg.norm(d), n); cu = np.array(curl)*(1+.12*(f-3))
            else: a = 0; ax = np.cross(d/np.linalg.norm(d), (k[3]-P[0])-d*((k[3]-P[0])@d)/(d@d)); cu = np.array([thumb, thumb*.7, thumb*.5])
            ax /= np.linalg.norm(ax)
            for i in range(3):
                R = rot(ax, cu[i]) @ (rot(n, a) if i == 0 else np.eye(3)); c = M@P[i]+T; Mn = M@R; T = c-Mn@P[i]; M = Mn; l = np.array(wj[f'finger{f}-{i+1}.{s}']); ix, ww = l[:, 0].astype(int), l[:, 1]; dv[ix] += ww[:, None]*(v0[ix]@M.T+T-v0[ix]); wt[ix] += ww
            v += dv
    return v


def joints(base, v):
    J = base.rig['joints']; B = base.rig['bones']
    j = np.array([v[J[B[HEADJ[b]]['head']]].mean(0) for b in BONES])
    return j


def rot(axis, deg):
    a = np.asarray(axis, float); a /= np.linalg.norm(a); t = np.radians(deg)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t)*K + (1-np.cos(t))*K@K


def between(a, b):
    a = a/np.linalg.norm(a); b = b/np.linalg.norm(b); c = np.cross(a, b); s = np.linalg.norm(c)
    return np.eye(3) if s < 1e-8 else rot(c, np.degrees(np.arctan2(s, a@b)))


def relax_pose(j, spread=11, elbow=16, legs=1.0):
    """wereldrotaties per bot: armen hangen losjes, voeten recht vooruit."""
    R = {b: np.eye(3) for b in BONES}
    for s, sg in (('L', 1), ('R', -1)):
        up = j[BI['loarm'+s]] - j[BI['uparm'+s]]; lo = j[BI['hand'+s]] - j[BI['loarm'+s]]
        t = np.radians(spread)
        d1 = np.array([sg*np.sin(t), -np.cos(t), -0.05])
        d2 = np.array([sg*np.sin(t*0.45), -np.cos(np.radians(elbow)), np.sin(np.radians(elbow))])
        R['clav'+s] = rot([0, 0, 1], -sg*5)
        R['uparm'+s] = between(up, d1)
        R['loarm'+s] = between(lo, d2) @ rot(lo, -sg*18)
        R['hand'+s] = R['fing'+s] = R['thumb'+s] = R['loarm'+s]
        # vingers licht krom: kantel om de as dwars op de hand
        ax = np.cross(j[BI['fing'+s]] - j[BI['hand'+s]], [0, 0, 1.0])
        R['fing'+s] = R['hand'+s] @ rot(j[BI['thumb'+s]] - j[BI['fing'+s]], sg*22)
        th = j[BI['shin'+s]] - j[BI['thigh'+s]]
        R['thigh'+s] = between(th, th*np.array([0.45, 1, 1])*legs + th*(1-legs))
        sh = j[BI['foot'+s]] - j[BI['shin'+s]]
        R['shin'+s] = between(sh, sh*np.array([0.35, 1, 1]))
        ft = j[BI['toe'+s]] - j[BI['foot'+s]]
        R['foot'+s] = R['toe'+s] = rot([0, 1, 0], -sg*(np.degrees(np.arctan2(sg*ft[0], ft[2])) - 6))
    return R


def pose_mats(j, R):
    """globale 4x4 matrices die rustpunten naar de pose brengen + nieuwe gewrichten."""
    M = np.zeros((len(BONES), 4, 4)); nj = np.zeros_like(j)
    for b in BONES:
        i = BI[b]; p = PARENT[b]
        nj[i] = j[i] if p is None else (M[BI[p]] @ np.append(j[i], 1))[:3]
        M[i, :3, :3] = R[b]; M[i, :3, 3] = nj[i] - R[b] @ j[i]; M[i, 3, 3] = 1
    return M, nj


def skin(v, W, M):
    T = np.einsum('vb,bij->vij', W, M)
    return np.einsum('vij,vj->vi', T[:, :3, :3], v) + T[:, :3, 3]


def proxy(path):
    """leest een MakeHuman-proxy (three.js JSON v3) -> dict met quads, uv's en koppeling aan de basismesh."""
    d = json.load(open(path)); f = d['faces']; i = 0; Q, T = [], []
    while i < len(f):
        t = f[i]; n = 4 if t & 1 else 3; i += 1
        q = f[i:i+n]; i += n
        if t & 2: i += 1
        u = f[i:i+n]; i += n
        assert t & ~11 == 0, t
        if n == 3: q = q + q[-1:]; u = u + u[-1:]
        Q.append(q); T.append(u)
    return dict(fv=np.array(Q), ft=np.array(T), vt=np.array(d['uvs'][0]).reshape(-1, 2),
                ref=np.array(d['ref_vIdxs']), w=np.array(d['weights']), off=np.array(d['offsets']), meta=d['metadata'])


def fit(p, v):
    m = p['meta']; s = np.ones(3)
    for k, ax in (('x_scale', 0), ('y_scale', 1), ('z_scale', 2)):
        if k in m and m[k]:
            a, b, den = m[k][0], m[k][1], m[k][2]
            s[ax] = abs(v[int(a), ax] - v[int(b), ax]) / float(den)
    return np.einsum('ij,ijk->ik', p['w'], v[p['ref']]) + p['off']*s


def proxy_weights(p, W):
    w = np.einsum('ij,ijk->ik', p['w'], W[p['ref']]); w = np.maximum(w, 0)
    return w / np.maximum(w.sum(1, keepdims=True), 1e-9)


def normals(v, fv):
    n = np.cross(v[fv[:, 2]] - v[fv[:, 0]], v[fv[:, 3]] - v[fv[:, 1]]); N = np.zeros_like(v)
    for k in range(4): np.add.at(N, fv[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
