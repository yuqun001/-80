"""Blender 5.3 Mountain Hunting Zone & Natural Landmark Builder for Linhai 1983.
Modeled faithfully from art/map-design/mountain-hunting-gpt.png.
Game coordinate convention: (X right, Y up, Z forward).
Exports packed PBR GLB files into public/assets/models/env/.
"""
import bpy
import bmesh
import math
import random
import os
import numpy as np
from pathlib import Path
from mathutils import Vector, Euler

ROOT = Path(r"C:\Users\60403\AppData\Roaming\ohmygame\data\projects\da09ffe7-b962-4419-ac27-82586459ec1c\workspace")
OUT_GLB = ROOT / "public" / "assets" / "models" / "env"
TEX_DIR = ROOT / "blender-assets" / "map-textures"
OUT_GLB.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)

random.seed(198302)


def P(p):
    return Vector((float(p[0]), -float(p[2]), float(p[1])))


def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for db in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.armatures, bpy.data.actions, bpy.data.cameras, bpy.data.lights):
        for item in list(db):
            if item.users == 0:
                db.remove(item)


def get_bsdf(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def make_image(name, rgb_or_gray, is_color=True):
    h, w = rgb_or_gray.shape[:2]
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name, width=w, height=h, alpha=True)
    if not is_color:
        img.colorspace_settings.name = 'Non-Color'
    rgba = np.ones((h, w, 4), dtype=np.float32)
    if rgb_or_gray.ndim == 2:
        rgba[:, :, :3] = rgb_or_gray[:, :, None]
    else:
        rgba[:, :, :3] = rgb_or_gray[:, :, :3]
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(TEX_DIR / f"{name}.png")
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def make_pbr_mat(name, kind, base_rgb, rough=0.84, metal=0.0, size=256):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    rng = np.random.default_rng(abs(hash(name)) % (2**32))
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size
    v = yy / size
    fine = rng.random((size, size)).astype(np.float32)
    cloud = np.zeros((size, size), dtype=np.float32)
    for freq, amp in [(2, 0.38), (5, 0.24), (11, 0.14), (23, 0.08)]:
        cloud += amp * np.sin(u * freq * 6.283 + rng.random() * 6.28) * np.cos(v * (freq + 1) * 6.283 + rng.random() * 6.28)

    detail = (fine - 0.5) * 0.08 + cloud * 0.12
    height = np.full((size, size), 0.5, dtype=np.float32) + detail
    rgb = np.broadcast_to(np.array(base_rgb, dtype=np.float32), (size, size, 3)).copy()

    if kind == 'birch':
        # Authentic Northeast white papery birch bark with dark horizontal lenticels
        rgb[:] = np.array([0.86, 0.85, 0.81], dtype=np.float32)
        rgb *= (1.0 + cloud[:, :, None] * 0.08 + (fine - 0.5)[:, :, None] * 0.04)
        # Horizontal dark dashes (lenticels)
        dash_field = np.sin(v * 210 + cloud * 6.0) * np.sin(u * 26 + v * 11 + cloud * 3.0)
        lenticels = (dash_field > 0.72) & (fine > 0.30)
        scars = (cloud > 0.38) & (np.abs(np.sin(v * 48)) > 0.72)
        rgb[lenticels] = np.array([0.16, 0.14, 0.12])
        rgb[scars] = np.array([0.22, 0.19, 0.16])
        # Darker base bark
        base_mask = np.clip((0.18 - v) / 0.18, 0.0, 1.0)
        rgb = rgb * (1.0 - base_mask[:, :, None] * 0.65) + np.array([0.18, 0.16, 0.14]) * (base_mask[:, :, None] * 0.65)
        height = np.where(lenticels | scars, 0.35, 0.62 + detail * 0.4)
    elif kind == 'pine_bark':
        plates = np.sin(u * 95 + cloud * 9) * 0.18 + np.sin(v * 34 + cloud * 4) * 0.12
        rgb *= (1.0 + plates[:, :, None] + (fine - 0.5)[:, :, None] * 0.12)
        height = 0.5 + plates * 0.9
    elif kind == 'needles':
        needles = np.sin(u * 190 + v * 140 + cloud * 12) * 0.14 + (fine - 0.5) * 0.18
        rgb *= (1.0 + needles[:, :, None] + cloud[:, :, None] * 0.16)
        # Subtle frost specks on needles
        frost = (fine > 0.88) & (cloud > 0.05)
        rgb[frost] = np.array([0.82, 0.88, 0.94])
        height = 0.5 + needles * 0.7
    elif kind == 'granite':
        veins = np.abs(np.sin(u * 14 + v * 18 + cloud * 8))
        strata = np.sin(v * 42 + cloud * 5) * 0.14
        rgb *= (1.0 + strata[:, :, None] + cloud[:, :, None] * 0.25 + (fine - 0.5)[:, :, None] * 0.14)
        rgb[veins < 0.08] *= 0.62
        # Patchy mountain moss / lichen
        moss = (cloud > 0.34) & (fine > 0.45)
        rgb[moss] = rgb[moss] * 0.55 + np.array([0.24, 0.31, 0.19]) * 0.45
        height = 0.5 + strata + cloud * 0.28 + (fine - 0.5) * 0.15
    elif kind == 'wood':
        grain = np.sin(v * 240 + np.sin(u * 14) * 4.5 + cloud * 4.0)
        planks = ((u * 5) % 1.0) < 0.045
        rgb *= (1.0 + grain[:, :, None] * 0.10 + cloud[:, :, None] * 0.14)
        rgb[planks] *= 0.48
        height = np.where(planks, 0.22, 0.55 + grain * 0.16)
    elif kind == 'snow':
        rgb *= (1.0 + cloud[:, :, None] * 0.04 + (fine - 0.5)[:, :, None] * 0.025)
        height = 0.5 + cloud * 0.10
    elif kind == 'mountain':
        # High-contrast alpine granite & snow streaks for distant peaks
        streaks = np.sin(u * 28 + cloud * 9) * 0.22 + np.sin(v * 22 - cloud * 6) * 0.18
        snow_mask = np.clip((v * 1.15 + cloud * 0.45 + streaks * 0.45 - 0.32) * 2.2, 0.0, 1.0)
        rock_col = np.array([0.26, 0.30, 0.36], dtype=np.float32) * (1.0 + (fine - 0.5)[:, :, None] * 0.18)
        snow_col = np.array([0.87, 0.91, 0.96], dtype=np.float32) * (1.0 + cloud[:, :, None] * 0.05)
        rgb = rock_col * (1.0 - snow_mask[:, :, None]) + snow_col * snow_mask[:, :, None]
        height = 0.5 + streaks * 0.7 + cloud * 0.3

    rgb = np.clip(rgb, 0.0, 1.0)
    albedo_img = make_image(f"{name}_col", rgb, True)
    dy, dx = np.gradient(height)
    norm = np.stack([-dx * 8.0, -dy * 8.0, np.ones_like(dx)], axis=-1)
    norm /= np.linalg.norm(norm, axis=-1, keepdims=True)
    norm_img = make_image(f"{name}_nrm", norm * 0.5 + 0.5, False)
    rough_img = make_image(f"{name}_rgh", np.clip(rough + detail * 0.4, 0.2, 0.98), False)

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*base_rgb, 1.0)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = get_bsdf(mat)
    bsdf.inputs['Metallic'].default_value = metal

    t_col = nodes.new('ShaderNodeTexImage')
    t_col.image = albedo_img
    links.new(t_col.outputs['Color'], bsdf.inputs['Base Color'])

    t_rgh = nodes.new('ShaderNodeTexImage')
    t_rgh.image = rough_img
    links.new(t_rgh.outputs['Color'], bsdf.inputs['Roughness'])

    t_nrm = nodes.new('ShaderNodeTexImage')
    t_nrm.image = norm_img
    nrm_node = nodes.new('ShaderNodeNormalMap')
    nrm_node.inputs['Strength'].default_value = 0.58
    links.new(t_nrm.outputs['Color'], nrm_node.inputs['Color'])
    links.new(nrm_node.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def make_simple_mat(name, rgb, rough=0.72, metal=0.0, emission=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1.0)
    bsdf = get_bsdf(mat)
    bsdf.inputs['Base Color'].default_value = (*rgb, 1.0)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    if emission > 0:
        bsdf.inputs['Emission Color'].default_value = (*rgb, 1.0)
        bsdf.inputs['Emission Strength'].default_value = emission
    return mat


def get_mats():
    return {
        'wood': make_pbr_mat('Mat_MtnWood', 'wood', (0.37, 0.26, 0.16), rough=0.86),
        'wood_dark': make_pbr_mat('Mat_MtnDarkWood', 'wood', (0.21, 0.14, 0.09), rough=0.88),
        'pine_bark': make_pbr_mat('Mat_PineBark', 'pine_bark', (0.28, 0.18, 0.12), rough=0.92),
        'ancient_bark': make_pbr_mat('Mat_AncientBark', 'pine_bark', (0.30, 0.21, 0.14), rough=0.94),
        'birch_bark': make_pbr_mat('Mat_BirchBark', 'birch', (0.86, 0.85, 0.82), rough=0.78),
        'birch_twig': make_simple_mat('Mat_BirchTwig', (0.34, 0.27, 0.21), rough=0.88),
        'birch_frost': make_simple_mat('Mat_BirchFrost', (0.76, 0.72, 0.65), rough=0.90),
        'needles': make_pbr_mat('Mat_PineNeedles', 'needles', (0.14, 0.24, 0.15), rough=0.86),
        'ancient_needles': make_pbr_mat('Mat_AncientNeedles', 'needles', (0.16, 0.28, 0.16), rough=0.84),
        'granite': make_pbr_mat('Mat_GraniteCrag', 'granite', (0.40, 0.42, 0.44), rough=0.92),
        'snow': make_pbr_mat('Mat_MtnSnow', 'snow', (0.91, 0.94, 0.98), rough=0.70),
        'mountain': make_pbr_mat('Mat_AlpinePeaks', 'mountain', (0.55, 0.60, 0.66), rough=0.88),
        'iron': make_simple_mat('Mat_MtnIron', (0.16, 0.17, 0.19), rough=0.48, metal=0.80),
        'window': make_simple_mat('Mat_TowerWarmWin', (0.96, 0.72, 0.34), rough=0.22, emission=1.15),
    }


def add_box_uv(obj, uv_scale=2.0):
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    uv_layer = mesh.uv_layers.active
    for poly in mesh.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        axes = [i for i in range(3) if i != ax]
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            uv_layer.data[li].uv = (co[axes[0]] / uv_scale, co[axes[1]] / uv_scale)


def mk_root(name):
    empty = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(empty)
    return empty


def link_parent(obj, parent):
    if parent:
        obj.parent = parent
    return obj


def mk_box(name, pos, size, mat, parent=None, rot=(0, 0, 0), uv_scale=2.0, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=P(pos))
    o = bpy.context.active_object
    o.name = name
    o.dimensions = (size[0], size[2], size[1])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if any(rot):
        o.rotation_euler = Euler((rot[0], -rot[2], rot[1]), 'XYZ')
    add_box_uv(o, uv_scale)
    o.data.materials.append(mat)
    if bevel > 0:
        mod = o.modifiers.new("Bevel", 'BEVEL')
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return link_parent(o, parent)


def mk_cyl(name, a, b, r1, mat, parent=None, r2=None, segs=10):
    va, vb = P(a), P(b)
    v = vb - va
    if v.length < 1e-4:
        return None
    bpy.ops.mesh.primitive_cone_add(
        vertices=segs, radius1=r1, radius2=r1 if r2 is None else r2, depth=v.length, location=(va + vb) * 0.5
    )
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
    for p in o.data.polygons:
        p.use_smooth = True
    add_box_uv(o, 1.5)
    o.data.materials.append(mat)
    return link_parent(o, parent)


def mk_sculpted_rock(name, pos, radii, mat, parent=None, seed=1, subdiv=2, snow_cap=True, snow_mat=None):
    """Faceted angular granite rock with optional sculpted top snow mantle."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    rng = random.Random(seed)
    # Random angular plane directions for rocky faceting
    planes = [(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.5, 1))).normalized(), rng.uniform(0.62, 0.92)) for _ in range(7)]
    rx, ry, rz = radii
    for v in bm.verts:
        p = v.co.copy()
        for pn, pd in planes:
            d = p.dot(pn)
            if d > pd:
                p -= pn * (d - pd) * 0.72
        n_j = math.sin(p.x * 5.2 + seed) * math.cos(p.y * 4.7 - seed) * 0.14 + rng.uniform(-0.04, 0.04)
        p *= (1.0 + n_j)
        # Game (x, y, z) -> Blender (x, -z, y)
        v.co = Vector((p.x * rx, -p.y * rz, p.z * ry))
        if v.co.z < -ry * 0.45:
            v.co.z = -ry * 0.45
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.location = P(pos)
    add_box_uv(o, 2.2)
    o.data.materials.append(mat)
    link_parent(o, parent)

    if snow_cap and snow_mat:
        # Create organic snow blanket sitting on top faces
        bm_s = bmesh.new()
        bmesh.ops.create_icosphere(bm_s, subdivisions=subdiv, radius=1.0)
        for v in bm_s.verts:
            p = v.co.copy()
            if p.z < 0.10:
                p.z = 0.10
            v.co = Vector((p.x * rx * 0.88, -p.y * rz * 0.88, (p.z * 0.62 + 0.36) * ry))
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        me_s = bpy.data.meshes.new(f"{name}_Snow")
        bm_s.to_mesh(me_s)
        bm_s.free()
        for f in me_s.polygons:
            f.use_smooth = True
        o_s = bpy.data.objects.new(f"{name}_Snow", me_s)
        bpy.context.collection.objects.link(o_s)
        o_s.location = P((pos[0], pos[1] + 0.08, pos[2]))
        add_box_uv(o_s, 2.0)
        o_s.data.materials.append(snow_mat)
        link_parent(o_s, parent)
    return o


def mk_foliage_pad(name, pos, radii, mat, parent=None, seed=1, snow_mat=None, snow_scale=0.86):
    """Organic scalloped pine-needle bough pad (irregular layered silhouette, never a plain sphere/cone!)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    rx, ry, rz = radii
    rng = random.Random(seed)
    for v in bm.verts:
        ang = math.atan2(v.co.y, v.co.x)
        lobe = 1.0 + 0.24 * math.sin(ang * 5.0 + seed) + 0.14 * math.cos(ang * 9.0 - seed * 1.7)
        # Droop outer skirt slightly like heavy winter pine boughs
        r_xy = math.hypot(v.co.x, v.co.y)
        droop = -0.32 * (r_xy ** 1.6)
        vx = v.co.x * rx * lobe
        vy = -v.co.y * rz * lobe
        vz = (v.co.z * ry + droop * ry) * (0.88 + rng.uniform(0.0, 0.20))
        v.co = Vector((vx, vy, vz))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.location = P(pos)
    add_box_uv(o, 1.4)
    o.data.materials.append(mat)
    link_parent(o, parent)

    if snow_mat:
        bm_s = bmesh.new()
        bmesh.ops.create_icosphere(bm_s, subdivisions=2, radius=1.0)
        for v in bm_s.verts:
            ang = math.atan2(v.co.y, v.co.x)
            lobe = 1.0 + 0.22 * math.sin(ang * 5.0 + seed) + 0.12 * math.cos(ang * 9.0 - seed * 1.7)
            r_xy = math.hypot(v.co.x, v.co.y)
            droop = -0.26 * (r_xy ** 1.6)
            pz = max(0.02, v.co.z * 0.52 + 0.45)
            v.co = Vector((v.co.x * rx * snow_scale * lobe, -v.co.y * rz * snow_scale * lobe, (pz + droop) * ry))
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        me_s = bpy.data.meshes.new(f"{name}_Snow")
        bm_s.to_mesh(me_s)
        bm_s.free()
        for f in me_s.polygons:
            f.use_smooth = True
        o_s = bpy.data.objects.new(f"{name}_Snow", me_s)
        bpy.context.collection.objects.link(o_s)
        o_s.location = P((pos[0], pos[1] + ry * 0.22, pos[2]))
        add_box_uv(o_s, 1.6)
        o_s.data.materials.append(snow_mat)
        link_parent(o_s, parent)
    return o


def export_glb(root_obj, filename):
    bpy.ops.object.select_all(action='DESELECT')
    def sel(o):
        o.select_set(True)
        for c in o.children:
            sel(c)
    sel(root_obj)
    out_path = str(OUT_GLB / filename)
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials='EXPORT',
        export_image_format='AUTO',
    )
    print(f"Exported {filename} -> {os.path.getsize(out_path) // 1024} KB")


