"""Licht bakken met Cycles: lichtkaart, licht per vertex en peilpunten voor personages."""
import os, time
import numpy as np
from scipy import ndimage as ndi
import bpy
import export

ALB = dict(cobble=.30, plaster=.80, rough=.62, wood=.62, zellige=.55, rugs=.32, deken=.32, cloth=.85, doek=.85, leaves=.42, bark=.9, water=.5, sign=.4)
LEAFCOL = (.10, .20, .05)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; c = s.cycles; c.device = 'CPU'; c.use_adaptive_sampling = False; c.max_bounces = 4; c.diffuse_bounces = 4; c.transparent_max_bounces = 12; c.sample_clamp_indirect = 6; c.caustics_reflective = c.caustics_refractive = False; s.render.threads_mode = 'AUTO'; s.view_settings.view_transform = 'Standard'; return s


def mat(name, tex):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear(); o = N.new('ShaderNodeOutputMaterial'); a = N.new('ShaderNodeAttribute'); a.attribute_name = 'alb'; d = N.new('ShaderNodeBsdfDiffuse'); L.new(a.outputs['Color'], d.inputs['Color']); sh = d.outputs[0]
    if name in ('glow', 'shade', 'glass'):       # lampglas laat het licht van de vlam erachter door
        tr = N.new('ShaderNodeBsdfTransparent'); tr.inputs[0].default_value = (1, .93, .82, 1) if name == 'glow' else (.85, .78, .66, 1) if name == 'shade' else (.92, .95, .94, 1); mx = N.new('ShaderNodeMixShader'); mx.inputs[0].default_value = .04; L.new(tr.outputs[0], mx.inputs[1]); L.new(sh, mx.inputs[2]); sh = mx.outputs[0]
    if name in ('leaves', 'doek', 'rugs'):
        t = N.new('ShaderNodeBsdfTranslucent'); L.new(a.outputs['Color'], t.inputs['Color']); mx = N.new('ShaderNodeMixShader'); mx.inputs[0].default_value = .30; L.new(sh, mx.inputs[1]); L.new(t.outputs[0], mx.inputs[2]); sh = mx.outputs[0]
    if name == 'leaves':
        im = N.new('ShaderNodeTexImage'); im.image = bpy.data.images.load(os.path.abspath(tex+'/leaves.webp'), check_existing=True); uv = N.new('ShaderNodeUVMap'); uv.uv_map = 'uv'; L.new(uv.outputs[0], im.inputs[0]); tr = N.new('ShaderNodeBsdfTransparent'); mx = N.new('ShaderNodeMixShader'); L.new(im.outputs['Alpha'], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(sh, mx.inputs[2]); sh = mx.outputs[0]
    L.new(sh, o.inputs[0]); return m


def mesh(name, V, F, N=None, mats=None, mid=None, alb=None, uv=None, uv2=None):
    """assen: y omhoog -> z omhoog."""
    X = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1); me = bpy.data.meshes.new(name); me.from_pydata(X(V).tolist(), [], F.tolist()); me.update()
    for m in mats or []: me.materials.append(m)
    if mid is not None: me.polygons.foreach_set('material_index', mid.astype(np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(F), bool)); l = np.zeros(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', l)
    if alb is not None: a = me.color_attributes.new('alb', 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', np.c_[alb, np.ones(len(alb))].astype(np.float32).ravel())
    for n, u in (('uv', uv), ('uv2', uv2)):
        if u is not None: y = me.uv_layers.new(name=n); y.data.foreach_set('uv', u[l].astype(np.float32).ravel())
    if N is not None: me.normals_split_custom_set_from_vertices(X(N).tolist())
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob


def sun(d, strength, angle=1.4):
    from mathutils import Vector
    l = bpy.data.lights.new('zon', 'SUN'); l.energy = strength; l.angle = np.radians(angle); o = bpy.data.objects.new('zon', l); o.rotation_euler = Vector((d[0], -d[2], d[1])).to_track_quat('Z', 'Y').to_euler(); bpy.context.scene.collection.objects.link(o); return o


def point(p, power, r=.10, col=(1, 1, 1), pat=0):
    """lamp; pat = opengewerkte lantaarn die een patroon van lichtjes op de muren gooit."""
    l = bpy.data.lights.new('lamp', 'POINT'); l.energy = power; l.shadow_soft_size = r; l.color = col; o = bpy.data.objects.new('lamp', l); o.location = (p[0], -p[2], p[1]); bpy.context.scene.collection.objects.link(o)
    if pat:
        l.use_nodes = True; nt = l.node_tree; N, L = nt.nodes, nt.links; N.clear(); tc = N.new('ShaderNodeTexCoord'); vo = N.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 6.5; vo.inputs['Randomness'].default_value = 0; L.new(tc.outputs['Normal'], vo.inputs['Vector']); mr = N.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'; a = mr.inputs; a[1].default_value, a[2].default_value, a[3].default_value, a[4].default_value = .36, .30, .42, 2.9; L.new(vo.outputs['Distance'], a[0]); em = N.new('ShaderNodeEmission'); L.new(mr.outputs[0], em.inputs['Strength']); out = N.new('ShaderNodeOutputLight'); L.new(em.outputs[0], out.inputs[0])
    return o


def world(zen, hor, gnd):
    w = bpy.data.worlds.new('lucht'); bpy.context.scene.world = w; w.use_nodes = True; nt = w.node_tree; N, L = nt.nodes, nt.links; N.clear(); tc = N.new('ShaderNodeTexCoord'); sp = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Generated'], sp.inputs[0]); mr = N.new('ShaderNodeMapRange'); mr.inputs[1].default_value = -1; L.new(sp.outputs[2], mr.inputs[0]); cr = N.new('ShaderNodeValToRGB'); L.new(mr.outputs[0], cr.inputs[0]); e = cr.color_ramp.elements; e[0].position = .46; e[0].color = (*gnd, 1); e[1].position = 1; e[1].color = (*zen, 1); x = e.new(.505); x.color = (*hor, 1); x = e.new(.68); x.color = (*(np.array(hor)*.45+np.array(zen)*.55), 1); bg = N.new('ShaderNodeBackground'); L.new(cr.outputs[0], bg.inputs[0]); o = N.new('ShaderNodeOutputWorld'); L.new(bg.outputs[0], o.inputs[0]); return bg


class Baker:
    def __init__(s, K, size, tex, probes=None, sd=np.array([0, 1., 0]), dyn=()):
        s.sc = reset(); s.K, s.size = K, size; gs = export.groups(K); names = sorted({n.split('|')[1] for n, _ in gs}); mats = [mat(n, tex) for n in names]; s.ob = {}
        for key in 'kvd':
            sel = [(n, m) for n, m in gs if (n.split('|')[0] in dyn and key == 'd') or (n.endswith('|'+key) and n.split('|')[0] not in dyn)]
            if not sel: continue
            o = np.cumsum([0]+[len(m['v']) for _, m in sel]); g = lambda k: np.concatenate([m[k] for _, m in sel]); mid = np.concatenate([np.full(len(m['f']), names.index(n.split('|')[1])) for n, m in sel]); alb = np.concatenate([(m['c'] if n.split('|')[1] != 'leaves' else m['c']*LEAFCOL*2.4)*ALB.get(n.split('|')[1], 1.) for n, m in sel])
            s.ob[key] = mesh(key, g('v'), np.concatenate([m['f']+k for (_, m), k in zip(sel, o)]), g('n'), mats, mid, np.clip(alb, 0, .92), g('uv'), g('uv2') if key == 'k' else None); s.__dict__['n'+key] = g('n'); s.__dict__['parts'+key] = [(p, len(p['v'])) for n, _ in sel for p in K.p if f"{p['chunk']}|{p['mat']}|{'k' if p['lm'] is not None else 'v'}" == n]
        for i, (v, f) in enumerate(K.occ): mesh(f'occ{i}', v, f, None, [mats[0]], None, np.full((len(v), 3), .55))
        s.img = bpy.data.images.new('doel', size, size, float_buffer=True, alpha=False); s.img.colorspace_settings.name = 'Non-Color'
        for m in mats: t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = s.img; m.node_tree.nodes.active = t; t.select = True
        s.ob['k'].data.uv_layers.active = s.ob['k'].data.uv_layers['uv2']
        for k in 'vd':
            if k in s.ob: s.ob[k].data.color_attributes.new('uit', 'FLOAT_COLOR', 'POINT')
        if 'd' in s.ob: s.hide(s.ob['d'])
        s.leaf = np.concatenate([np.full(len(m['v']), n.split('|')[1] == 'leaves') for n, m in gs if n.endswith('|v') and n.split('|')[0] not in dyn]); s.vv = np.concatenate([m['v'] for n, m in gs if n.endswith('|v') and n.split('|')[0] not in dyn]); s.np = 0
        if probes is not None: P, D = probes; s.np = len(P); q, n = s.vv[s.leaf], s.nv[s.leaf]; s.probes(np.concatenate([P, q+n*.03, q+sd*.03]), np.concatenate([D, n, np.repeat(sd[None], len(q), 0)]))

    def probes(s, P, D, r=.012):
        """losse driehoekjes die alleen licht ontvangen. P (n,3), D (n,3) richting."""
        n = len(P); a = np.cross(D, np.where(np.abs(D[:, 1:2]) > .9, [[1., 0, 0]], [[0, 1., 0]])); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(D, a); V = np.stack([P+(a*np.cos(t)+b*np.sin(t))*r for t in (0, 2.094, 4.189)], 1).reshape(-1, 3); o = mesh('p', V, np.arange(3*n).reshape(-1, 3), np.repeat(D, 3, 0), [s.ob['k'].data.materials[0]], None, np.full((3*n, 3), .5)); o.data.color_attributes.new('uit', 'FLOAT_COLOR', 'POINT')
        s.hide(o); s.ob['p'] = o

    def hide(s, o): [setattr(o, k, False) for k in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_shadow', 'visible_volume_scatter')]

    def run(s, key, what, spp):
        """-> bestralingssterkte (E). what: 'DIRECT' en/of 'INDIRECT'."""
        t = time.time(); o = s.ob[key]; [x.select_set(False) for x in bpy.context.view_layer.objects]; o.select_set(True); bpy.context.view_layer.objects.active = o; s.sc.cycles.samples = spp
        if key != 'k': o.data.color_attributes.active_color = o.data.color_attributes['uit']; o.data.attributes.active_color_name = 'uit'
        bpy.ops.object.bake(type='DIFFUSE', pass_filter=set(what), target='IMAGE_TEXTURES' if key == 'k' else 'VERTEX_COLORS', margin=0, use_clear=True)
        if key == 'k': a = np.zeros(s.size*s.size*4, np.float32); s.img.pixels.foreach_get(a); a = a.reshape(s.size, s.size, 4)[..., :3]
        else: a = np.zeros(len(o.data.vertices)*4, np.float32); o.data.color_attributes['uit'].data.foreach_get('color', a); a = a.reshape(-1, 4)[:, :3]
        if key == 'p': a = a.reshape(-1, 3, 3).mean(1)
        print(f'  bak {key} {sorted(what)} {spp} spp: {time.time()-t:.1f} s, gem {a[a.sum(-1) > 0].mean() if (a > 0).any() else 0:.3f}', flush=True); return a*np.pi


def idmap(K, size):
    """vlaknummer per texel (rechthoeken incl. rand) en binnen-masker."""
    I = np.zeros((size, size), np.int32); k = 0
    for p in K.p:
        if p.get('uv2') is None: continue
        k += 1; a, b = np.floor(p['uv2'].min(0)*size-1.6).astype(int), np.ceil(p['uv2'].max(0)*size+1.6).astype(int); I[max(a[1], 0):b[1], max(a[0], 0):b[0]] = k
    return I


def fill(a, m, I, it=40):
    """lege texels vullen vanuit buren binnen hetzelfde vlak."""
    a = a.copy(); m = m.copy()
    for _ in range(it):
        if m[I > 0].all(): break
        s = np.zeros_like(a); w = np.zeros(m.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)): J = np.roll(I, (dy, dx), (0, 1)); ok = np.roll(m, (dy, dx), (0, 1)) & (J == I) & (I > 0); s += np.where(ok[..., None], np.roll(a, (dy, dx), (0, 1)), 0); w += ok
        n = ~m & (w > 0); a[n] = s[n]/w[n][:, None]; m |= n
    return a


def blur(a, I, sig):
    """gladstrijken zonder over vlakranden te lopen."""
    r = int(np.ceil(sig*2.5))
    for ax in (0, 1):
        s = np.zeros_like(a); w = np.zeros(I.shape, np.float32)
        for d in range(-r, r+1): g = np.float32(np.exp(-d*d/(2*sig*sig))); ok = (np.roll(I, d, ax) == I)*g; s += np.roll(a, d, ax)*ok[..., None]; w += ok
        a = s/w[..., None]
    return a
