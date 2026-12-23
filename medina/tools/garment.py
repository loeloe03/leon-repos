"""Kleding: offset-oppervlak van het lichaam -> stofsimulatie (Blender) -> lowpoly + normalmap.
Alles in meters, y omhoog."""
import os, sys, time
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage import measure
import human as H


def dense(v, fv, n=400000, seed=0):
    T = np.concatenate([fv[:, [0, 1, 2]], fv[:, [0, 2, 3]]]); a, b, c = v[T[:, 0]], v[T[:, 1]], v[T[:, 2]]
    cr = np.cross(b-a, c-a); ar = np.linalg.norm(cr, axis=1); rng = np.random.default_rng(seed)
    k = rng.choice(len(T), n, p=ar/ar.sum()); r = rng.random((n, 2)); m = r.sum(1) > 1; r[m] = 1-r[m]
    return a[k]+r[:, :1]*(b-a)[k]+r[:, 1:]*(c-a)[k], cr[k]/np.maximum(ar[k][:, None], 1e-12)


def shell(v, fv, lo, hi, offset, h=.008, blur=1.2, extra=None):
    """offset-oppervlak op afstand offset(p) van het lichaam binnen de doos lo..hi."""
    P, N = dense(v, fv); t = cKDTree(P); n = np.ceil((np.array(hi)-lo)/h).astype(int)
    g = np.stack(np.meshgrid(*[lo[i]+h*np.arange(n[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3)
    d, i = t.query(g, k=4, workers=4, distance_upper_bound=.30); far = ~np.isfinite(d[:, 0]); i[i == len(P)] = 0
    sg = np.sign(((g[:, None]-P[i])*N[i]).sum(2)).sum(1); s = np.where(sg < 0, -d[:, 0], d[:, 0]); s[far] = .30
    f = s - offset(g)
    if extra is not None: f = extra(g, f)
    f = ndi.gaussian_filter(f.reshape(n), blur)
    V, F, _, _ = measure.marching_cubes(f, 0, spacing=(h,)*3); V = V + lo
    return V, F[:, ::-1]


def edges(F):
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); u, c = np.unique(e, axis=0, return_counts=True); return u, c


def relax(V, F, it=12, lam=.5, mu=-.52, fix=None):
    e, _ = edges(F); n = len(V); V = V.copy(); deg = np.bincount(e.ravel(), minlength=n)[:, None]
    for k in range(it*2):
        s = np.zeros_like(V); np.add.at(s, e[:, 0], V[e[:, 1]]); np.add.at(s, e[:, 1], V[e[:, 0]])
        d = s/np.maximum(deg, 1) - V
        if fix is not None: d[fix] = 0
        V += d*(lam if k % 2 == 0 else mu)
    return V


def keep(V, F, m):
    """houd faces waarvan alle hoekpunten in m zitten; compacteer; grootste stuk."""
    F = F[m[F].all(1)]
    import scipy.sparse as sp, scipy.sparse.csgraph as cg
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]]]); _, l = cg.connected_components(sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(V),)*2), False)
    big = np.argmax(np.bincount(l[F[:, 0]])); F = F[l[F[:, 0]] == big]
    u = np.unique(F); r = np.full(len(V), -1); r[u] = np.arange(len(u)); return V[u], r[F], u


def clip(V, F, g, snap=.003):
    """snijdt het mesh glad af op g(p) = 0 en houdt g > 0 (grootste stuk)."""
    e = 1e-4; x = g(V); G = np.stack([(g(V+d)-x)/e for d in np.eye(3)*e], 1); gl = np.maximum((G*G).sum(1), .25); m = np.abs(x) < snap; V = V.copy(); V[m] -= G[m]*(x[m]/gl[m])[:, None]; x[m] = 0
    s = np.where(x > 1e-7, 1, np.where(x < -1e-7, -1, 0)); fs = s[F]; ok = (fs >= 0).all(1) & (fs.sum(1) > 0); out = [F[ok]]; cr = F[(fs > 0).any(1) & (fs < 0).any(1)]; new = {}; P = [V]; n = [len(V)]
    def cut(a, b):
        k = (min(a, b), max(a, b))
        if k not in new: t = x[a]/(x[a]-x[b]); P.append((V[a]+(V[b]-V[a])*t)[None]); new[k] = n[0]; n[0] += 1
        return new[k]
    T = []
    for f in cr.tolist():
        q = []
        for i in range(3):
            a, b = f[i], f[(i+1) % 3]
            if s[a] >= 0: q.append(a)
            if s[a]*s[b] < 0: q.append(cut(a, b))
        T += [[q[0], q[i], q[i+1]] for i in range(1, len(q)-1)]
    V = np.concatenate(P); F = np.concatenate(out+([np.array(T)] if T else [])); return keep(V, F, np.ones(len(V), bool))