# ==============================================================================
# 1. ARCHED HEAVY-TIMBER RIVER BRIDGE (冰河跨河拱形木桥)
# ==============================================================================
def build_timber_bridge():
    clear_scene()
    mats = get_mats()
    root = mk_root("TimberBridge")

    span_z = 28.0
    width_x = 8.4
    arch_h = 0.85

    def deck_y(z):
        t = z / (span_z * 0.5)  # -1..1
        return 0.20 + arch_h * max(0.0, 1.0 - t * t)

    # Heavy longitudinal under-stringer beams following camber
    segs = 14
    for s in range(segs):
        z0 = -span_z * 0.5 + (s / segs) * span_z
        z1 = -span_z * 0.5 + ((s + 1) / segs) * span_z
        y0, y1 = deck_y(z0), deck_y(z1)
        zc = (z0 + z1) * 0.5
        yc = (y0 + y1) * 0.5
        ang = math.atan2(y1 - y0, z1 - z0)
        seg_len = math.hypot(z1 - z0, y1 - y0)
        # Plank deck segment
        mk_box(f"Deck_{s}", (0, yc, zc), (width_x, 0.28, seg_len + 0.06), mats['wood'], root, rot=(-ang, 0, 0), uv_scale=2.2)
        # Longitudinal beams underneath
        for bx in (-3.2, -1.1, 1.1, 3.2):
            mk_box(f"Beam_{s}_{bx}", (bx, yc - 0.34, zc), (0.32, 0.36, seg_len + 0.08), mats['wood_dark'], root, rot=(-ang, 0, 0))
        # Snow wind-drifts along left & right edges of deck
        for sx in (-width_x * 0.43, width_x * 0.43):
            mk_box(f"DeckSnow_{s}_{sx}", (sx, yc + 0.16, zc), (0.95, 0.14, seg_len + 0.04), mats['snow'], root, rot=(-ang, 0, 0), bevel=0.04)

    # Heavy timber trestle piers & ice-breaker angled struts plunging into frozen river
    for pz in (-9.5, -3.2, 3.2, 9.5):
        py = deck_y(pz)
        # Cross cap beam
        mk_box(f"PierCap_{pz}", (0, py - 0.62, pz), (width_x + 1.0, 0.42, 0.48), mats['wood_dark'], root)
        for px in (-3.6, -1.2, 1.2, 3.6):
            mk_cyl(f"Pile_{pz}_{px}", (px, -2.6, pz), (px, py - 0.55, pz), 0.22, mats['pine_bark'], root, segs=8)
        # Angled ice-breaker nose pilings on upstream (-X) & downstream (+X) sides
        for side in (-1, 1):
            mk_cyl(f"IceBreak_{pz}_{side}", (side * (width_x * 0.5 + 1.45), -2.4, pz), (side * (width_x * 0.5 + 0.2), py - 0.55, pz), 0.20, mats['wood_dark'], root, segs=8)
        # X-bracing between outer piles
        mk_cyl(f"PierBraceA_{pz}", (-3.6, -1.6, pz), (3.6, py - 0.8, pz), 0.10, mats['wood_dark'], root, segs=6)
        mk_cyl(f"PierBraceB_{pz}", (3.6, -1.6, pz), (-3.6, py - 0.8, pz), 0.10, mats['wood_dark'], root, segs=6)

    # Cross-braced wooden guardrails + end bollards with snow caps
    rail_posts = 9
    for side in (-1, 1):
        rx = side * (width_x * 0.5 - 0.22)
        prev = None
        for i in range(rail_posts):
            pz = -span_z * 0.5 + (i / (rail_posts - 1)) * span_z
            py = deck_y(pz)
            is_end = (i == 0 or i == rail_posts - 1)
            r_post = 0.22 if is_end else 0.14
            h_post = 1.65 if is_end else 1.22
            mk_cyl(f"RPost_{side}_{i}", (rx, py - 0.15, pz), (rx, py + h_post, pz), r_post, mats['wood_dark'], root, segs=8)
            if is_end:
                mk_box(f"BollardSnow_{side}_{i}", (rx, py + h_post + 0.08, pz), (0.48, 0.14, 0.48), mats['snow'], root, bevel=0.04)
            if prev is not None:
                pz0, py0 = prev
                # Top handrail & mid rail
                mk_cyl(f"TopRail_{side}_{i}", (rx, py0 + 1.12, pz0), (rx, py + 1.12, pz), 0.10, mats['wood'], root, segs=7)
                mk_cyl(f"MidRail_{side}_{i}", (rx, py0 + 0.58, pz0), (rx, py + 0.58, pz), 0.075, mats['wood'], root, segs=6)
                # Diagonal rail X-brace
                mk_cyl(f"RailX_{side}_{i}", (rx, py0 + 0.18, pz0), (rx, py + 1.05, pz), 0.06, mats['wood_dark'], root, segs=6)
            prev = (pz, py)

    export_glb(root, "timber_bridge.glb")


