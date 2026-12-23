"""Wereld -> pack: per wijk en materiaal samengevoegd. Lichtkaart (uv2) of licht per vertex (aL)."""
import numpy as np
import pack


KEYS = ('v', 'n', 'uv', 'c', 'uv2', 'l', 'l2')


def weld(p):
    """identieke hoekpunten samenvoegen."""
    q = dict(v=2000, n=60, uv=2000, c=200, uv2=40000, l=200, l2=200); k = np.round(np.concatenate([p[a]*q[a] for a in KEYS if p.get(a) is not None], 1)).astype(np.int64); _, i, inv = np.unique(k, axis=0, return_index=True, return_inverse=True); r = {a: (None if p.get(a) is None else p[a][i]) for a in KEYS}; f = inv.ravel()[p['f']]; r['f'] = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]; return r


def groups(K):
    """[(naam, samengevoegd)]; lichtkaart (k) en licht per vertex (v) apart."""
    ks = []; [ks.append(k) for p in K.p if (k := (p['chunk'], p['mat'], p['lm'] is not None)) not in ks]; out = []
    for ch, m, lm in ks:
        ps = [p for p in K.p if (p['chunk'], p['mat'], p['lm'] is not None) == (ch, m, lm)]; n = np.cumsum([0]+[len(p['v']) for p in ps]); g = lambda k: np.concatenate([p[k] for p in ps]) if all(p.get(k) is not None for p in ps) else None
        out.append((f"{ch}|{m}|{'k' if lm else 'v'}", dict(v=g('v'), f=np.concatenate([p['f']+o for p, o in zip(ps, n)]), n=g('n'), uv=g('uv'), c=g('c'), uv2=g('uv2') if lm else None, l=g('l'), l2=g('l2'))))
    return out


def write(K, path, data=None, raw=None):
    P = pack.Pack()
    for k, (a, kw) in (raw or {}).items(): P.raw(k, a, **kw)
    for n, m in groups(K): w = weld(m); P.mesh(n, w['v'], w['f'], w['n'], uv=w['uv'], uv2=w['uv2'], color=np.sqrt(np.clip(w['c'], 0, 1)), light=w['l'], light2=w['l2'], mat=n.split('|')[1])
    P.h['data'].update(data or {}); s = P.save(path); print(path, round(s/1e6, 2), 'MB', sum(len(m['f']) for _, m in groups(K)), 'driehoeken', len(P.h['meshes']), 'stukken'); return P