def rings(F):
    """gesloten randlussen (geordende vertexlijsten)."""
    d = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); S = set(map(tuple, d.tolist())); nx = {a: b for a, b in S if (b, a) not in S}; out = []
    while nx:
        a, b = next(iter(nx.items())); r = [a]; del nx[a]
        while b in nx: r.append(b); b = nx.pop(b)
        out.append(np.array(r))
    return sorted(out, key=len, reverse=True)


def transfer(V, bv, bW, k=6):
    d, i = cKDTree(bv).query(V, k=k); w = 1/np.maximum(d, 1e-4)**2; w /= w.sum(1, keepdims=True)
    W = (bW[i]*w[..., None]).sum(1); return W/W.sum(1, keepdims=True)


def smooth_weights(W, F, it=10):
    e, _ = edges(F); deg = np.bincount(e.ravel(), minlength=len(W))[:, None]
    for _ in range(it):
        s = np.zeros_like(W); np.add.at(s, e[:, 0], W[e[:, 1]]); np.add.at(s, e[:, 1], W[e[:, 0]]); W = .5*W + .5*s/np.maximum(deg, 1)
    return W/W.sum(1, keepdims=True)


def simulate(cloth_keys, F, body_keys, bF, pin, frames=(30, 40), slack=.05, bend=.6, tension=18, mass=.35, dist=.004, self_col=True, quality=7, pinstiff=1.0, damp=3, gravity=1.0, log=''):
    """cloth_keys/body_keys: lijst van geposeerde vertexarrays (poses waartussen wordt bewogen)."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    zup = lambda a: np.c_[a[:, 0], -a[:, 2], a[:, 1]]
    def obj(name, keys, faces):
        me = bpy.data.meshes.new(name); me.from_pydata(zup(keys[0]).tolist(), [], faces.tolist()); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
        o.shape_key_add(name='b')
        n = len(keys)
        for i, k in enumerate(keys[1:], 1):
            sk = o.shape_key_add(name=f'k{i}'); sk.data.foreach_set('co', zup(k).ravel().astype(np.float32))
            f0 = 1+(i-1)*frames[0]/(n-1); f1 = 1+i*frames[0]/(n-1)
            sk.value = 0; sk.keyframe_insert('value', frame=f0); sk.value = 1; sk.keyframe_insert('value', frame=f1)
            if i < n-1: sk.value = 0; sk.keyframe_insert('value', frame=f1+frames[0]/(n-1))
        return o
    b = obj('body', body_keys, bF); b.modifiers.new('c', 'COLLISION'); b.collision.thickness_outer = dist; b.collision.cloth_friction = 12; b.collision.damping = .6
    c = obj('cloth', cloth_keys, F); g = c.vertex_groups.new(name='pin')
    for i in np.nonzero(pin > 0)[0]: g.add([int(i)], float(pin[i]), 'REPLACE')
    m = c.modifiers.new('cl', 'CLOTH'); s = m.settings; s.quality = quality; s.mass = mass; s.tension_stiffness = s.compression_stiffness = tension; s.shear_stiffness = tension*.5
    s.bending_stiffness = bend; s.tension_damping = s.compression_damping = s.shear_damping = damp; s.bending_damping = .5; s.air_damping = 1.5; s.vertex_group_mass = 'pin'; s.pin_stiffness = pinstiff; s.shrink_min = -slack
    s.effector_weights.gravity = gravity
    cs = m.collision_settings; cs.use_collision = True; cs.distance_min = dist; cs.collision_quality = 3; cs.use_self_collision = self_col; cs.self_distance_min = .003
    m.point_cache.frame_start = 1; tot = int(sum(frames)); m.point_cache.frame_end = tot; sc.frame_end = tot; t = time.time()
    for f in range(1, tot+1): sc.frame_set(f)
    ev = c.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); o = np.zeros(len(me.vertices)*3, np.float32); me.vertices.foreach_get('co', o); o = o.reshape(-1, 3)
    print(log, 'sim', len(F), 'tris', tot, 'frames', round(time.time()-t, 1), 's', flush=True)
    return np.c_[o[:, 0], o[:, 2], -o[:, 1]].astype(float)


def subdivide(V, F, it=1):
    """Loop-achtige onderverdeling (middens + ontspannen)."""
    for _ in range(it):
        e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); u, inv = np.unique(e, axis=0, return_inverse=True); inv = inv.ravel(); n = len(V); m = len(F)
        V = np.concatenate([V, V[u].mean(1)]); a, b, c = n+inv[:m], n+inv[m:2*m], n+inv[2*m:]
        F = np.concatenate([np.c_[F[:, 0], a, c], np.c_[a, F[:, 1], b], np.c_[c, b, F[:, 2]], np.c_[a, b, c]])
    return V, F


def decimate(V, F, ratio, protect_boundary=True):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new('m'); me.from_pydata(V.tolist(), [], F.tolist()); o = bpy.data.objects.new('m', me); bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new('d', 'DECIMATE'); m.ratio = ratio; ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); q = ev.to_mesh(); q.calc_loop_triangles()
    v = np.zeros(len(q.vertices)*3, np.float32); q.vertices.foreach_get('co', v); f = np.zeros(len(q.loop_triangles)*3, np.int32); q.loop_triangles.foreach_get('vertices', f)
    return v.reshape(-1, 3).astype(float), f.reshape(-1, 3).astype(int)


def trinormals(V, F):
    n = np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]]); N = np.zeros_like(V)
    for k in range(3): np.add.at(N, F[:, k], n)
    return N/np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def unwrap(V, F, res, padding=6):
    import xatlas
    a = xatlas.Atlas(); a.add_mesh(V.astype(np.float32), F.astype(np.uint32)); co = xatlas.ChartOptions(); co.max_cost = 6; co.normal_seam_weight = 1; po = xatlas.PackOptions(); po.resolution = res; po.padding = padding; po.bilinear = True
    a.generate(co, po); vm, f, uv = a[0]; return vm.astype(int), f.astype(int), uv.astype(float)


def bake_lowpoly(LV, LF, uv, HV, HF, res, colorfn, detailfn=None, strength=1.0, HN=None, HQ=None):
    """normalmap + kleur. LV,LF: lowpoly met uv per vertex. colorfn(p,n)->(...,3). detailfn(p)->hoogte (m)."""
    from raster import bake, pad
    LN = trinormals(LV, LF)
    # lasnormalen: vertices op dezelfde plek delen hun normaal
    _, inv = np.unique(LV.round(5), axis=0, return_inverse=True); inv = inv.ravel(); s = np.zeros((inv.max()+1, 3)); np.add.at(s, inv, LN); LN = s[inv]; LN /= np.maximum(np.linalg.norm(LN, axis=1, keepdims=True), 1e-9)
    HN = trinormals(HV, HF) if HN is None else HN
    P, mask = bake(uv, LF, np.c_[LV, LN], res); p, n = P[mask][:, :3].astype(float), P[mask][:, 3:6].astype(float); n /= np.linalg.norm(n, axis=1, keepdims=True)
    # dichtstbijzijnde driehoek van het hogeresolutiemesh (met dezelfde kijkrichting), daarna exact lineair interpoleren
    A0, E1, E2 = HV[HF[:, 0]], HV[HF[:, 1]]-HV[HF[:, 0]], HV[HF[:, 2]]-HV[HF[:, 0]]; g11, g12, g22 = (E1*E1).sum(1), (E1*E2).sum(1), (E2*E2).sum(1); dt = np.maximum(g11*g22-g12**2, 1e-16); FN = np.cross(E1, E2); FN /= np.maximum(np.linalg.norm(FN, axis=1, keepdims=True), 1e-12)
    def bary(t, pp): w = pp-A0[t]; b1, b2 = (w*E1[t]).sum(1), (w*E2[t]).sum(1); return (g22[t]*b1-g12[t]*b2)/dt[t], (g11[t]*b2-g12[t]*b1)/dt[t]
    ct = cKDTree(A0+(E1+E2)/3); _, cand = ct.query(p, k=5, workers=4); best = np.full(len(p), 9.); tri = cand[:, 0].copy()
    for k in range(5):
        t = cand[:, k]; u, v = bary(t, p); u, v = np.clip(u, 0, 1), np.clip(v, 0, 1); sm = np.maximum(u+v, 1); u, v = u/sm, v/sm; q = A0[t]+E1[t]*u[:, None]+E2[t]*v[:, None]; dd = np.linalg.norm(q-p, axis=1)+.02*((FN[t]*n).sum(1) < .1); m = dd < best; best[m] = dd[m]; tri[m] = t[m]
    f0, f1, f2 = HF[tri].T
    def lerp(X, pp): u, v = bary(tri, pp); return X[f0]+(X[f1]-X[f0])*u[:, None]+(X[f2]-X[f0])*v[:, None]
    Q = lambda pp: None if HQ is None else lerp(HQ, pp)
    hn = lerp(HN, A0[tri]*0+p); bad = ((hn*n).sum(1) < .05) | (best > .018); hn[bad] = n[bad]; hn /= np.maximum(np.linalg.norm(hn, axis=1, keepdims=True), 1e-9)
    # raaklijnen per texel uit de uv-afgeleiden van de driehoek
    e1, e2 = LV[LF[:, 1]]-LV[LF[:, 0]], LV[LF[:, 2]]-LV[LF[:, 0]]; d1, d2 = uv[LF[:, 1]]-uv[LF[:, 0]], uv[LF[:, 2]]-uv[LF[:, 0]]
    det = d1[:, 0]*d2[:, 1]-d2[:, 0]*d1[:, 1]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    Tt = (e1*d2[:, 1:]-e2*d1[:, 1:])/det[:, None]; Bt = (e2*d1[:, :1]-e1*d2[:, :1])/det[:, None]
    tl = np.linalg.norm(Tt, axis=1, keepdims=True); bl = np.linalg.norm(Bt, axis=1, keepdims=True)
    A, _ = bake(uv[LF].reshape(-1, 2), np.arange(len(LF)*3).reshape(-1, 3), np.repeat(np.c_[Tt/np.maximum(tl, 1e-9), Bt/np.maximum(bl, 1e-9)], 3, 0), res); A = A[mask]
    T, B = A[:, :3], A[:, 3:]; T = T - n*(T*n).sum(1, keepdims=True); T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9); B = B - n*(B*n).sum(1, keepdims=True); B /= np.maximum(np.linalg.norm(B, axis=1, keepdims=True), 1e-9)
    if detailfn is not None:   # hoogtedetail als normaalverstoring in 3D
        e = .0007; h0 = detailfn(p, Q(p)); gt = (detailfn(p+T*e, Q(p+T*e))-h0)/e; gb = (detailfn(p+B*e, Q(p+B*e))-h0)/e; hn = hn/np.maximum(np.linalg.norm(hn, axis=1, keepdims=True), 1e-9) - T*gt[:, None] - B*gb[:, None]
    tn = np.stack([(hn*T).sum(1), (hn*B).sum(1), np.maximum((hn*n).sum(1), .05)], 1); tn[:, :2] *= strength; tn /= np.linalg.norm(tn, axis=1, keepdims=True)
    nm = np.zeros(P.shape[:2]+(3,)); nm[mask] = tn*.5+.5; col = np.zeros_like(nm); col[mask] = colorfn(p, n, Q(p))
    return LN, pad(col, mask), pad(nm, mask)


def ao(V, N, occ, rays=48, dist=.25, bias=.003):
    """omgevingsocclusie per vertex; occ = lijst (V,F)."""
    import bpy; from mathutils.bvhtree import BVHTree; from mathutils import Vector
    ov, of, o = [], [], 0
    for v, f in occ: ov.append(v); of.append(np.asarray(f)+o); o += len(v)
    F = [list(map(int, q)) for f in of for q in f]; t = BVHTree.FromPolygons(np.concatenate(ov).tolist(), F, all_triangles=False)
    i = np.arange(rays)+.5; ph = np.pi*(1+5**.5)*i; z = np.sqrt(1-i/rays); r = np.sqrt(i/rays); D = np.c_[r*np.cos(ph), r*np.sin(ph), z]; out = np.ones(len(V))
    up = np.where(np.abs(N[:, 1:2]) < .9, [[0, 1., 0]], [[1., 0, 0]]); X = np.cross(up, N); X /= np.linalg.norm(X, axis=1, keepdims=True); Y = np.cross(N, X)
    for k in range(len(V)):
        o_ = Vector(V[k]+N[k]*bias); W = D[:, :1]*X[k]+D[:, 1:2]*Y[k]+D[:, 2:]*N[k]; hit = 0
        for d in W:
            q = t.ray_cast(o_, Vector(d), dist)
            if q[0] is not None: hit += 1-(q[3]/dist)**1.5
        out[k] = 1-hit/rays
    return out