# ==============================================================================
# 2. BLACK-WIND RIDGE FORESTRY WATCHTOWER (黑风岭护林瞭望塔含雪崖基座)
# ==============================================================================
def build_watchtower():
    clear_scene()
    mats = get_mats()
    root = mk_root("Watchtower")

    # Sculpted snowy granite crag mound underneath tower (matching mountain-hunting-gpt.png!)
    mk_sculpted_rock("CragMain", (0, 1.4, 0), (5.8, 3.4, 5.4), mats['granite'], root, seed=21, subdiv=2, snow_cap=True, snow_mat=mats['snow'])
    mk_sculpted_rock("CragLeft", (-3.8, 0.7, 1.8), (3.4, 2.2, 3.0), mats['granite'], root, seed=22, subdiv=2, snow_cap=True, snow_mat=mats['snow'])
    mk_sculpted_rock("CragRight", (3.6, 0.8, -1.6), (3.2, 2.3, 3.1), mats['granite'], root, seed=23, subdiv=2, snow_cap=True, snow_mat=mats['snow'])

    # Battered 4-leg timber trestle tower rising from crag top (y=3.2 to y=12.4)
    base_y = 2.6
    deck_y = 11.4
    b_half = 2.55
    t_half = 1.65
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for idx, (cx, cz) in enumerate(corners):
        mk_cyl(f"TowerLeg_{idx}", (cx * b_half, base_y, cz * b_half), (cx * t_half, deck_y + 0.2, cz * t_half), 0.20, mats['pine_bark'], root, r2=0.15, segs=9)

    # 3 tiers of horizontal girts & diagonal X-braces
    tiers = 3
    for ti in range(tiers):
        f0 = ti / tiers
        f1 = (ti + 1) / tiers
        y0 = base_y + (deck_y - base_y) * f0
        y1 = base_y + (deck_y - base_y) * f1
        h0 = b_half + (t_half - b_half) * f0
        h1 = b_half + (t_half - b_half) * f1
        for side in range(4):
            c0 = corners[side]
            c1 = corners[(side + 1) % 4]
            p00 = (c0[0] * h0, y0, c0[1] * h0)
            p10 = (c1[0] * h0, y0, c1[1] * h0)
            p01 = (c0[0] * h1, y1, c0[1] * h1)
            p11 = (c1[0] * h1, y1, c1[1] * h1)
            mk_cyl(f"Girt_{ti}_{side}", p01, p11, 0.10, mats['wood_dark'], root, segs=7)
            mk_cyl(f"BraceA_{ti}_{side}", p00, p11, 0.08, mats['wood'], root, segs=6)
            mk_cyl(f"BraceB_{ti}_{side}", p10, p01, 0.08, mats['wood'], root, segs=6)

    # Climbing ladder on front (+Z) face
    for lx in (-0.36, 0.36):
        mk_cyl(f"LadderRail_{lx}", (lx, base_y + 0.4, b_half + 0.2), (lx, deck_y + 0.2, t_half + 0.2), 0.055, mats['wood'], root, segs=6)
    for r in range(16):
        f = (r + 0.5) / 16.0
        ry = base_y + 0.5 + (deck_y - base_y - 0.5) * f
        rz = b_half + 0.2 + (t_half - b_half) * f
        mk_cyl(f"Rung_{r}", (-0.36, ry, rz), (0.36, ry, rz), 0.032, mats['wood_dark'], root, segs=6)

    # Observation catwalk deck & wrap-around railings
    mk_box("WatchDeck", (0, deck_y + 0.18, 0), (5.2, 0.34, 5.2), mats['wood'], root)
    for side in range(4):
        c0 = corners[side]
        c1 = corners[(side + 1) % 4]
        r = 2.48
        mk_cyl(f"DeckRail_{side}", (c0[0] * r, deck_y + 1.25, c0[1] * r), (c1[0] * r, deck_y + 1.25, c1[1] * r), 0.07, mats['wood_dark'], root, segs=6)
        mk_cyl(f"DeckPost_{side}", (c0[0] * r, deck_y + 0.2, c0[1] * r), (c0[0] * r, deck_y + 1.32, c0[1] * r), 0.09, mats['wood_dark'], root, segs=6)

    # Lookout Cabin with 360° warm glowing windows
    cab_y = deck_y + 0.35
    mk_box("CabinLower", (0, cab_y + 0.65, 0), (3.5, 1.3, 3.5), mats['wood'], root)
    mk_box("CabinGlass", (0, cab_y + 1.85, 0), (3.35, 1.12, 3.35), mats['window'], root)
    mk_box("CabinUpper", (0, cab_y + 2.55, 0), (3.6, 0.32, 3.6), mats['wood_dark'], root)
    for cx, cz in corners:
        mk_box(f"CabCorner_{cx}_{cz}", (cx * 1.72, cab_y + 1.45, cz * 1.72), (0.20, 2.7, 0.20), mats['wood_dark'], root)

    # Pyramidal hipped snow-capped roof + tall forestry mast
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=3.55, radius2=0.14, depth=2.15, location=P((0, cab_y + 3.75, 0)))
    roof = bpy.context.active_object
    roof.name = "TowerRoof"
    roof.rotation_euler = Euler((0, 0, math.pi / 4), 'XYZ')
    add_box_uv(roof, 1.8)
    roof.data.materials.append(mats['wood_dark'])
    link_parent(roof, root)

    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=3.35, radius2=0.18, depth=1.95, location=P((0, cab_y + 3.92, 0)))
    rsnow = bpy.context.active_object
    rsnow.name = "TowerRoofSnow"
    rsnow.rotation_euler = Euler((0, 0, math.pi / 4), 'XYZ')
    rsnow.data.materials.append(mats['snow'])
    link_parent(rsnow, root)

    # Tall lightning rod / forestry radio antenna mast
    mk_cyl("RadioMast", (0, cab_y + 4.7, 0), (0, cab_y + 9.4, 0), 0.06, mats['iron'], root, r2=0.02, segs=7)
    mk_cyl("MastCross", (-0.85, cab_y + 7.8, 0), (0.85, cab_y + 7.8, 0), 0.03, mats['iron'], root, segs=6)

    export_glb(root, "watchtower.glb")


