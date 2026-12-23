"""UV-rasterisatie: bakt vertex-attributen naar een texture en verft in 3D-ruimte."""
import numpy as np
from scipy import ndimage as ndi


def bake(uv, tris, attrs, res):
    """uv (n,2) 0..1 met v omhoog; attrs (n,k). geeft (h,w,k) en masker."""
    W, H = (res, res) if np.isscalar(res) else res
    P = np.c_[uv[:, 0] * W - .5, (1 - uv[:, 1]) * H - .5]
    out = np.zeros((H, W, attrs.shape[1]), np.float32); mask = np.zeros((H, W), bool)
    for t in tris:
        a, b, c = P[t]
        x0, x1 = int(max(np.floor(min(a[0], b[0], c[0])), 0)), int(min(np.ceil(max(a[0], b[0], c[0])), W - 1))
        y0, y1 = int(max(np.floor(min(a[1], b[1], c[1])), 0)), int(min(np.ceil(max(a[1], b[1], c[1])), H - 1))
        if x1 < x0 or y1 < y0: continue
        d = (b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1])
        if abs(d) < 1e-12: continue
        X, Y = np.meshgrid(np.arange(x0, x1+1), np.arange(y0, y1+1))
        w1 = ((X-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(Y-a[1])) / d
        w2 = ((b[0]-a[0])*(Y-a[1]) - (X-a[0])*(b[1]-a[1])) / d
        w0 = 1 - w1 - w2; e = -0.02
        m = (w0 >= e) & (w1 >= e) & (w2 >= e)
        if not m.any(): continue
        A = w0[m][:, None]*attrs[t[0]] + w1[m][:, None]*attrs[t[1]] + w2[m][:, None]*attrs[t[2]]
        out[Y[m], X[m]] = A; mask[Y[m], X[m]] = True
    return out, mask


def pad(img, mask, px=16):
    """vul rond de eilanden met de dichtstbijzijnde kleur, tegen naden."""
    d, (iy, ix) = ndi.distance_transform_edt(~mask, return_indices=True)
    out = img[iy, ix]; return out


def vnoise(p, freq, seed=0):
    """gladde 3D-ruis in -1..1 op punten p (...,3)."""
    rng = np.random.default_rng(seed); n = 32
    g = rng.uniform(-1, 1, (n, n, n)).astype(np.float32)
    q = np.moveaxis(np.asarray(p) * freq, -1, 0) % n
    return ndi.map_coordinates(g, q.reshape(3, -1), order=1, mode='grid-wrap').reshape(q.shape[1:])


def fbm(p, freq, oct=4, seed=0, gain=.5):
    s = 0; a = 1; t = 0
    for i in range(oct): s = s + a * vnoise(np.asarray(p) + i * 7.31, freq * 2**i, seed + i); t += a; a *= gain
    return s / t


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def normalmap(h, strength):
    """hoogtekaart -> tangent-space normalmap (OpenGL, +Y omhoog)."""
    gx = ndi.sobel(h, 1) / 8 * strength; gy = ndi.sobel(h, 0) / 8 * strength
    n = np.dstack([-gx, gy, np.ones_like(h)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * .5 + .5
