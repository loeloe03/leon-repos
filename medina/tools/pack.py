"""Compact binair formaat voor meshes: JSON-kop + gequantiseerde buffers. Zie src/pack.js voor de lezer."""
import json, struct
import numpy as np


def tri(fv):
    a = np.concatenate([fv[:, [0, 1, 2]], fv[:, [0, 2, 3]]]) if fv.shape[1] == 4 else fv
    return a[(a[:, 0] != a[:, 1]) & (a[:, 1] != a[:, 2]) & (a[:, 0] != a[:, 2])]


def weld_uv(fv, ft):
    """splits vertices op uv-naden: geeft (nieuwe faces, vertex-index, uv-index)."""
    key = fv.astype(np.int64) * (ft.max() + 1) + ft
    u, inv = np.unique(key.ravel(), return_inverse=True)
    return inv.reshape(fv.shape), (u // (ft.max() + 1)).astype(int), (u % (ft.max() + 1)).astype(int)


class Pack:
    def __init__(self): self.h = {'meshes': {}, 'data': {}}; self.b = bytearray()

    def _add(self, a):
        while len(self.b) % 4: self.b.append(0)
        o = len(self.b); self.b += a.tobytes(); return [o, int(a.size)]

    def _q16(self, a):
        lo, hi = a.min(0), a.max(0); s = np.maximum(hi - lo, 1e-6)
        q = np.round((a - lo) / s * 65535).astype(np.uint16)
        return {'at': self._add(q), 'lo': lo.round(6).tolist(), 's': s.round(6).tolist()}

    def mesh(self, name, v, f, n=None, uv=None, uv2=None, color=None, W=None, morphs=None, mat=None, tg=None, light=None, light2=None, **extra):
        f = tri(np.asarray(f)); m = {'nv': len(v), 'mat': mat, **extra}
        # niet-gebruikte vertices weggooien
        used = np.unique(f); re = np.full(len(v), -1); re[used] = np.arange(len(used)); f = re[f]
        pick = lambda a: None if a is None else np.asarray(a)[used]
        v, n, uv, uv2, color, W = map(pick, (v, n, uv, uv2, color, W)); m['nv'] = len(v)
        m['p'] = self._q16(np.asarray(v, float))
        if n is None:
            fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); n = np.zeros_like(v)
            for k in range(3): np.add.at(n, f[:, k], fn)
        n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        m['n'] = self._add(np.round(np.c_[n, np.zeros(len(n))] * 127).astype(np.int8))
        if uv is not None: m['uv'] = self._q16(np.asarray(uv, float))
        if uv2 is not None: m['uv2'] = self._q16(np.asarray(uv2, float))
        if color is not None:
            c = np.asarray(color, float)
            if c.shape[1] == 3: c = np.c_[c, np.ones(len(c))]
            m['c'] = self._add(np.round(np.clip(c, 0, 1) * 255).astype(np.uint8))
        if light is not None: m['l'] = self._add(np.round(np.clip(np.asarray(light, float)[used], 0, 1)*255).astype(np.uint8))   # gebakken licht per vertex
        if light2 is not None: m['l2'] = self._add(np.round(np.clip(np.asarray(light2, float)[used], 0, 1)*255).astype(np.uint8))   # schakelbare lampen
        if tg is not None: m['t'] = self._add(np.round(np.clip(np.asarray(tg, float)[used], -1, 1)*127).astype(np.int8))   # strengrichting + breedte met teken
        if W is not None:
            idx = np.argsort(-W, axis=1)[:, :4]; w = np.take_along_axis(W, idx, 1); w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
            q = np.round(w * 255).astype(int); q[:, 0] += 255 - q.sum(1)
            m['si'] = self._add(idx.astype(np.uint8)); m['sw'] = self._add(q.astype(np.uint8))
        if morphs:
            m['morphs'] = {}
            for k, d in morphs.items():
                d, dn = d if isinstance(d, tuple) else (d, None); d = np.asarray(d)[used]; s = max(np.abs(d).max(), 1e-6)
                m['morphs'][k] = {'at': self._add(np.round(d / s * 32767).astype(np.int16)), 's': float(s)}
                if dn is not None: m['morphs'][k]['n'] = self._add(np.round(np.clip(np.c_[np.asarray(dn)[used], np.zeros(len(d))], -1, 1)*127).astype(np.int8))      # verandering van de normaal
        m['i'] = self._add(f.astype(np.uint16 if len(v) < 65536 else np.uint32).ravel()); m['i32'] = len(v) >= 65536
        self.h['meshes'][name] = m
        return m

    def guides(self, name, X, NN, L, edge=None, **extra):
        """haar-gidsen (n, m, 3) met schedelnormalen; de losse haren groeien bij het laden (src/hair.js)."""
        n, m = X.shape[:2]; e = np.zeros(n*m) if edge is None else np.repeat(np.clip(edge, 0, 1), m); self.h['data'].setdefault('guides', {})[name] = {'n': n, 'm': m, 'p': self._q16(X.reshape(-1, 3)), 'nn': self._add(np.round(np.c_[NN.reshape(-1, 3), e]*127).astype(np.int8)), **extra}

    def raw(self, name, a, **kw): self.h['data'].setdefault('raw', {})[name] = {'at': self._add(np.asarray(a, np.uint8).ravel()), 'shape': list(a.shape), **kw}

    def save(self, path):
        h = json.dumps(self.h, separators=(',', ':')).encode()
        h += b' ' * (-(len(h) + 8) % 4)
        open(path, 'wb').write(b'MDN1' + struct.pack('<I', len(h)) + h + bytes(self.b))
        return len(self.b)