# ==============================================================================
# 3. ANCIENT GNARLED CENTURY PINE (百年古松 · 老参谷秘坳标志巨树)
# ==============================================================================
def build_ancient_pine():
    clear_scene()
    mats = get_mats()
    root = mk_root("AncientPine")

    # Mossy snow-dusted boulder outcrop base
    mk_sculpted_rock("PineBaseRock1", (0, 0.9, 0), (4.2, 2.2, 3.8), mats['granite'], root, seed=31, subdiv=2, snow_cap=True, snow_mat=mats['snow'])
    mk_sculpted_rock("PineBaseRock2", (-3.2, 0.4, 2.1), (2.5, 1.5, 2.2), mats['granite'], root, seed=32, subdiv=2, snow_cap=True, snow_mat=mats['snow'])
    mk_sculpted_rock("PineBaseRock3", (3.0, 0.5, -1.8), (2.4, 1.6, 2.3), mats['granite'], root, seed=33, subdiv=2, snow_cap=True, snow_mat=mats['snow'])

    # Exposed gnarled buttress roots gripping the rocks
    for i in range(6):
        ang = (i / 6.0) * math.tau + 0.3
        mk_cyl(f"Root_{i}", (math.cos(ang) * 0.7, 2.4, math.sin(ang) * 0.7), (math.cos(ang) * 3.1, 0.4, math.sin(ang) * 3.1), 0.34, mats['ancient_bark'], root, r2=0.16, segs=8)

    # Sweeping, twisted multi-segment ancient trunk
    trunk_pts = [
        (0.0, 1.6, 0.0, 1.05),
        (0.4, 4.2, 0.2, 0.88),
        (1.1, 6.8, -0.3, 0.74),
        (0.3, 9.6, -0.6, 0.62),
        (-0.8, 12.2, -0.2, 0.48),
        (-1.2, 14.5, 0.2, 0.30),
    ]
    for i in range(len(trunk_pts) - 1):
        x0, y0, z0, r0 = trunk_pts[i]
        x1, y1, z1, r1 = trunk_pts[i + 1]
        mk_cyl(f"ATrunk_{i}", (x0, y0, z0), (x1, y1, z1), r0, mats['ancient_bark'], root, r2=r1, segs=12)

    # Dramatic spreading ancient boughs & layered snow-dusted pine pads (like mountain-hunting-gpt.png!)
    limbs = [
        # (start_pt, mid_pt, end_pt, r_start, pad_radii)
        ((0.9, 6.5, -0.2), (-2.4, 7.6, 1.6), (-6.2, 7.2, 2.4), 0.36, (3.4, 1.15, 2.9)),
        ((0.8, 7.4, -0.3), (3.6, 8.6, 1.2), (6.8, 8.2, 1.8), 0.34, (3.6, 1.20, 3.0)),
        ((0.3, 9.4, -0.5), (-3.2, 10.8, -2.1), (-6.6, 10.6, -3.2), 0.32, (3.7, 1.25, 3.1)),
        ((0.1, 10.2, -0.5), (3.4, 11.4, -2.0), (6.4, 11.2, -2.8), 0.30, (3.5, 1.15, 2.8)),
        ((-0.6, 11.8, -0.3), (-3.4, 13.0, 2.2), (-5.4, 13.2, 3.6), 0.26, (3.2, 1.15, 2.9)),
        ((-0.8, 12.4, -0.2), (2.6, 13.8, 1.6), (5.0, 14.0, 2.2), 0.26, (3.3, 1.10, 2.8)),
        ((-1.1, 13.8, 0.1), (-2.2, 15.2, -1.6), (-3.4, 15.5, -2.6), 0.22, (3.0, 1.10, 2.7)),
        ((-1.2, 14.5, 0.2), (0.6, 15.8, 0.3), (1.4, 16.2, 0.2), 0.22, (4.2, 1.35, 3.8)),
    ]
    for idx, (s, m, e, r0, prad) in enumerate(limbs):
        mk_cyl(f"ALimbA_{idx}", s, m, r0, mats['ancient_bark'], root, r2=r0 * 0.65, segs=9)
        mk_cyl(f"ALimbB_{idx}", m, e, r0 * 0.65, mats['ancient_bark'], root, r2=r0 * 0.32, segs=8)
        mk_foliage_pad(f"APadEnd_{idx}", (e[0], e[1] + 0.45, e[2]), prad, mats['ancient_needles'], root, seed=40 + idx, snow_mat=mats['snow'])
        # Secondary mid-limb cluster for fuller windswept canopy
        mk_foliage_pad(f"APadMid_{idx}", (m[0], m[1] + 0.75, m[2]), (prad[0] * 0.72, prad[1] * 0.82, prad[2] * 0.72), mats['ancient_needles'], root, seed=70 + idx, snow_mat=mats['snow'])

    export_glb(root, "ancient_pine.glb")


