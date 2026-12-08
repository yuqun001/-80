"""Linhai 1983 / art rebuild: realistic weathered 1983 characters (Hero + 6 NPCs).

Run: D:/Blender/blender.exe --background --python tools/art-rebuild/characters.py
Coordinates in helper calls use game coordinates: X right, Y up, Z forward.
Exports +Z forward, +Y up GLBs with packed PBR textures and preserved animation pivots.
"""
import bpy, math, json, shutil, sys, random
from pathlib import Path
from mathutils import Vector
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'blender-assets' / 'rebuilt'
TEX = OUT / 'characters-textures'
MODELS = ROOT / 'public' / 'assets' / 'models'
BACKUP = ROOT / 'blender-assets' / 'pre-rebuild'
for folder in (OUT, TEX, MODELS, BACKUP):
    folder.mkdir(parents=True, exist_ok=True)

for old_name in ['hunter']:
    src = MODELS / f'{old_name}.glb'
    dst = BACKUP / f'{old_name}.glb'
    if src.exists() and not dst.exists():
        shutil.copy2(src, dst)

random.seed(1983)
M = {}
MANIFEST = []


def P(p):
    """Map game coords (X right, Y up, Z forward) -> Blender (X, -Z, Y)."""
    return Vector((p[0], -p[2], p[1]))


def clear():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.meshes):
        if not block.users:
            bpy.data.meshes.remove(block)


def group(name, pos=(0, 0, 0), par=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(o)
    o.location = P(pos)
    if par:
        bpy.context.view_layer.update()
        mat = o.matrix_world.copy()
        o.parent = par
        o.matrix_world = mat
    bpy.context.view_layer.update()
    return o


def parent(o, g):
    if g:
        bpy.context.view_layer.update()
        mat = o.matrix_world.copy()
        o.parent = g
        o.matrix_world = mat
    return o


def image(name, data, color=True):
    h, w = data.shape[:2]
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name, width=w, height=h, alpha=True)
    if not color:
        img.colorspace_settings.name = 'Non-Color'
    rgba = np.ones((h, w, 4), dtype=np.float32)
    if data.ndim == 2:
        rgba[:, :, :3] = data[:, :, None]
    else:
        rgba[:, :, :3] = data
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(TEX / f'{name}.png')
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def make_pbr_mat(name, kind, base, rough=0.84, metal=0.0, n=512, seed=None, accent=None):
    if name in M and M[name].name in bpy.data.materials:
        return M[name]
    rng = np.random.default_rng(seed if seed is not None else sum(map(ord, name)))
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    u = xx / n
    v = yy / n
    fine = rng.random((n, n)).astype(np.float32)
    cloud = np.zeros((n, n), dtype=np.float32)
    for freq, amp in [(2, 0.36), (5, 0.22), (11, 0.12), (23, 0.06)]:
        cloud += amp * np.sin(u * freq * math.tau + rng.random() * 6.0) * np.cos(
            v * (freq + 1) * math.tau + rng.random() * 6.0
        )

    rgb = np.broadcast_to(np.array(base, dtype=np.float32), (n, n, 3)).copy()
    height = np.full((n, n), 0.5, dtype=np.float32)

    if kind == 'quilted':
        # Heavy 1983 military cotton weave + horizontal/vertical quilted baffles + worn seams
        weave = np.sin(u * 190 * math.tau) * 0.018 + np.sin(v * 190 * math.tau) * 0.018
        baffle = np.abs(np.sin(v * 7.0 * math.tau)) ** 0.55
        seam_v = np.exp(-((np.abs(np.sin(u * 4.0 * math.tau))) ** 2) * 80.0)
        wear = np.clip(cloud * 0.5 + 0.5, 0.0, 1.0)
        rgb *= (0.88 + 0.14 * baffle + weave + (fine - 0.5) * 0.055 + cloud * 0.08)[:, :, None]
        rgb *= (1.0 - 0.16 * seam_v)[:, :, None]
        # Subtle frost/dust fading on raised baffles
        rgb += np.array([0.03, 0.032, 0.028], dtype=np.float32) * (wear * baffle)[:, :, None]
        height = 0.45 + 0.28 * baffle - 0.14 * seam_v + weave * 2.0 + (fine - 0.5) * 0.04
    elif kind == 'wool':
        weave = np.sin(u * 140 * math.tau) * np.cos(v * 140 * math.tau) * 0.035
        rib = np.sin(u * 42 * math.tau) * 0.04
        rgb *= (1.0 + weave + rib + cloud * 0.10 + (fine - 0.5) * 0.07)[:, :, None]
        height = 0.5 + rib * 1.4 + weave * 2.5 + (fine - 0.5) * 0.05
    elif kind == 'floral':
        # Vintage 1983 Northeastern peony cotton cloth — muted, woven, grounded (not neon!)
        weave = np.sin(u * 170 * math.tau) * 0.02 + np.sin(v * 170 * math.tau) * 0.02
        baffle = np.abs(np.sin(v * 6.0 * math.tau)) ** 0.65
        rgb *= (0.90 + 0.12 * baffle + weave + cloud * 0.09)[:, :, None]
        # Stamped vintage muted peony blossoms & sage leaves
        for i in range(18):
            cx = rng.random()
            cy = rng.random()
            du = ((u - cx + 0.5) % 1.0) - 0.5
            dv = ((v - cy + 0.5) % 1.0) - 0.5
            r = np.sqrt(du * du + dv * dv)
            ang = np.arctan2(dv, du)
            petal = 0.055 + 0.018 * np.sin(ang * 5.0 + i)
            mask = np.clip((petal - r) * 55.0, 0.0, 1.0)
            leaf_mask = np.clip((0.085 - np.sqrt((du - 0.055) ** 2 + (dv + 0.025) ** 2 * 2.2)) * 45.0, 0.0, 1.0)
            leaf_col = np.array([0.14, 0.25, 0.15], dtype=np.float32)
            petal_col = np.array([0.64, 0.28, 0.27] if i % 3 else [0.68, 0.52, 0.24], dtype=np.float32)
            center_mask = np.clip((0.017 - r) * 90.0, 0.0, 1.0)
            center_col = np.array([0.74, 0.60, 0.26], dtype=np.float32)
            rgb = rgb * (1.0 - leaf_mask[:, :, None] * 0.72) + leaf_col * (leaf_mask[:, :, None] * 0.72)
            rgb = rgb * (1.0 - mask[:, :, None] * 0.75) + petal_col * (mask[:, :, None] * 0.75)
            rgb = rgb * (1.0 - center_mask[:, :, None] * 0.85) + center_col * (center_mask[:, :, None] * 0.85)
        height = 0.48 + 0.22 * baffle + weave * 2.0 + (fine - 0.5) * 0.03
    elif kind == 'fur':
        strands = np.sin((u * 165 + np.sin(v * 14) * 0.85 + np.sin(v * 48 + u * 5) * 0.18) * math.tau)
        clump = np.sin(u * 24 + v * 10) * np.sin(v * 28 - u * 16)
        grain = 0.08 * (fine - 0.5) + 0.11 * strands + 0.10 * clump
        rgb *= (1.0 + grain)[:, :, None]
        height = 0.5 + 0.20 * strands + 0.08 * clump + (fine - 0.5) * 0.05
    elif kind == 'leather':
        pebble = np.sin(u * 75 * math.tau + cloud * 3.0) * np.cos(v * 75 * math.tau - cloud * 3.0)
        scuff = np.clip((cloud + (fine - 0.5) * 0.35) - 0.28, 0.0, 1.0)
        rgb *= (1.0 + cloud * 0.14 + pebble * 0.04 + (fine - 0.5) * 0.06)[:, :, None]
        rgb += np.array([0.10, 0.075, 0.05], dtype=np.float32) * scuff[:, :, None]
        height = 0.5 + pebble * 0.07 + cloud * 0.08 - scuff * 0.06
    elif kind == 'skin':
        # Grounded weathered northern winter skin: subtle mottling & wind-chapped cheeks
        pores = (fine - 0.5) * 0.035 + cloud * 0.055
        rgb *= (1.0 + pores)[:, :, None]
        if accent == 'male':
            rgb[:, :, 0] += 0.012 * np.clip(cloud, 0, 1)
        height = 0.5 + (fine - 0.5) * 0.025 + cloud * 0.02
    elif kind == 'bamboo':
        # Woven bamboo hunting basket slats
        strip_x = np.sin(u * 26 * math.tau)
        strip_y = np.sin(v * 14 * math.tau)
        over = ((np.floor(u * 26) + np.floor(v * 14)) % 2) * 2.0 - 1.0
        weave = np.where(over > 0, strip_x, strip_y)
        rgb *= (0.90 + 0.15 * weave + cloud * 0.10 + (fine - 0.5) * 0.06)[:, :, None]
        height = 0.5 + 0.26 * weave + (fine - 0.5) * 0.04
    elif kind == 'walnut':
        grain = np.sin(v * 68 * math.tau + np.sin(u * 12 * math.tau) * 2.2)
        rgb *= (1.0 + grain * 0.12 + cloud * 0.10 + (fine - 0.5) * 0.04)[:, :, None]
        height = 0.5 + grain * 0.09
    elif kind == 'gunmetal':
        brush = np.sin(v * 140 * math.tau) * 0.03 + (fine - 0.5) * 0.05 + cloud * 0.09
        rgb *= (1.0 + brush)[:, :, None]
        height = 0.5 + brush * 0.35
    else:
        rgb *= (1.0 + cloud * 0.10 + (fine - 0.5) * 0.06)[:, :, None]
        height = 0.5 + (fine - 0.5) * 0.05

    rgb = np.clip(rgb, 0.008, 0.94)
    albedo = image(f'{name}_color', rgb, True)
    dy, dx = np.gradient(height)
    strength = 7.0 if kind in ('quilted', 'bamboo', 'fur') else 4.0
    norm = np.stack([-dx * strength, -dy * strength, np.ones_like(dx)], axis=-1)
    norm /= np.linalg.norm(norm, axis=-1, keepdims=True)
    normal_img = image(f'{name}_normal', norm * 0.5 + 0.5, False)
    rough_map = np.clip(rough + (fine - 0.5) * 0.07 - cloud * 0.06, 0.14, 0.98)
    rough_img = image(f'{name}_rough', rough_map, False)

    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*base, 1.0)
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    bs = nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    if 'Specular IOR Level' in bs.inputs:
        bs.inputs['Specular IOR Level'].default_value = 0.28 if metal < 0.2 else 0.5

    n_col = nodes.new('ShaderNodeTexImage')
    n_col.image = albedo
    links.new(n_col.outputs['Color'], bs.inputs['Base Color'])

    n_r = nodes.new('ShaderNodeTexImage')
    n_r.image = rough_img
    links.new(n_r.outputs['Color'], bs.inputs['Roughness'])

    n_nor = nodes.new('ShaderNodeTexImage')
    n_nor.image = normal_img
    nm = nodes.new('ShaderNodeNormalMap')
    nm.inputs['Strength'].default_value = 0.45 if kind != 'skin' else 0.22
    links.new(n_nor.outputs['Color'], nm.inputs['Color'])
    links.new(nm.outputs['Normal'], bs.inputs['Normal'])

    M[name] = m
    return m


