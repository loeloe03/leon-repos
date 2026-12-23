"""Koopwaar uit de simulaties: zuinige versies van de kleding en sloffen."""
import os
import numpy as np
import garment as G
from kit import autosmooth, nz, lin

SIM = os.environ.get('SP', '.')+'/sim'; OUT = os.environ.get('SP', '.')+'/build/wares.npz'


def cut(V, F, n):
    if len(F) > 30000: V, F = G.decimate(V, F, 9000/len(F)); V = G.relax(V, F, 3)
    return G.decimate(V, F, n/len(F))


def make():
    import shoes; o = {}
    for k, f, n, sq in (('djel', 'marco_djellaba', 520, .30), ('jas', 'marco_jacket', 420, .42), ('shirt', 'marco_tee', 300, .42)):
        z = np.load(f'{SIM}/{f}.npz'); V, F = cut(z['V'].astype(float), z['F'].astype(int), n); c = np.median(V[:, 2]); V[:, 2] = (V[:, 2]-c)*sq; x = np.abs(V[:, 0]); V[:, 0] = np.sign(V[:, 0])*np.where(x > .20, .20+(x-.20)*.62, x); i, F, N = autosmooth(V, F, 70); V = V[i]; o[k] = (V, F, N, np.stack([V[:, 0], V[:, 1]], 1)*4, np.ones((len(V), 3)), V[:, 1].max())
    from persons import Person
    P = Person('marco'); v, f, _ = shoes.babouche(P); v, f = G.decimate(v, f, 130/len(f)); c = np.array([v[:, 0].mean(), v[:, 1].min(), v[:, 2].mean()]); v = v-c; i, f, N = autosmooth(v, f, 60); v = v[i]; up = np.clip(v[:, 1:2]*9, 0, 1); V = np.concatenate([v+[-.052, 0, 0], v*[-1, 1, 1]+[.052, 0, 0]]) if np.median(v[:, 0]) > -9 else v; FF = np.concatenate([f, f[:, ::-1]+len(v)]); N = np.concatenate([N, N*[-1, 1, 1]]); o['slof'] = (V, FF, N, V[:, [0, 2]]*4, np.repeat(.55+.45*np.tile(up, (2, 1)), 3, 1), .08)
    a = np.linspace(0, 2*np.pi, 15)[:-1]; pr = np.array([(.088, 0), (.092, .004), (.080, .10), (.072, .104), (0, .105)]); V = np.concatenate([np.stack([np.sin(a)*r, 0*a+y, np.cos(a)*r*1.12], 1) for r, y in pr]); I = np.arange(70).reshape(5, 14); J = np.roll(I, -1, 1); F = np.concatenate([np.stack([I[:-1], J[:-1], J[1:]], -1).reshape(-1, 3), np.stack([I[:-1], J[1:], I[1:]], -1).reshape(-1, 3)]); i, F, N = autosmooth(V, F, 40); V = V[i]; C = np.ones((len(V), 3)); t = np.array([[0, .106, 0], [.055, .108, .055], [.068, .095, .062], [.070, .03, .064]]); d = np.array([.004, 0, -.004]); T = np.concatenate([t-d, t+d]); TF = np.array([[k, k+4, k+5] for k in range(3)]+[[k, k+5, k+1] for k in range(3)]); TF = np.concatenate([TF, TF[:, ::-1]]); o['fez'] = (np.concatenate([V, T]), np.concatenate([F, TF+len(V)]), np.concatenate([N, np.tile(nz([.6, .5, .6]), (8, 1))]), np.zeros((len(V)+8, 2)), np.concatenate([C, np.full((8, 3), .03)]), .105)
    np.savez(OUT, **{f'{k}_{i}': a for k, t in o.items() for i, a in enumerate(t)})


def load():
    if not os.path.exists(OUT): make()
    z = np.load(OUT); M = dict(djel='cloth', jas='leather', shirt='cloth', slof='leather', fez='cloth'); return {k: dict(v=z[k+'_0'], f=z[k+'_1'], n=z[k+'_2'], uv=z[k+'_3'], c=z[k+'_4'], top=float(z[k+'_5']), mat=M[k]) for k in M}


if __name__ == '__main__': make()