# ==============================================================================
# 4. REALISTIC SNOW-LADEN NORTHEAST RED PINE (写实雪覆红松)
# ==============================================================================
def build_pine_tree():
    clear_scene()
    mats = get_mats()
    root = mk_root("PineTree")

    # Slight organic bend in trunk
    tpts = [(0, 0, 0, 0.34), (0.06, 3.0, 0.04, 0.26), (-0.04, 6.2, -0.05, 0.18), (0.02, 9.4, 0.03, 0.10), (0.0, 11.4, 0.0, 0.04)]
    for i in range(len(tpts) - 1):
        a, b = tpts[i], tpts[i + 1]
        mk_cyl(f"PTrunk_{i}", a[:3], b[:3], a[3], mats['pine_bark'], root, r2=b[3], segs=9)

    # 5 layered irregular tiers of organic drooping bough pads + snow pillows
    tiers = [
        (3.4, 2.75, 1.05, 5),
        (5.2, 2.35, 0.98, 5),
        (6.9, 1.92, 0.90, 4),
        (8.5, 1.45, 0.82, 4),
        (10.0, 1.02, 0.72, 3),
    ]
    seed_i = 1
    for ty, spread, h_pad, count in tiers:
        for k in range(count):
            ang = (k / count) * math.tau + ty * 0.75
            dist = spread * 0.44
            bx = math.cos(ang) * dist
            bz = math.sin(ang) * dist
            # Visible supporting bough stub
            mk_cyl(f"PBough_{seed_i}", (0, ty + 0.15, 0), (bx * 1.1, ty - 0.18, bz * 1.1), 0.075, mats['pine_bark'], root, r2=0.03, segs=6)
            mk_foliage_pad(f"PPad_{seed_i}", (bx, ty, bz), (spread * 0.62, h_pad, spread * 0.56), mats['needles'], root, seed=seed_i * 11, snow_mat=mats['snow'], snow_scale=0.84)
            seed_i += 1
    # Spire crown tip
    mk_foliage_pad("PCrown", (0, 11.25, 0), (0.85, 0.95, 0.85), mats['needles'], root, seed=99, snow_mat=mats['snow'], snow_scale=0.82)

    export_glb(root, "pine_tree.glb")