def plain_mat(name, color, rough=0.5, metal=0.0):
    if name in M and M[name].name in bpy.data.materials:
        return M[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1.0)
    bs = m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*color, 1.0)
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    M[name] = m
    return m


def finish(obj, mat, par=None, smooth=True, bevel=0.0):
    obj.data.materials.append(mat)
    if bevel > 0:
        mod = obj.modifiers.new('EdgeBevel', 'BEVEL')
        mod.width = bevel
        mod.segments = 2
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
    for f in obj.data.polygons:
        f.use_smooth = smooth
    return parent(obj, par)


def make_mesh(name, verts_game, faces, mat, par=None, uvs=None, sub=0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([P(v) for v in verts_game], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    uv = me.uv_layers.new(name='UVMap')
    if uvs:
        for p in me.polygons:
            for li in p.loop_indices:
                uv.data[li].uv = uvs[me.loops[li].vertex_index]
    else:
        for p in me.polygons:
            for li in p.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                uv.data[li].uv = (co.x * 1.4 + co.y * 0.4, co.z * 1.4)
    finish(ob, mat, par, smooth=True)
    if sub > 0:
        mod = ob.modifiers.new('Subdiv', 'SUBSURF')
        mod.levels = sub
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return ob


def loft_y(name, rings, mat, par=None, n=24, sub=1, cap_top=True, cap_bot=True):
    """Vertical loft along game Y up.
    ring = (cx, y, cz, rx, rz) or (cx, y, cz, rx, rz, front_bulge)
    """
    verts = []
    uvs = []
    m = len(rings)
    for j, ring in enumerate(rings):
        cx, y, cz, rx, rz = ring[:5]
        bulge = ring[5] if len(ring) > 5 else 0.0
        for i in range(n):
            a = math.tau * i / n
            ca = math.cos(a)
            sa = math.sin(a)
            # +Z is front when sa > 0
            extra_z = bulge * max(0.0, sa) ** 1.5
            verts.append((cx + rx * ca, y, cz + rz * sa + extra_z))
            uvs.append((i / n, j / max(1, m - 1)))
    faces = []
    for j in range(m - 1):
        for i in range(n):
            ni = (i + 1) % n
            faces.append((j * n + i, j * n + ni, (j + 1) * n + ni, (j + 1) * n + i))
    if cap_bot:
        faces.append(tuple(reversed(range(n))))
    if cap_top:
        faces.append(tuple((m - 1) * n + i for i in range(n)))
    return make_mesh(name, verts, faces, mat, par, uvs, sub=sub)


def tube(name, pts_game, radii, mat, par=None, n=14):
    pts = [P(p) for p in pts_game]
    verts_b = []
    uvs = []
    for j, co in enumerate(pts):
        d = pts[min(j + 1, len(pts) - 1)] - pts[max(0, j - 1)]
        if d.length < 1e-6:
            d = Vector((0, 0, 1))
        d.normalize()
        ref = Vector((1, 0, 0)) if abs(d.x) < 0.88 else Vector((0, 1, 0))
        u = d.cross(ref).normalized()
        v = d.cross(u).normalized()
        for i in range(n):
            a = i / n * math.tau
            pt = co + (u * math.cos(a) + v * math.sin(a)) * radii[j]
            verts_b.append((pt.x, pt.z, -pt.y))  # back to game coords for make_mesh
            uvs.append((i / n, j / max(1, len(pts) - 1)))
    faces = []
    for j in range(len(pts) - 1):
        for i in range(n):
            ni = (i + 1) % n
            faces.append((j * n + i, j * n + ni, (j + 1) * n + ni, (j + 1) * n + i))
    faces.append(tuple(reversed(range(n))))
    faces.append(tuple((len(pts) - 1) * n + i for i in range(n)))
    return make_mesh(name, verts_b, faces, mat, par, uvs, sub=0)


def sphere(name, pos, scale, mat, par=None, seg=20, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, radius=1.0, location=P(pos))
    o = bpy.context.object
    o.name = name
    o.scale = (scale[0], scale[2], scale[1])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, mat, par, smooth=True)


def box(name, pos, size, mat, par=None, bevel=0.008, rot_game=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=P(pos))
    o = bpy.context.object
    o.name = name
    o.dimensions = (size[0], size[2], size[1])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.rotation_euler = (rot_game[0], -rot_game[2], rot_game[1])
    uv = o.data.uv_layers.active
    for face in o.data.polygons:
        a = max(range(3), key=lambda i: abs(face.normal[i]))
        axes = [i for i in range(3) if i != a]
        for li in face.loop_indices:
            co = o.data.vertices[o.data.loops[li].vertex_index].co
            uv.data[li].uv = (co[axes[0]] * 1.5, co[axes[1]] * 1.5)
    return finish(o, mat, par, smooth=False, bevel=bevel)


def cyl(name, a, b, r, mat, par=None, r2=None, verts=16):
    pa, pb = P(a), P(b)
    v = pb - pa
    bpy.ops.mesh.primitive_cone_add(
        vertices=verts, radius1=r, radius2=r if r2 is None else r2, depth=max(v.length, 1e-4), location=(pa + pb) * 0.5
    )
    o = bpy.context.object
    o.name = name
    o.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
    return finish(o, mat, par, smooth=True)


def torus(name, pos, major, minor, mat, par=None, rot_x=0.0):
    bpy.ops.mesh.primitive_torus_add(
        major_segments=32, minor_segments=12, major_radius=major, minor_radius=minor, location=P(pos)
    )
    o = bpy.context.object
    o.name = name
    o.rotation_euler[0] = rot_x
    return finish(o, mat, par, smooth=True)


def build_sculpted_head(par, y_neck, skin_mat, hair_mat, eye_mat, brow_mat, style='hunter', scale=1.0):
    """Build natural adult-proportioned sculpted head with brow, nose, jaw, ears, eyes."""
    # Continuous seamless neck extending into torso collar and up into cranium base
    loft_y(
        'Neck',
        [
            (0, y_neck - 0.06 * scale, 0.0, 0.072 * scale, 0.070 * scale),
            (0, y_neck - 0.01 * scale, 0.002, 0.066 * scale, 0.066 * scale),
            (0, y_neck + 0.06 * scale, 0.006, 0.060 * scale, 0.062 * scale),
            (0, y_neck + 0.13 * scale, 0.010, 0.064 * scale, 0.066 * scale),
            (0, y_neck + 0.17 * scale, 0.010, 0.068 * scale, 0.070 * scale),
        ],
        skin_mat,
        par,
        n=18,
        sub=0,
    )
    yc = y_neck + 0.21 * scale
    # Sculpted ovoid cranium & jawline (tapered chin, wider cheekbones & cranium)
    loft_y(
        'Head_Sculpt',
        [
            (0, yc - 0.115 * scale, 0.022 * scale, 0.048 * scale, 0.052 * scale, 0.012 * scale),
            (0, yc - 0.075 * scale, 0.012 * scale, 0.078 * scale, 0.092 * scale, 0.015 * scale),
            (0, yc - 0.025 * scale, 0.005 * scale, 0.094 * scale, 0.108 * scale, 0.012 * scale),
            (0, yc + 0.030 * scale, 0.000 * scale, 0.098 * scale, 0.114 * scale, 0.006 * scale),
            (0, yc + 0.080 * scale, -0.006 * scale, 0.094 * scale, 0.110 * scale),
            (0, yc + 0.118 * scale, -0.010 * scale, 0.068 * scale, 0.078 * scale),
            (0, yc + 0.132 * scale, -0.010 * scale, 0.022 * scale, 0.024 * scale),
        ],
        skin_mat,
        par,
        n=22,
        sub=1,
    )

    # Nose bridge & tip
    tube(
        'Nose',
        [
            (0, yc + 0.028 * scale, 0.108 * scale),
            (0, yc - 0.004 * scale, 0.130 * scale),
            (0, yc - 0.016 * scale, 0.125 * scale),
        ],
        [0.014 * scale, 0.017 * scale, 0.013 * scale],
        skin_mat,
        par,
        n=10,
    )

    # Subtle brow ridge, eyes, cheekbones, ears
    for s in (-1, 1):
        sphere('Brow', (s * 0.036 * scale, yc + 0.036 * scale, 0.108 * scale), (0.028 * scale, 0.009 * scale, 0.012 * scale), brow_mat, par, 12, 8)
        sphere('EyeWhite', (s * 0.036 * scale, yc + 0.016 * scale, 0.105 * scale), (0.016 * scale, 0.011 * scale, 0.010 * scale), M['EyeWhite'], par, 12, 8)
        sphere('Pupil', (s * 0.036 * scale, yc + 0.016 * scale, 0.113 * scale), (0.009 * scale, 0.009 * scale, 0.006 * scale), eye_mat, par, 10, 6)
        sphere('Ear', (s * 0.097 * scale, yc + 0.005 * scale, -0.005 * scale), (0.014 * scale, 0.032 * scale, 0.020 * scale), skin_mat, par, 12, 8)

    # Mouth & facial hair details
    lip_col = M['LipWoman'] if style == 'wife' else M['LipNatural']
    sphere('Mouth', (0, yc - 0.048 * scale, 0.109 * scale), (0.025 * scale, 0.007 * scale, 0.009 * scale), lip_col, par, 12, 8)

    if style == 'hunter':
        # Clean masculine short mustache (no protruding chin pad)
        tube('Mustache', [(-0.028 * scale, yc - 0.035 * scale, 0.110 * scale), (0, yc - 0.030 * scale, 0.118 * scale), (0.028 * scale, yc - 0.035 * scale, 0.110 * scale)], [0.006 * scale, 0.008 * scale, 0.006 * scale], brow_mat, par, n=8)
    elif style == 'elder':
        # White hunter mustache & full short beard
        tube('ElderMustache', [(-0.034 * scale, yc - 0.036 * scale, 0.112 * scale), (0, yc - 0.029 * scale, 0.122 * scale), (0.034 * scale, yc - 0.036 * scale, 0.112 * scale)], [0.010 * scale, 0.013 * scale, 0.010 * scale], hair_mat, par, n=10)
        loft_y(
            'ElderBeard',
            [
                (0, yc - 0.155 * scale, 0.088 * scale, 0.026 * scale, 0.022 * scale),
                (0, yc - 0.105 * scale, 0.090 * scale, 0.055 * scale, 0.036 * scale),
                (0, yc - 0.055 * scale, 0.088 * scale, 0.066 * scale, 0.036 * scale),
            ],
            hair_mat,
            par,
            n=16,
            sub=1,
        )
    elif style in ('bully', 'clerk'):
        tube('Mustache', [(-0.028 * scale, yc - 0.036 * scale, 0.112 * scale), (0, yc - 0.032 * scale, 0.118 * scale), (0.028 * scale, yc - 0.036 * scale, 0.112 * scale)], [0.007 * scale, 0.009 * scale, 0.007 * scale], brow_mat, par, n=8)

    return yc


def build_ushanka(par, yc, fur_mat, crown_mat, with_star=True, tilt=0.0, scale=1.0):
    """Authentic 1983 dog-fur Lei Feng Ushanka hat with plush earflaps."""
    hat = group('Ushanka_Pivot', (0, yc + 0.075 * scale, -0.005 * scale), par)
    hat.rotation_euler[1] = tilt
    # Domed cloth/fur crown
    loft_y(
        'Hat_Crown',
        [
            (0, yc + 0.042 * scale, -0.006 * scale, 0.112 * scale, 0.126 * scale),
            (0, yc + 0.105 * scale, -0.008 * scale, 0.116 * scale, 0.128 * scale),
            (0, yc + 0.155 * scale, -0.010 * scale, 0.096 * scale, 0.106 * scale),
            (0, yc + 0.175 * scale, -0.010 * scale, 0.042 * scale, 0.048 * scale),
        ],
        crown_mat,
        hat,
        n=22,
        sub=1,
    )
    # Thick upturned front fur visor (sits comfortably above brows)
    box('Hat_FrontFlap', (0, yc + 0.115 * scale, 0.118 * scale), (0.195 * scale, 0.112 * scale, 0.056 * scale), fur_mat, hat, bevel=0.022)
    # Plush hanging side ear flaps
    for s in (-1, 1):
        loft_y(
            f'Hat_EarFlap_{"L" if s < 0 else "R"}',
            [
                (s * 0.122 * scale, yc - 0.055 * scale, -0.005 * scale, 0.028 * scale, 0.058 * scale),
                (s * 0.124 * scale, yc + 0.020 * scale, -0.005 * scale, 0.032 * scale, 0.076 * scale),
                (s * 0.116 * scale, yc + 0.115 * scale, -0.005 * scale, 0.030 * scale, 0.072 * scale),
            ],
            fur_mat,
            hat,
            n=14,
            sub=1,
        )
    # Rear fur neck warmer
    box('Hat_BackFlap', (0, yc + 0.045 * scale, -0.120 * scale), (0.185 * scale, 0.115 * scale, 0.042 * scale), fur_mat, hat, bevel=0.018)
    if with_star:
        # Subtle worn red-enamel brass star emblem
        cyl('Star_Backing', (0, yc + 0.118 * scale, 0.144 * scale), (0, yc + 0.118 * scale, 0.152 * scale), 0.024 * scale, M['Brass'], hat, verts=10)
        cyl('Star_Enamel', (0, yc + 0.118 * scale, 0.150 * scale), (0, yc + 0.118 * scale, 0.157 * scale), 0.018 * scale, M['EnamelRed'], hat, verts=5)


def build_cap(par, yc, cap_mat, scale=1.0):
    """1983 Liberation cap / peaked flat cap."""
    loft_y(
        'Cap_Crown',
        [
            (0, yc + 0.050 * scale, -0.006 * scale, 0.106 * scale, 0.122 * scale),
            (0, yc + 0.112 * scale, -0.008 * scale, 0.112 * scale, 0.128 * scale),
            (0, yc + 0.148 * scale, -0.010 * scale, 0.095 * scale, 0.110 * scale),
            (0, yc + 0.158 * scale, -0.010 * scale, 0.040 * scale, 0.045 * scale),
        ],
        cap_mat,
        par,
        n=20,
        sub=1,
    )
    box('Cap_Visor', (0, yc + 0.056 * scale, 0.132 * scale), (0.165 * scale, 0.016 * scale, 0.088 * scale), cap_mat, par, bevel=0.006, rot_game=(0.14, 0, 0))


def build_leg(name, hip_x, hip_y, pants_mat, gaiter_mat, boot_mat, par, scale=1.0, slim=False):
    g = group(name, (hip_x, hip_y, 0), par)
    w = 0.88 if slim else 1.0
    # Continuous leg extending seamlessly down into the boot collar (no subsurf pinch gap!)
    loft_y(
        f'{name}_Trouser',
        [
            (hip_x, 0.16 * scale, 0.008, 0.066 * w * scale, 0.070 * w * scale),
            (hip_x, 0.25 * scale, 0.008, 0.070 * w * scale, 0.074 * w * scale),
            (hip_x, 0.46 * scale, 0.010, 0.079 * w * scale, 0.083 * w * scale),
            (hip_x, 0.68 * scale, 0.005, 0.092 * w * scale, 0.098 * w * scale),
            (hip_x, hip_y + 0.06 * scale, 0.0, 0.100 * w * scale, 0.104 * w * scale),
        ],
        pants_mat,
        g,
        n=18,
        sub=0,
    )
    if gaiter_mat:
        loft_y(
            f'{name}_Gaiter',
            [
                (hip_x, 0.19 * scale, 0.006, 0.073 * w * scale, 0.077 * w * scale),
                (hip_x, 0.36 * scale, 0.008, 0.076 * w * scale, 0.080 * w * scale),
            ],
            gaiter_mat,
            g,
            n=18,
            sub=0,
        )
    # Heavy stitched winter boot fused solidly onto thick lug sole
    loft_y(
        f'{name}_BootUpper',
        [
            (hip_x, 0.025 * scale, 0.032, 0.068 * w * scale, 0.102 * scale),
            (hip_x, 0.125 * scale, 0.014, 0.072 * w * scale, 0.084 * scale),
            (hip_x, 0.235 * scale, 0.006, 0.076 * w * scale, 0.080 * scale),
        ],
        boot_mat,
        g,
        n=18,
        sub=0,
    )
    # Foot vamp & rounded toe box fused directly onto sole
    sphere(f'{name}_BootToe', (hip_x, 0.058 * scale, 0.092 * scale), (0.065 * w * scale, 0.048 * scale, 0.108 * scale), boot_mat, g, 16, 10)
    # Thick winter lug sole resting solidly on Y = 0
    box(f'{name}_Sole', (hip_x, 0.018 * scale, 0.052 * scale), (0.132 * w * scale, 0.036 * scale, 0.275 * scale), M['BootSole'], g, bevel=0.008)
    return g


def build_arm(name, sh_x, sh_y, sleeve_mat, cuff_mat, hand_mat, par, scale=1.0, slim=False):
    g = group(name, (sh_x, sh_y, 0), par)
    w = 0.85 if slim else 1.0
    sign = -1.0 if sh_x < 0 else 1.0
    # Smooth natural deltoid shoulder cap tucked cleanly into coat shoulder
    sphere(f'{name}_Shoulder', (sh_x - sign * 0.022 * scale, sh_y - 0.010 * scale, 0), (0.072 * w * scale, 0.072 * w * scale, 0.078 * w * scale), sleeve_mat, g, 16, 10)
    # Continuous padded sleeve extending right into the wrist/hand (zero wrist gap!)
    loft_y(
        f'{name}_Sleeve',
        [
            (sh_x + sign * 0.016 * scale, sh_y - 0.495 * scale, 0.048 * scale, 0.054 * w * scale, 0.056 * w * scale),
            (sh_x + sign * 0.018 * scale, sh_y - 0.42 * scale, 0.040 * scale, 0.060 * w * scale, 0.062 * w * scale),
            (sh_x + sign * 0.020 * scale, sh_y - 0.24 * scale, 0.018 * scale, 0.068 * w * scale, 0.072 * w * scale),
            (sh_x + sign * 0.006 * scale, sh_y - 0.07 * scale, 0.004 * scale, 0.076 * w * scale, 0.080 * w * scale),
            (sh_x - sign * 0.018 * scale, sh_y + 0.01 * scale, 0.0, 0.072 * w * scale, 0.076 * w * scale),
        ],
        sleeve_mat,
        g,
        n=18,
        sub=0,
    )
    if cuff_mat:
        loft_y(
            f'{name}_Cuff',
            [
                (sh_x + sign * 0.016 * scale, sh_y - 0.495 * scale, 0.048 * scale, 0.062 * w * scale, 0.064 * w * scale),
                (sh_x + sign * 0.018 * scale, sh_y - 0.415 * scale, 0.038 * scale, 0.064 * w * scale, 0.066 * w * scale),
            ],
            cuff_mat,
            g,
            n=18,
            sub=0,
        )
    # Sculpted winter glove / hand seamlessly emerging from sleeve cuff
    hx = sh_x + sign * 0.016 * scale
    hy = sh_y - 0.520 * scale
    hz = 0.052 * scale
    sphere(f'{name}_Hand', (hx, hy, hz), (0.042 * w * scale, 0.058 * scale, 0.045 * scale), hand_mat, g, 14, 10)
    sphere(f'{name}_Thumb', (hx - sign * 0.032 * scale, hy + 0.008 * scale, hz + 0.022 * scale), (0.017 * scale, 0.024 * scale, 0.019 * scale), hand_mat, g, 10, 8)
    return g


def build_hunting_gun(arm_r, sh_x, sh_y):
    """Detailed 1983 Chinese hunting shotgun / Type-56 rifle with toggleable weapon parts."""
    gx = sh_x - 0.015
    gy = sh_y - 0.475
    gz = 0.24
    gun = group('GunGroup', (gx, gy, gz), arm_r)
    wood = M['GunWalnut']
    steel = M['GunSteel']
    brass = M['Brass']

    # Ergonomic carved walnut buttstock & grip
    box('Gun_Butt', (gx, gy - 0.042, gz - 0.24), (0.052, 0.128, 0.24), wood, gun, bevel=0.012, rot_game=(0.06, 0, 0))
    box('Gun_Wrist', (gx, gy - 0.015, gz - 0.05), (0.046, 0.078, 0.19), wood, gun, bevel=0.012, rot_game=(0.20, 0, 0))
    # Steel buttplate
    box('Gun_Buttplate', (gx, gy - 0.045, gz - 0.362), (0.054, 0.130, 0.016), steel, gun, bevel=0.004)
    # Receiver block, break-action hinge, hammer & trigger guard
    box('Gun_Receiver', (gx, gy + 0.016, gz + 0.12), (0.058, 0.088, 0.22), steel, gun, bevel=0.008)
    torus('Gun_TriggerGuard', (gx, gy - 0.040, gz + 0.08), 0.032, 0.006, steel, gun, rot_x=0.0)
    cyl('Gun_Trigger', (gx, gy - 0.015, gz + 0.085), (gx, gy - 0.050, gz + 0.075), 0.005, steel, gun, verts=8)
    # Forend wooden handguard
    box('Gun_Forend', (gx, gy - 0.006, gz + 0.38), (0.056, 0.062, 0.34), wood, gun, bevel=0.010)
    # Barrel bands
    for bz in (gz + 0.27, gz + 0.50):
        cyl('Gun_Band', (gx, gy + 0.018, bz - 0.012), (gx, gy + 0.018, bz + 0.012), 0.034, steel, gun, verts=14)

    # Main barrel (named Barrel_Main for Type-56 scale tweak in ModelLoader.ts)
    barrel_main = group('Barrel_Main', (gx, gy + 0.038, gz + 0.22), gun)
    cyl('Barrel_Tube', (gx, gy + 0.038, gz + 0.20), (gx, gy + 0.038, gz + 0.94), 0.020, steel, barrel_main, r2=0.017, verts=16)
    box('Front_Sight', (gx, gy + 0.064, gz + 0.91), (0.012, 0.036, 0.022), steel, barrel_main, bevel=0.002)
    sphere('Sight_Bead', (gx, gy + 0.084, gz + 0.91), (0.006, 0.006, 0.006), brass, barrel_main, 8, 6)

    # Second side-by-side shotgun barrel (Barrel_Second)
    barrel_second = group('Barrel_Second', (gx + 0.042, gy + 0.038, gz + 0.22), gun)
    cyl('Barrel_Tube_2', (gx + 0.042, gy + 0.038, gz + 0.20), (gx + 0.042, gy + 0.038, gz + 0.94), 0.019, steel, barrel_second, r2=0.016, verts=16)

    # Type-56 curved magazine + gas tube + folding spike bayonet (Gun_Mag56)
    mag56 = group('Gun_Mag56', (gx, gy - 0.08, gz + 0.20), gun)
    box('Mag_Body', (gx, gy - 0.105, gz + 0.21), (0.044, 0.175, 0.088), steel, mag56, bevel=0.006, rot_game=(0.24, 0, 0))
    cyl('Gas_Tube', (gx, gy + 0.068, gz + 0.22), (gx, gy + 0.068, gz + 0.62), 0.014, steel, mag56, verts=12)
    cyl('Bayonet_Folded', (gx, gy + 0.005, gz + 0.56), (gx, gy + 0.005, gz + 0.92), 0.011, M['BrightSteel'], mag56, r2=0.003, verts=8)

    # Muzzle point
    group('MuzzlePoint', (gx, gy + 0.038, gz + 0.97), gun)
    return gun


def build_hunter():
    clear()
    root = group('Hunter_1983')
    coat = M['MilitaryCoat']
    fur = M['DogFur']
    pants = M['DarkWool']
    gaiter = M['CanvasGaiter']
    boot = M['WornLeather']
    belt = M['BeltLeather']
    scarf = M['RedWoolScarf']
    skin = M['SkinHunter']
    brow = M['DarkHair']
    brass = M['Brass']
    bamboo = M['WovenBamboo']
    satchel = M['CanvasSatchel']

    # Continuous sculpted 1983 padded military greatcoat (shoulders -> waist cinch -> flared winter coat skirt)
    loft_y(
        'Greatcoat_Torso',
        [
            (0, 0.72, -0.01, 0.245, 0.175),
            (0, 0.86, -0.005, 0.220, 0.158),
            (0, 1.00, 0.00, 0.198, 0.144),
            (0, 1.18, 0.005, 0.226, 0.158, 0.015),
            (0, 1.38, 0.002, 0.256, 0.156, 0.014),
            (0, 1.50, -0.004, 0.242, 0.132),
            (0, 1.56, -0.006, 0.120, 0.095),
        ],
        coat,
        root,
        n=26,
        sub=1,
    )
    # Coat center button placket & brass buttons
    box('Coat_Placket', (0, 1.14, 0.158), (0.068, 0.76, 0.022), coat, root, bevel=0.006)
    for by in (1.42, 1.28, 1.14, 0.92):
        cyl('Coat_Button', (0, by, 0.168), (0, by, 0.178), 0.014, brass, root, verts=10)
    # Side hip flap pockets
    for s in (-1, 1):
        box('Coat_Pocket', (s * 0.145, 0.88, 0.138), (0.11, 0.12, 0.026), coat, root, bevel=0.008, rot_game=(0, s * 0.35, 0))

    # Plush dog-fur shawl collar & red knit wool scarf
    loft_y(
        'Fur_Collar',
        [
            (0, 1.48, -0.008, 0.165, 0.135),
            (0, 1.56, -0.010, 0.175, 0.142),
            (0, 1.62, -0.012, 0.138, 0.118),
        ],
        fur,
        root,
        n=22,
        sub=1,
    )
    torus('Wool_Scarf', (0, 1.59, 0.010), 0.112, 0.036, scarf, root, rot_x=0.08)
    box('Scarf_Tail', (-0.085, 1.43, 0.165), (0.082, 0.24, 0.024), scarf, root, bevel=0.009, rot_game=(-0.10, 0, 0.14))

    # Wide leather waist belt + brass buckle + brass shotgun shells
    loft_y(
        'Waist_Belt',
        [
            (0, 0.975, 0.00, 0.208, 0.154),
            (0, 1.045, 0.00, 0.208, 0.154),
        ],
        belt,
        root,
        n=24,
        sub=0,
    )
    box('Belt_Buckle', (0, 1.01, 0.160), (0.082, 0.072, 0.022), brass, root, bevel=0.005)
    for idx in range(5):
        ang = -0.58 + idx * 0.14
        sx = math.sin(ang) * 0.210
        sz = math.cos(ang) * 0.158
        cyl('Ammo_Shell', (sx, 0.982, sz), (sx, 1.042, sz), 0.011, M['EnamelRed'], root, verts=8)
        cyl('Ammo_Brass', (sx, 0.976, sz), (sx, 0.994, sz), 0.012, brass, root, verts=8)
    # Canvas hunter satchel on right hip + diagonal strap
    box('Satchel_Bag', (0.22, 0.92, 0.04), (0.08, 0.17, 0.16), satchel, root, bevel=0.014)
    cyl('Satchel_Strap_F', (-0.16, 1.52, 0.12), (0.21, 0.98, 0.10), 0.018, belt, root, verts=8)
    cyl('Satchel_Strap_B', (-0.16, 1.52, -0.12), (0.21, 0.98, -0.08), 0.018, belt, root, verts=8)

    # Woven bamboo hunting basket (Basket pivot — ModelLoader attaches loot bundles inside!)
    basket = group('Basket', (0, 1.24, -0.275), root)
    loft_y(
        'Bamboo_Basket_Shell',
        [
            (0, 0.98, -0.255, 0.148, 0.118),
            (0, 1.18, -0.275, 0.188, 0.148),
            (0, 1.44, -0.295, 0.212, 0.162),
        ],
        bamboo,
        basket,
        n=20,
        sub=0,
        cap_top=False,
    )
    torus('Basket_Rim', (0, 1.445, -0.295), 0.190, 0.022, belt, basket, rot_x=0.0)
    for s in (-1, 1):
        cyl('Basket_Strap', (s * 0.17, 1.46, -0.13), (s * 0.17, 1.46, 0.12), 0.016, belt, root, verts=8)
        cyl('Basket_Strap_Front', (s * 0.17, 1.46, 0.12), (s * 0.16, 1.04, 0.14), 0.015, belt, root, verts=8)

    # Sculpted head & authentic Ushanka
    yc = build_sculpted_head(root, 1.56, skin, brow, M['DarkEye'], brow, style='hunter', scale=1.0)
    build_ushanka(root, yc, fur, coat, with_star=True, tilt=0.0, scale=1.0)

    # Articulated legs & arms + gun
    build_leg('Leg_L', -0.120, 0.84, pants, gaiter, boot, root, scale=1.0)
    build_leg('Leg_R', 0.120, 0.84, pants, gaiter, boot, root, scale=1.0)
    build_arm('Arm_L', -0.275, 1.45, coat, fur, boot, root, scale=1.0)
    arm_r = build_arm('Arm_R', 0.275, 1.45, coat, fur, boot, root, scale=1.0)
    build_hunting_gun(arm_r, 0.275, 1.45)

    save_character('hunter', root, 1.88)


def build_npc(role):
    clear()
    specs = {
        'npc_wife': {
            'scale': 0.92,
            'slim': True,
            'coat': M['FloralCoat'],
            'pants': M['DarkWool'],
            'boot': M['WornLeather'],
            'skin': M['SkinWoman'],
            'hair': M['DarkHair'],
            'headwear': 'braids',
            'collar': 'scarf_cream',
            'club': False,
        },
        'npc_clerk': {
            'scale': 0.97,
            'slim': False,
            'coat': M['BlueWorkCoat'],
            'pants': M['DarkWool'],
            'boot': M['WornLeather'],
            'skin': M['SkinMan'],
            'hair': M['DarkHair'],
            'headwear': 'cap_blue',
            'collar': 'shirt',
            'club': False,
        },
        'npc_elder': {
            'scale': 0.96,
            'slim': False,
            'coat': M['SheepskinCoat'],
            'pants': M['DarkWool'],
            'boot': M['WornLeather'],
            'skin': M['SkinElder'],
            'hair': M['WhiteHair'],
            'headwear': 'ushanka_elder',
            'collar': 'fur',
            'club': False,
        },
        'npc_dealer': {
            'scale': 0.99,
            'slim': True,
            'coat': M['CharcoalOvercoat'],
            'pants': M['DarkWool'],
            'boot': M['DarkLeather'],
            'skin': M['SkinMan'],
            'hair': M['DarkHair'],
            'headwear': 'cap_dark',
            'collar': 'scarf_wine',
            'club': False,
        },
        'npc_bully': {
            'scale': 1.04,
            'slim': False,
            'coat': M['BullyCoat'],
            'pants': M['DarkWool'],
            'boot': M['DarkLeather'],
            'skin': M['SkinBully'],
            'hair': M['DarkHair'],
            'headwear': 'ushanka_bully',
            'collar': 'fur_heavy',
            'club': True,
        },
        'npc_thug': {
            'scale': 1.00,
            'slim': False,
            'coat': M['ThugCoat'],
            'pants': M['DarkWool'],
            'boot': M['WornLeather'],
            'skin': M['SkinBully'],
            'hair': M['DarkHair'],
            'headwear': 'ushanka_thug',
            'collar': 'none',
            'club': True,
        },
    }
    sp = specs[role]
    s = sp['scale']
    slim = sp['slim']
    w = 0.86 if slim else (1.08 if role == 'npc_bully' else 1.0)
    root = group(f'Char_{role}')

    # Continuous coat / jacket torso
    hem_y = 0.66 * s if role in ('npc_dealer', 'npc_bully', 'npc_elder') else 0.74 * s
    loft_y(
        'Coat_Torso',
        [
            (0, hem_y, -0.008, 0.235 * w * s, 0.165 * s),
            (0, 0.88 * s, -0.004, 0.205 * w * s, 0.150 * s),
            (0, 1.04 * s, 0.002, 0.192 * w * s, 0.142 * s),
            (0, 1.24 * s, 0.006, 0.222 * w * s, 0.154 * s, 0.016 * s if role == 'npc_wife' else 0.010 * s),
            (0, 1.42 * s, 0.002, 0.246 * w * s, 0.148 * s),
            (0, 1.52 * s, -0.004, 0.225 * w * s, 0.125 * s),
            (0, 1.57 * s, -0.006, 0.115 * s, 0.092 * s),
        ],
        sp['coat'],
        root,
        n=24,
        sub=1,
    )
    # Placket & buttons
    box('Placket', (0, 1.15 * s, 0.152 * s), (0.056 * s, 0.68 * s, 0.020 * s), sp['coat'], root, bevel=0.005)
    for by in (1.38 * s, 1.24 * s, 1.10 * s, 0.96 * s):
        cyl('Button', (0, by, 0.160 * s), (0, by, 0.168 * s), 0.011 * s, M['HornButton'], root, verts=8)

    if role in ('npc_bully', 'npc_elder', 'npc_thug'):
        loft_y('Belt', [(0, 0.99 * s, 0, 0.200 * w * s, 0.148 * s), (0, 1.05 * s, 0, 0.200 * w * s, 0.148 * s)], M['BeltLeather'], root, n=22, sub=0)
        box('Buckle', (0, 1.02 * s, 0.154 * s), (0.068 * s, 0.058 * s, 0.020 * s), M['Brass'], root, bevel=0.004)
    if role == 'npc_clerk':
        for sx in (-1, 1):
            box('ChestPocket', (sx * 0.105 * s, 1.29 * s, 0.150 * s), (0.088 * s, 0.096 * s, 0.020 * s), sp['coat'], root, bevel=0.006)
    if role == 'npc_dealer':
        box('DealerSatchel', (0.21 * s, 0.94 * s, 0.03 * s), (0.07 * s, 0.18 * s, 0.21 * s), M['DarkLeather'], root, bevel=0.010)
        cyl('DealerStrap', (-0.14 * s, 1.50 * s, 0.11 * s), (0.20 * s, 0.98 * s, 0.09 * s), 0.014 * s, M['DarkLeather'], root, verts=8)

    # Collar / Scarf
    col = sp['collar']
    if col == 'scarf_cream':
        torus('Scarf', (0, 1.58 * s, 0.008 * s), 0.104 * s, 0.036 * s, M['CreamScarf'], root, rot_x=0.08)
        box('ScarfTail', (0.075 * s, 1.42 * s, 0.155 * s), (0.075 * s, 0.24 * s, 0.024 * s), M['CreamScarf'], root, bevel=0.008, rot_game=(-0.1, 0, -0.12))
    elif col == 'scarf_wine':
        torus('Scarf', (0, 1.58 * s, 0.008 * s), 0.108 * s, 0.034 * s, M['WineScarf'], root, rot_x=0.08)
        box('ScarfTail', (-0.06 * s, 1.44 * s, 0.158 * s), (0.070 * s, 0.22 * s, 0.020 * s), M['WineScarf'], root, bevel=0.006)
    elif col in ('fur', 'fur_heavy'):
        r_mul = 1.15 if col == 'fur_heavy' else 1.0
        loft_y(
            'FurCollar',
            [
                (0, 1.48 * s, -0.008 * s, 0.165 * r_mul * s, 0.135 * s),
                (0, 1.56 * s, -0.010 * s, 0.175 * r_mul * s, 0.142 * s),
                (0, 1.62 * s, -0.012 * s, 0.135 * r_mul * s, 0.115 * s),
            ],
            M['DogFur'],
            root,
            n=20,
            sub=1,
        )

    # Sculpted head
    face_style = role.replace('npc_', '')
    yc = build_sculpted_head(root, 1.56 * s, sp['skin'], sp['hair'], M['DarkEye'], sp['hair'], style=face_style, scale=s)

    # Headwear / hair
    hw = sp['headwear']
    if hw == 'braids':
        # Soft parted black hair crown + twin shoulder braids
        loft_y(
            'HairCrown',
            [
                (0, yc + 0.010 * s, -0.022 * s, 0.105 * s, 0.114 * s),
                (0, yc + 0.085 * s, -0.014 * s, 0.106 * s, 0.120 * s),
                (0, yc + 0.132 * s, -0.012 * s, 0.080 * s, 0.092 * s),
                (0, yc + 0.144 * s, -0.010 * s, 0.030 * s, 0.034 * s),
            ],
            sp['hair'],
            root,
            n=20,
            sub=1,
        )
        for sx in (-1, 1):
            tube(
                'Braid',
                [
                    (sx * 0.095 * s, yc + 0.02 * s, -0.04 * s),
                    (sx * 0.118 * s, yc - 0.12 * s, -0.02 * s),
                    (sx * 0.125 * s, yc - 0.25 * s, 0.04 * s),
                    (sx * 0.115 * s, yc - 0.36 * s, 0.08 * s),
                ],
                [0.030 * s, 0.028 * s, 0.024 * s, 0.014 * s],
                sp['hair'],
                root,
                n=10,
            )
            sphere('HairTie', (sx * 0.117 * s, yc - 0.33 * s, 0.07 * s), (0.020 * s, 0.016 * s, 0.020 * s), M['EnamelRed'], root, 10, 6)
    elif hw == 'cap_blue':
        build_cap(root, yc, M['BlueWorkCoat'], scale=s)
    elif hw == 'cap_dark':
        build_cap(root, yc, M['CharcoalOvercoat'], scale=s)
    elif hw == 'ushanka_elder':
        build_ushanka(root, yc, M['FoxFur'], M['SheepskinCoat'], with_star=False, tilt=0.0, scale=s)
    elif hw == 'ushanka_bully':
        build_ushanka(root, yc, M['DogFur'], M['BullyCoat'], with_star=False, tilt=0.10, scale=s)
    elif hw == 'ushanka_thug':
        build_ushanka(root, yc, M['DogFur'], M['ThugCoat'], with_star=False, tilt=-0.04, scale=s)

    # Articulated limbs
    hip_x = 0.110 * w * s
    sh_x = 0.255 * w * s
    build_leg('Leg_L', -hip_x, 0.84 * s, sp['pants'], None, sp['boot'], root, scale=s, slim=slim)
    build_leg('Leg_R', hip_x, 0.84 * s, sp['pants'], None, sp['boot'], root, scale=s, slim=slim)
    hand_mat = sp['boot'] if role in ('npc_elder', 'npc_bully', 'npc_thug') else sp['skin']
    build_arm('Arm_L', -sh_x, 1.44 * s, sp['coat'], None, hand_mat, root, scale=s, slim=slim)
    arm_r = build_arm('Arm_R', sh_x, 1.44 * s, sp['coat'], None, hand_mat, root, scale=s, slim=slim)

    if sp['club']:
        # Heavy weathered oak cudgel held in Arm_R
        hx = sh_x + 0.018 * s
        hy = 1.44 * s - 0.515 * s
        hz = 0.06 * s
        cyl('Oak_Club', (hx, hy - 0.08 * s, hz - 0.12 * s), (hx, hy + 0.28 * s, hz + 0.78 * s), 0.028 * s, M['GunWalnut'], arm_r, r2=0.046 * s, verts=12)
        cyl('Club_Band', (hx, hy + 0.22 * s, hz + 0.64 * s), (hx, hy + 0.25 * s, hz + 0.70 * s), 0.046 * s, M['GunSteel'], arm_r, verts=12)

    save_character(role, root, 1.88 * s)


def merge_by_pivot(root):
    """Merge meshes per pivot empty to keep draw calls low while preserving all named pivots."""
    empties = [root] + [o for o in root.children_recursive if o.type == 'EMPTY']
    for pivot in empties:
        meshes = [o for o in pivot.children if o.type == 'MESH']
        if len(meshes) <= 1:
            continue
        bpy.ops.object.select_all(action='DESELECT')
        for m in meshes:
            m.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
        bpy.context.object.name = f'{pivot.name}_Mesh'


def render_studio_preview(key, height):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 900
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get('Background').inputs[0].default_value = (0.20, 0.24, 0.28, 1.0)
    scene.world.node_tree.nodes.get('Background').inputs[1].default_value = 0.45
    scene.view_settings.view_transform = 'AgX'

    floor = box('PREVIEW_FLOOR', (0, -0.05, 0), (30, 0.1, 30), M['StudioFloor'], bevel=0.0)
    target = P((0, height * 0.52, 0))
    for name, pos, energy, col, sz in [
        ('Key', (2.2, 2.8, 2.8), 420, (1.0, 0.90, 0.78), 2.2),
        ('Fill', (-2.6, 1.8, 1.8), 220, (0.72, 0.84, 1.0), 2.8),
        ('Rim', (0.4, 2.5, -2.6), 480, (1.0, 0.95, 0.86), 1.8),
    ]:
        ldata = bpy.data.lights.new(name, 'AREA')
        ldata.energy = energy
        ldata.color = col
        ldata.shape = 'DISK'
        ldata.size = sz
        lo = bpy.data.objects.new(name, ldata)
        scene.collection.objects.link(lo)
        lo.location = P(pos)
        lo.rotation_euler = (target - lo.location).to_track_quat('-Z', 'Y').to_euler()

    cdata = bpy.data.cameras.new('PreviewCam')
    cdata.type = 'ORTHO'
    cdata.ortho_scale = height * 1.28
    cam = bpy.data.objects.new('PreviewCam', cdata)
    scene.collection.objects.link(cam)
    scene.camera = cam

    for suffix, cam_pos in [('front', (1.2, height * 0.56, 3.0)), ('back', (-1.5, height * 0.56, -2.8))]:
        if key != 'hunter' and suffix == 'back':
            continue
        cam.location = P(cam_pos)
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(OUT / f'characters-{key}-{suffix}.png')
        bpy.ops.render.render(write_still=True)

    for o in list(scene.objects):
        if o == floor or o.type in ('LIGHT', 'CAMERA'):
            bpy.data.objects.remove(o, do_unlink=True)


def save_character(key, root, height):
    merge_by_pivot(root)
    bpy.context.view_layer.update()
    objs = [root] + list(root.children_recursive)
    meshes = [o for o in objs if o.type == 'MESH']
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    for o in meshes:
        o.data.calc_loop_triangles()

    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = root

    glb_path = MODELS / f'{key}.glb'
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials='EXPORT',
        export_animations=False,
        export_image_format='WEBP',
        export_image_quality=88,
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / f'characters-{key}.blend'), compress=True)

    rec = {
        'asset': key,
        'triangles': sum(len(o.data.loop_triangles) for o in meshes),
        'meshes': len(meshes),
        'pivots': [o.name for o in objs if o.type == 'EMPTY'],
        'bounds_blender': [[round(min(p[i] for p in pts), 3), round(max(p[i] for p in pts), 3)] for i in range(3)],
        'glb_bytes': glb_path.stat().st_size,
    }
    MANIFEST.append(rec)
    print('CHAR_COMPLETE', json.dumps(rec, ensure_ascii=False))
    render_studio_preview(key, height)