# ==============================================================================
# 5. REALISTIC NORTHEAST WHITE BIRCH TREE (写实东北白桦树)
# ==============================================================================
def build_birch_tree():
    clear_scene()
    mats = get_mats()
    root = mk_root("BirchTree")

    # Twin-stem or slender graceful white birch trunk with realistic slight bend
    main_pts = [
        (0.0, 0.0, 0.0, 0.24),
        (0.14, 2.6, 0.08, 0.19),
        (0.05, 5.2, -0.06, 0.14),
        (-0.12, 7.6, -0.10, 0.09),
        (-0.22, 9.8, -0.04, 0.04),
    ]
    for i in range(len(main_pts) - 1):
        a, b = main_pts[i], main_pts[i + 1]
        mk_cyl(f"BTrunk_{i}", a[:3], b[:3], a[3], mats['birch_bark'], root, r2=b[3], segs=10)

    # Secondary leaning birch companion stem (classic Northeast birch clump!)
    sec_pts = [
        (0.32, 0.0, -0.22, 0.17),
        (0.68, 2.4, -0.45, 0.13),
        (0.95, 4.9, -0.58, 0.09),
        (1.12, 7.2, -0.62, 0.04),
    ]
    for i in range(len(sec_pts) - 1):
        a, b = sec_pts[i], sec_pts[i + 1]
        mk_cyl(f"BSec_{i}", a[:3], b[:3], a[3], mats['birch_bark'], root, r2=b[3], segs=9)

    # Graceful ascending forked winter branches & delicate frosted winter birch twigs (airy silhouette!)
    branches = [
        ((0.08, 4.4, 0.0), (-1.4, 6.6, 0.8), (-2.1, 8.2, 1.3)),
        ((0.05, 5.1, -0.05), (1.2, 7.3, 1.0), (1.9, 8.9, 1.5)),
        ((-0.02, 6.0, -0.08), (-1.3, 8.4, -1.1), (-1.9, 10.0, -1.6)),
        ((-0.10, 7.0, -0.10), (1.1, 9.2, -0.9), (1.6, 10.8, -1.3)),
        ((-0.16, 8.2, -0.07), (-0.8, 10.4, 0.7), (-1.1, 11.7, 1.0)),
        ((0.92, 4.8, -0.56), (2.0, 7.0, -1.1), (2.6, 8.4, -1.4)),
        ((1.05, 6.2, -0.60), (0.4, 8.4, -1.4), (0.1, 9.6, -1.8)),
    ]
    for idx, (s, m, e) in enumerate(branches):
        mk_cyl(f"BLimbA_{idx}", s, m, 0.052, mats['birch_bark'], root, r2=0.028, segs=7)
        mk_cyl(f"BLimbB_{idx}", m, e, 0.028, mats['birch_twig'], root, r2=0.012, segs=6)
        # Fine sub-twigs fanning upward like real winter Northeast birches
        for tw in (-1, 1):
            mk_cyl(
                f"BTwig_{idx}_{tw}",
                m,
                (m[0] + (e[0] - m[0]) * 0.9 + tw * 0.62, e[1] + 0.55, m[2] + (e[2] - m[2]) * 0.9 - tw * 0.48),
                0.019,
                mats['birch_twig'],
                root,
                r2=0.007,
                segs=5,
            )
            mk_cyl(
                f"BSubTwig_{idx}_{tw}",
                e,
                (e[0] + tw * 0.45, e[1] + 0.85, e[2] + tw * 0.32),
                0.013,
                mats['birch_frost'],
                root,
                r2=0.005,
                segs=5,
            )
        # Subtle delicate frosted twig tuft (compact & light, never blobby!)
        mk_foliage_pad(
            f"BCrown_{idx}",
            (e[0], e[1] + 0.25, e[2]),
            (0.68, 0.42, 0.62),
            mats['birch_frost'],
            root,
            seed=200 + idx,
            snow_mat=mats['snow'],
            snow_scale=0.58,
        )

    export_glb(root, "birch_tree.glb")


# ==============================================================================
# 6. SNOWY GRANITE MOUNTAIN CRAG CLUSTER (花岗岩雪崖巨石群)
# ==============================================================================
def build_mountain_crag():
    clear_scene()
    mats = get_mats()
    root = mk_root("MountainCrag")

    mk_sculpted_rock("CragA", (0, 0.85, 0), (2.6, 1.75, 2.2), mats['granite'], root, seed=61, subdiv=2, snow_cap=True, snow_mat=mats['snow'])
    mk_sculpted_rock("CragB", (-1.9, 0.45, 1.1), (1.55, 1.15, 1.45), mats['granite'], root, seed=62, subdiv=2, snow_cap=True, snow_mat=mats['snow'])
    mk_sculpted_rock("CragC", (1.8, 0.55, -0.9), (1.45, 1.25, 1.6), mats['granite'], root, seed=63, subdiv=2, snow_cap=True, snow_mat=mats['snow'])

    export_glb(root, "mountain_crag.glb")


# ==============================================================================
# 7. SCULPTED GREAT KHINGAN / CHANGBAI ALPINE MOUNTAIN RANGE BACKDROP
# ==============================================================================
def build_mountain_backdrop():
    clear_scene()
    mats = get_mats()
    root = mk_root("MountainBackdrop")

    # Build a dramatic continuous sculpted alpine ridge ring wrapping around the 560m map!
    # Radius ~290m inner skirt -> ~345m jagged crest -> ~410m outer skirt
    # Northern arc (z < 0, angle around -pi/2) towers 85m-148m tall matching mountain-hunting-gpt.png!
    bm = bmesh.new()
    n_ang = 96
    rings = [
        (268.0, -4.0),   # Inner foot blending cleanly below terrain edge
        (296.0, 0.32),   # Lower alpine slope
        (326.0, 0.72),   # Mid granite crag flank
        (352.0, 1.00),   # Main jagged mountain ridge crest!
        (388.0, 0.52),   # Back slope
        (428.0, -10.0),  # Outer base
    ]

    ring_verts = []
    for r_idx, (rad, h_frac) in enumerate(rings):
        rv = []
        for a_idx in range(n_ang):
            ang = (a_idx / n_ang) * math.tau
            # Game X = cos(ang)*rad, Game Z = sin(ang)*rad
            gx = math.cos(ang) * rad
            gz = math.sin(ang) * rad
            # North (sin(ang) = -1) is towering rocky alpine peaks; South (sin(ang) = +1) is gentler rolling hills
            northness = max(0.0, -math.sin(ang))
            peak_profile = (
                48.0
                + northness * 78.0
                + math.sin(ang * 5.0 + 0.6) * 22.0
                + math.cos(ang * 11.0 - 1.2) * 16.0
                + abs(math.sin(ang * 19.0 + 0.4)) * 18.0
                + math.sin(ang * 31.0) * 7.5
            )
            if r_idx == 0 or r_idx == len(rings) - 1:
                gy = h_frac
            else:
                # Add ridged couloir undulation across slopes
                ridge_n = math.sin(ang * 23.0 + r_idx * 1.4) * 6.0 * h_frac
                gy = max(2.0, peak_profile * h_frac + ridge_n)
            # Subtle radial crag jaggedness
            r_j = rad + math.sin(ang * 17.0 + r_idx * 2.1) * 7.5
            rv.append(bm.verts.new(P((math.cos(ang) * r_j, gy, math.sin(ang) * r_j))))
        ring_verts.append(rv)

    for r_idx in range(len(rings) - 1):
        for a_idx in range(n_ang):
            na = (a_idx + 1) % n_ang
            bm.faces.new((ring_verts[r_idx][a_idx], ring_verts[r_idx][na], ring_verts[r_idx + 1][na], ring_verts[r_idx + 1][a_idx]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("AlpineRingMesh")
    bm.to_mesh(me)
    bm.free()

    # UV map based on angle (u) and normalized elevation (v) so alpine snow-on-peak texture maps naturally!
    uv_layer = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            ang = math.atan2(-co.y, co.x)
            u = (ang / math.tau) * 18.0
            v = max(0.0, min(1.0, (co.z + 6.0) / 130.0))
            uv_layer.data[li].uv = (u, v)

    o = bpy.data.objects.new("AlpineMountainRing", me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(mats['mountain'])
    link_parent(o, root)

    export_glb(root, "mountain_backdrop.glb")


if __name__ == "__main__":
    build_timber_bridge()
    build_watchtower()
    build_ancient_pine()
    build_pine_tree()
    build_birch_tree()
    build_mountain_crag()
    build_mountain_backdrop()
    print("=== ALL 7 MOUNTAIN & NATURE GLBs BUILT SUCCESSFULLY ===")