def init_materials():
    make_pbr_mat('MilitaryCoat', 'quilted', (0.21, 0.27, 0.16), rough=0.88)
    make_pbr_mat('FloralCoat', 'floral', (0.44, 0.12, 0.12), rough=0.86)
    make_pbr_mat('BlueWorkCoat', 'quilted', (0.13, 0.21, 0.30), rough=0.84)
    make_pbr_mat('SheepskinCoat', 'leather', (0.34, 0.25, 0.16), rough=0.86)
    make_pbr_mat('CharcoalOvercoat', 'wool', (0.12, 0.12, 0.15), rough=0.86)
    make_pbr_mat('BullyCoat', 'leather', (0.20, 0.095, 0.085), rough=0.72)
    make_pbr_mat('ThugCoat', 'quilted', (0.20, 0.19, 0.17), rough=0.88)
    make_pbr_mat('DarkWool', 'wool', (0.11, 0.13, 0.16), rough=0.90)
    make_pbr_mat('CanvasGaiter', 'wool', (0.29, 0.26, 0.20), rough=0.90)
    make_pbr_mat('CanvasSatchel', 'wool', (0.38, 0.31, 0.21), rough=0.88)
    make_pbr_mat('DogFur', 'fur', (0.22, 0.145, 0.090), rough=0.92)
    make_pbr_mat('FoxFur', 'fur', (0.45, 0.29, 0.17), rough=0.92)
    make_pbr_mat('WornLeather', 'leather', (0.13, 0.09, 0.065), rough=0.68)
    make_pbr_mat('DarkLeather', 'leather', (0.06, 0.055, 0.055), rough=0.58)
    make_pbr_mat('BeltLeather', 'leather', (0.21, 0.115, 0.060), rough=0.62)
    make_pbr_mat('RedWoolScarf', 'wool', (0.42, 0.10, 0.085), rough=0.92)
    make_pbr_mat('CreamScarf', 'wool', (0.76, 0.72, 0.64), rough=0.92)
    make_pbr_mat('WineScarf', 'wool', (0.36, 0.075, 0.095), rough=0.90)
    make_pbr_mat('SkinHunter', 'skin', (0.64, 0.43, 0.30), rough=0.72, accent='male')
    make_pbr_mat('SkinWoman', 'skin', (0.76, 0.56, 0.44), rough=0.68)
    make_pbr_mat('SkinMan', 'skin', (0.62, 0.43, 0.31), rough=0.74, accent='male')
    make_pbr_mat('SkinElder', 'skin', (0.58, 0.41, 0.30), rough=0.78, accent='male')
    make_pbr_mat('SkinBully', 'skin', (0.56, 0.37, 0.25), rough=0.74, accent='male')
    make_pbr_mat('WovenBamboo', 'bamboo', (0.54, 0.40, 0.22), rough=0.84)
    make_pbr_mat('GunWalnut', 'walnut', (0.25, 0.13, 0.065), rough=0.56)
    make_pbr_mat('GunSteel', 'gunmetal', (0.11, 0.12, 0.13), rough=0.38, metal=0.82)

    plain_mat('DarkHair', (0.04, 0.035, 0.032), rough=0.72)
    plain_mat('WhiteHair', (0.74, 0.75, 0.76), rough=0.78)
    plain_mat('Stubble', (0.24, 0.17, 0.13), rough=0.84)
    plain_mat('EyeWhite', (0.86, 0.85, 0.82), rough=0.22)
    plain_mat('DarkEye', (0.02, 0.015, 0.012), rough=0.14)
    plain_mat('LipNatural', (0.44, 0.24, 0.20), rough=0.62)
    plain_mat('LipWoman', (0.56, 0.20, 0.20), rough=0.52)
    plain_mat('Brass', (0.52, 0.37, 0.14), rough=0.34, metal=0.82)
    plain_mat('BrightSteel', (0.55, 0.58, 0.60), rough=0.28, metal=0.88)
    plain_mat('EnamelRed', (0.52, 0.08, 0.065), rough=0.36, metal=0.10)
    plain_mat('HornButton', (0.16, 0.13, 0.10), rough=0.48)
    plain_mat('BootSole', (0.04, 0.04, 0.04), rough=0.88)
    plain_mat('StudioFloor', (0.20, 0.23, 0.26), rough=0.88)


def main():
    init_materials()
    all_keys = ['hunter', 'npc_wife', 'npc_clerk', 'npc_elder', 'npc_dealer', 'npc_bully', 'npc_thug']
    selected = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else all_keys
    for key in selected:
        if key == 'hunter':
            build_hunter()
        else:
            build_npc(key)
    (OUT / 'characters-manifest.json').write_text(json.dumps(MANIFEST, ensure_ascii=False, indent=2), encoding='utf-8')
    print('CHARACTERS_REBUILD_COMPLETE')


if __name__ == '__main__':
    main()
