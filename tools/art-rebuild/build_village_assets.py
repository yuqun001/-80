"""Blender 5.3 Village Architecture & Props Builder for Linhai 1983.
Modeled faithfully from art/map-design/kaoshan-village-gpt.png.
Game coordinate convention in helpers: (X right, Y up, Z forward/front).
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

random.seed(198301)

# --- Coordinate helper: game (x, y, z) -> Blender (x, -z, y) so glTF Y-up matches game coords ---
def P(p):
    return Vector((float(p[0]), -float(p[2]), float(p[1])))


def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for datablock in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.armatures, bpy.data.actions, bpy.data.cameras, bpy.data.lights):
        for item in list(datablock):
            if item.users == 0:
                datablock.remove(item)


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
        if rgb_or_gray.shape[2] == 4:
            rgba[:, :, 3] = rgb_or_gray[:, :, 3]
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(TEX_DIR / f"{name}.png")
    img.file_format = 'PNG'
    img.save()
    img.pack()
    return img


def make_pbr_mat(name, kind, base_rgb, rough=0.82, metal=0.0, size=256):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    rng = np.random.default_rng(abs(hash(name)) % (2**32))
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size
    v = yy / size
    fine = rng.random((size, size)).astype(np.float32)
    cloud = np.zeros((size, size), dtype=np.float32)
    for freq, amp in [(2, 0.38), (5, 0.24), (11, 0.14), (23, 0.08)]:
        p1 = rng.random() * 6.283
        p2 = rng.random() * 6.283
        cloud += amp * np.sin(u * freq * 6.283 + p1) * np.cos(v * (freq + 1) * 6.283 + p2)

    detail = (fine - 0.5) * 0.08 + cloud * 0.12
    height = np.full((size, size), 0.5, dtype=np.float32) + detail
    rgb = np.broadcast_to(np.array(base_rgb, dtype=np.float32), (size, size, 3)).copy()

    if kind == 'brick':
        rows, cols = 14, 7
        row = np.floor(v * rows)
        bx = (u * cols + 0.5 * (row % 2)) % 1.0
        by = (v * rows) % 1.0
        mortar = (bx < 0.055) | (bx > 0.965) | (by < 0.075) | (by > 0.935)
        bvar = np.sin(np.floor(u * cols + 0.5 * (row % 2)) * 83.1 + row * 67.3) * 0.11
        rgb *= (1.0 + bvar[:, :, None] + cloud[:, :, None] * 0.14)
        rgb[mortar] = np.array([0.52, 0.49, 0.44], dtype=np.float32)
        height = np.where(mortar, 0.22, 0.68 + detail)
    elif kind == 'adobe':
        straw = (np.sin(u * 120 + v * 65 + cloud * 8) > 0.94).astype(np.float32)
        rgb *= (1.0 + cloud[:, :, None] * 0.16 + (fine - 0.5)[:, :, None] * 0.09)
        rgb += straw[:, :, None] * np.array([0.10, 0.08, 0.03], dtype=np.float32)
        cracks = (np.abs(np.sin(u * 17 + cloud * 5) * np.cos(v * 19 - cloud * 4)) < 0.025)
        rgb[cracks] *= 0.72
        height = 0.55 + cloud * 0.18 + (fine - 0.5) * 0.08
    elif kind == 'tile':
        rib = 0.5 + 0.5 * np.cos(u * 6.283 * 12)
        lap = ((v * 14) % 1.0)
        step = (lap < 0.14).astype(np.float32)
        rgb *= (0.86 + rib[:, :, None] * 0.22 - step[:, :, None] * 0.16 + cloud[:, :, None] * 0.15)
        # Subtle frost dust on tiles
        frost = np.clip(cloud * 0.65 + (fine - 0.3) * 0.35, 0.0, 1.0)
        rgb = rgb * (1.0 - frost[:, :, None] * 0.28) + np.array([0.85, 0.89, 0.94]) * (frost[:, :, None] * 0.28)
        height = 0.42 + rib * 0.34 - step * 0.18
    elif kind == 'wood':
        grain = np.sin(v * 260 + np.sin(u * 16) * 5.0 + cloud * 4.0)
        planks = ((u * 6) % 1.0) < 0.045
        rgb *= (1.0 + grain[:, :, None] * 0.09 + cloud[:, :, None] * 0.14)
        rgb[planks] *= 0.48
        height = np.where(planks, 0.2, 0.55 + grain * 0.15 + detail * 0.5)
    elif kind == 'log':
        bark = np.sin(u * 180 + cloud * 12) * 0.12 + np.sin(v * 28 + cloud * 5) * 0.08
        rgb *= (1.0 + bark[:, :, None] + (fine - 0.5)[:, :, None] * 0.12)
        height = 0.5 + bark * 0.8 + detail
    elif kind == 'stone':
        row = np.floor(v * 5)
        bx = (u * 4 + 0.45 * (row % 2)) % 1.0
        by = (v * 5) % 1.0
        mortar = (bx < 0.04) | (by < 0.05)
        svar = np.sin(np.floor(u * 4 + 0.45 * (row % 2)) * 51.2 + row * 39.7) * 0.14
        rgb *= (1.0 + svar[:, :, None] + cloud[:, :, None] * 0.22)
        rgb[mortar] *= 0.42
        height = np.where(mortar, 0.18, 0.65 + cloud * 0.22)
    elif kind == 'snow':
        rgb *= (1.0 + cloud[:, :, None] * 0.04 + (fine - 0.5)[:, :, None] * 0.025)
        height = 0.5 + cloud * 0.12 + (fine - 0.5) * 0.04
    elif kind == 'thatch':
        stalks = np.sin(u * 320 + cloud * 9) * 0.15 + np.sin(v * 65) * 0.08
        rgb *= (1.0 + stalks[:, :, None] + (fine - 0.5)[:, :, None] * 0.14)
        height = 0.5 + stalks * 0.6
    elif kind == 'iron':
        rust = np.clip(cloud * 0.9 + (fine - 0.4) * 0.35, 0.0, 1.0) ** 2
        rgb = rgb * (1.0 - rust[:, :, None] * 0.45) + np.array([0.36, 0.18, 0.10]) * (rust[:, :, None] * 0.45)
        height = 0.5 + detail * 0.5

    rgb = np.clip(rgb, 0.0, 1.0)
    albedo_img = make_image(f"{name}_col", rgb, True)
    dy, dx = np.gradient(height)
    norm = np.stack([-dx * 8.0, -dy * 8.0, np.ones_like(dx)], axis=-1)
    norm /= np.linalg.norm(norm, axis=-1, keepdims=True)
    norm_img = make_image(f"{name}_nrm", norm * 0.5 + 0.5, False)
    rough_arr = np.clip(rough + detail * 0.45, 0.15, 0.98)
    rough_img = make_image(f"{name}_rgh", rough_arr, False)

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
    nrm_node.inputs['Strength'].default_value = 0.55
    links.new(t_nrm.outputs['Color'], nrm_node.inputs['Color'])
    links.new(nrm_node.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


def make_simple_mat(name, rgb, rough=0.7, metal=0.0, emission=0.0, emissive_rgb=None):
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
        ec = emissive_rgb if emissive_rgb else rgb
        bsdf.inputs['Emission Color'].default_value = (*ec, 1.0)
        bsdf.inputs['Emission Strength'].default_value = emission
    return mat


def make_coop_sign_mat():
    """Create crisp painted 1983 '供 销 社' weathered white-board red-letter signboard texture."""
    name = "Mat_Coop_Signboard"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    w, h = 512, 160
    img_arr = None
    try:
        from PIL import Image, ImageDraw, ImageFont
        im = Image.new("RGBA", (w, h), (226, 218, 200, 255))
        draw = ImageDraw.Draw(im)
        # Subtle wood frame border
        draw.rectangle([4, 4, w - 5, h - 5], outline=(145, 58, 42, 255), width=6)
        draw.rectangle([13, 13, w - 14, h - 14], outline=(185, 168, 140, 255), width=2)
        font = None
        for fp in [
            r"C:\Windows\Fonts\simhei.ttf",
            r"C:\Windows\Fonts\msyhbd.ttc",
            r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\simsun.ttc",
        ]:
            if os.path.exists(fp):
                font = ImageFont.truetype(fp, 92)
                break
        if font is None:
            font = ImageFont.load_default()
        text = "供 销 社"
        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        tx = (w - tw) // 2 - bbox[0]
        ty = (h - th) // 2 - bbox[1] - 4
        # Slight vintage shadow + vermilion red paint
        draw.text((tx + 2, ty + 2), text, fill=(105, 28, 20, 180), font=font)
        draw.text((tx, ty), text, fill=(182, 34, 24, 255), font=font)
        # Subtle weathering noise
        arr = np.asarray(im, dtype=np.float32) / 255.0
        rng = np.random.default_rng(1983)
        arr[:, :, :3] = np.clip(arr[:, :, :3] * (0.94 + rng.random((h, w, 1)) * 0.10), 0, 1)
        # Flip vertically for Blender UV origin at bottom-left
        img_arr = arr[::-1, :, :]
    except Exception as e:
        print("PIL unavailable for sign, using fallback:", e)
        img_arr = np.full((h, w, 4), [0.85, 0.82, 0.75, 1.0], dtype=np.float32)
        img_arr[12:h-12, 24:w-24, :3] = [0.72, 0.16, 0.12]

    tex_img = make_image("coop_sign_tex", img_arr, True)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = get_bsdf(mat)
    bsdf.inputs['Roughness'].default_value = 0.72
    t_node = mat.node_tree.nodes.new('ShaderNodeTexImage')
    t_node.image = tex_img
    mat.node_tree.links.new(t_node.outputs['Color'], bsdf.inputs['Base Color'])
    return mat


def make_window_mat():
    name = "Mat_WarmWindow"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    n = 128
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    rgb = np.zeros((n, n, 3), dtype=np.float32)
    # Warm kerosene lamp interior gradient
    glow = 1.0 - np.hypot(xx - 0.5, yy - 0.42) * 0.9
    glow = np.clip(glow, 0.25, 1.0)
    rgb[:, :, 0] = 0.96 * glow
    rgb[:, :, 1] = 0.66 * glow
    rgb[:, :, 2] = 0.30 * glow
    # Frosted corner edges
    frost = np.clip((np.maximum(np.abs(xx - 0.5), np.abs(yy - 0.5)) - 0.32) * 4.5, 0.0, 0.65)
    rgb = rgb * (1.0 - frost[:, :, None]) + np.array([0.82, 0.88, 0.95]) * frost[:, :, None]
    # Dark wood muntin grid
    bar = (np.abs(xx - 0.5) < 0.035) | (np.abs(yy - 0.5) < 0.035) | (np.abs(xx - 0.25) < 0.022) | (np.abs(xx - 0.75) < 0.022)
    rgb[bar] = np.array([0.16, 0.11, 0.08])

    img = make_image("warm_window_tex", rgb, True)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = get_bsdf(mat)
    bsdf.inputs['Roughness'].default_value = 0.22
    bsdf.inputs['Emission Strength'].default_value = 0.85
    t_node = mat.node_tree.nodes.new('ShaderNodeTexImage')
    t_node.image = img
    mat.node_tree.links.new(t_node.outputs['Color'], bsdf.inputs['Base Color'])
    mat.node_tree.links.new(t_node.outputs['Color'], bsdf.inputs['Emission Color'])
    return mat


def get_mats():
    return {
        'adobe': make_pbr_mat('Mat_Adobe', 'adobe', (0.66, 0.53, 0.36), rough=0.92),
        'brick': make_pbr_mat('Mat_RedBrick', 'brick', (0.52, 0.23, 0.16), rough=0.86),
        'brick_dark': make_pbr_mat('Mat_DarkBrick', 'brick', (0.42, 0.19, 0.14), rough=0.88),
        'stone': make_pbr_mat('Mat_StonePlinth', 'stone', (0.38, 0.37, 0.36), rough=0.90),
        'tile': make_pbr_mat('Mat_ClayTile', 'tile', (0.28, 0.30, 0.33), rough=0.78),
        'wood': make_pbr_mat('Mat_WeatheredWood', 'wood', (0.38, 0.27, 0.17), rough=0.84),
        'wood_dark': make_pbr_mat('Mat_DarkTimber', 'wood', (0.22, 0.15, 0.10), rough=0.86),
        'log': make_pbr_mat('Mat_PineLog', 'log', (0.34, 0.22, 0.13), rough=0.88),
        'log_cut': make_simple_mat('Mat_LogCut', (0.68, 0.52, 0.32), rough=0.84),
        'snow': make_pbr_mat('Mat_SnowRoof', 'snow', (0.91, 0.94, 0.98), rough=0.72),
        'thatch': make_pbr_mat('Mat_ThatchHay', 'thatch', (0.64, 0.52, 0.30), rough=0.94),
        'iron': make_pbr_mat('Mat_BlackIron', 'iron', (0.14, 0.15, 0.16), rough=0.52, metal=0.78),
        'boxcar_red': make_pbr_mat('Mat_BoxcarWood', 'wood', (0.42, 0.18, 0.14), rough=0.82),
        'brass': make_simple_mat('Mat_Brass', (0.76, 0.58, 0.22), rough=0.32, metal=0.88),
        'red_banner': make_simple_mat('Mat_RedBanner', (0.76, 0.12, 0.09), rough=0.82),
        'gold_corn': make_simple_mat('Mat_CornGold', (0.86, 0.64, 0.16), rough=0.78),
        'chili': make_simple_mat('Mat_ChiliRed', (0.72, 0.11, 0.08), rough=0.70),
        'icicle': make_simple_mat('Mat_Icicle', (0.78, 0.90, 0.97), rough=0.12, metal=0.05),
        'window': make_window_mat(),
        'coop_sign': make_coop_sign_mat(),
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
        # Convert game Euler (rx, ry, rz) -> Blender (rx, -rz, ry)
        o.rotation_euler = Euler((rot[0], -rot[2], rot[1]), 'XYZ')
    add_box_uv(o, uv_scale)
    o.data.materials.append(mat)
    if bevel > 0:
        mod = o.modifiers.new("Bevel", 'BEVEL')
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return link_parent(o, parent)


def mk_cyl(name, a, b, r1, mat, parent=None, r2=None, segs=12):
    va, vb = P(a), P(b)
    v = vb - va
    length = v.length
    if length < 1e-4:
        return None
    bpy.ops.mesh.primitive_cone_add(
        vertices=segs, radius1=r1, radius2=r1 if r2 is None else r2, depth=length, location=(va + vb) * 0.5
    )
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    return link_parent(o, parent)


def mk_gable_wall(name, pos, width, height, depth, ridge_h, mat, parent=None, uv_scale=2.0):
    """Triangular prism gable spanning X=width, sitting at base y=pos[1], Z=depth."""
    hw, hd = width * 0.5, depth * 0.5
    verts = [
        P((-hw, 0, -hd)), P((-hw, 0, hd)), P((-hw, ridge_h, 0)),
        P((hw, 0, -hd)),  P((hw, 0, hd)),  P((hw, ridge_h, 0)),
    ]
    faces = [
        (0, 1, 2),
        (5, 4, 3),
        (0, 3, 4, 1),
        (1, 4, 5, 2),
        (2, 5, 3, 0),
    ]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.location = P(pos)
    add_box_uv(o, uv_scale)
    o.data.materials.append(mat)
    return link_parent(o, parent)


def mk_snow_drift_panel(name, pos, w, d, thickness, rot_x, mat, parent=None, seed=1):
    """Organic undulating snow blanket on a roof slope."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=10, y_segments=6, size=0.5)
    rng = random.Random(seed)
    for v in bm.verts:
        nx = v.co.x * 2.0  # -1..1
        ny = v.co.y * 2.0  # -1..1
        v.co.x = nx * (w * 0.5)
        v.co.y = ny * (d * 0.5)
        edge = max(0.0, 1.0 - max(abs(nx), abs(ny)) ** 4)
        wave = math.sin(nx * 5.2 + seed) * 0.04 + math.cos(ny * 4.1 - seed) * 0.03
        v.co.z = (thickness * (0.35 + 0.65 * edge) + wave + rng.uniform(-0.015, 0.015))
    # Extrude slightly downward so roof blanket has solid rim
    ret = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    ext_verts = [g for g in ret['geom'] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=ext_verts, vec=(0, 0, -thickness * 0.55))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.location = P(pos)
    o.rotation_euler = Euler((rot_x, 0, 0), 'XYZ')
    add_box_uv(o, 2.0)
    o.data.materials.append(mat)
    return link_parent(o, parent)


def add_pitched_roof(root, w, wall_top, d, ridge_h, mats, seed=10, overhang_x=0.65, overhang_z=0.72):
    slope_run = d * 0.5 + overhang_z
    slope_len = math.hypot(slope_run, ridge_h)
    slope_ang = math.atan2(ridge_h, slope_run)
    roof_w = w + overhang_x * 2.0

    for side in (-1, 1):
        # Main clay-tile roof deck
        cy = wall_top + ridge_h * 0.5 - 0.08
        cz = side * (slope_run * 0.5 - 0.05)
        mk_box(f"RoofDeck_{side}", (0, cy, cz), (roof_w, 0.18, slope_len), mats['tile'], root, rot=(side * slope_ang, 0, 0), uv_scale=1.8)
        # Sculpted organic snow drift resting flush on top of roof tiles
        snow_y = cy + 0.13 * math.cos(slope_ang)
        snow_z = cz + side * 0.13 * math.sin(slope_ang)
        mk_snow_drift_panel(f"RoofSnow_{side}", (0, snow_y, snow_z), roof_w - 0.14, slope_len * 0.90, 0.18, side * slope_ang, mats['snow'], root, seed=seed + side * 7)
        # Exposed wooden eaves rafters
        n_rafters = max(5, int(roof_w / 1.15))
        for i in range(n_rafters):
            rx = -roof_w * 0.46 + (i / max(1, n_rafters - 1)) * (roof_w * 0.92)
            mk_box(f"Rafter_{side}_{i}", (rx, wall_top - 0.12, side * (d * 0.5 + overhang_z * 0.42)), (0.11, 0.14, overhang_z * 0.9), mats['wood_dark'], root)

    # Ridge beam + snow cap
    mk_box("RoofRidge", (0, wall_top + ridge_h + 0.06, 0), (roof_w + 0.12, 0.24, 0.34), mats['tile'], root)
    mk_box("RoofRidgeSnow", (0, wall_top + ridge_h + 0.20, 0), (roof_w + 0.06, 0.16, 0.28), mats['snow'], root, bevel=0.05)

    # Front eave icicles
    eave_y = wall_top - 0.34
    eave_z = d * 0.5 + overhang_z - 0.08
    for i in range(11):
        ix = -roof_w * 0.44 + (i / 10.0) * (roof_w * 0.88)
        ilen = 0.22 + ((i * 29 + seed) % 7) * 0.05
        mk_cyl(f"Icicle_{i}", (ix, eave_y, eave_z), (ix, eave_y - ilen, eave_z), 0.038, mats['icicle'], root, r2=0.004, segs=6)


def add_chimney(root, pos, height, mats, name="Chimney"):
    cx, cy, cz = pos
    mk_box(f"{name}_Shaft", (cx, cy + height * 0.5, cz), (0.78, height, 0.78), mats['brick_dark'], root, uv_scale=1.2)
    mk_box(f"{name}_Crown", (cx, cy + height + 0.08, cz), (0.94, 0.18, 0.94), mats['brick'], root, uv_scale=1.2)
    mk_box(f"{name}_SnowRim", (cx, cy + height + 0.19, cz), (0.86, 0.08, 0.86), mats['snow'], root)


def add_window(root, cx, cy, cz, w, h, mats, face_z_sign=1, name="Win"):
    fz = cz + face_z_sign * 0.04
    mk_box(f"{name}_Frame", (cx, cy, fz), (w + 0.24, h + 0.24, 0.16), mats['wood_dark'], root, uv_scale=1.0)
    mk_box(f"{name}_Glass", (cx, cy, cz + face_z_sign * 0.135), (w, h, 0.05), mats['window'], root, uv_scale=max(w, h))
    # Fix UV to 0..1 on the glass front face so the warm muntin texture fits cleanly
    glass = bpy.data.objects.get(f"{name}_Glass")
    if glass:
        uv = glass.data.uv_layers.active
        for poly in glass.data.polygons:
            for li in poly.loop_indices:
                v = glass.data.vertices[glass.data.loops[li].vertex_index].co
                uv.data[li].uv = (v.x / w + 0.5, v.z / h + 0.5)
    # Stone / snow window sill
    mk_box(f"{name}_Sill", (cx, cy - h * 0.5 - 0.11, cz + face_z_sign * 0.16), (w + 0.36, 0.14, 0.32), mats['wood'], root)
    mk_box(f"{name}_SillSnow", (cx, cy - h * 0.5 - 0.02, cz + face_z_sign * 0.18), (w + 0.28, 0.09, 0.24), mats['snow'], root, bevel=0.03)


def add_woodpile(root, cx, cy, cz, rows, cols, length, mats, axis='X', name="Woodpile"):
    rng = random.Random(int(abs(cx * 31 + cz * 17)) + 5)
    r = 0.11
    for row in range(rows):
        n_c = cols - (row // 2)
        for c in range(n_c):
            off = (c - (n_c - 1) * 0.5) * (r * 2.05) + rng.uniform(-0.015, 0.015)
            ly = cy + r + row * (r * 1.78)
            if axis == 'X':
                a = (cx - length * 0.5, ly, cz + off)
                b = (cx + length * 0.5, ly, cz + off)
            else:
                a = (cx + off, ly, cz - length * 0.5)
                b = (cx + off, ly, cz + length * 0.5)
            mk_cyl(f"{name}_{row}_{c}", a, b, r * rng.uniform(0.88, 1.08), mats['log'], root, segs=7)


def add_picket_fence_run(root, p0, p1, mats, seed=1, name="Fence"):
    rng = random.Random(seed)
    x0, z0 = p0
    x1, z1 = p1
    dx, dz = x1 - x0, z1 - z0
    dist = math.hypot(dx, dz)
    if dist < 0.4:
        return
    ang = math.atan2(dx, dz)
    # Horizontal rails
    for ry in (0.42, 0.95):
        mk_box(f"{name}_Rail_{ry:.2f}", ((x0 + x1) * 0.5, ry, (z0 + z1) * 0.5), (0.07, 0.09, dist), mats['wood_dark'], root, rot=(0, ang, 0))
    # Rustic irregular wooden pickets
    count = max(3, int(dist / 0.30))
    for i in range(count + 1):
        t = i / count
        px = x0 + dx * t + rng.uniform(-0.02, 0.02)
        pz = z0 + dz * t + rng.uniform(-0.02, 0.02)
        ph = rng.uniform(1.12, 1.38)
        tilt = rng.uniform(-0.05, 0.05)
        mk_cyl(f"{name}_P_{i}", (px, 0.0, pz), (px + tilt, ph, pz + rng.uniform(-0.04, 0.04)), 0.048, mats['wood'], root, r2=0.036, segs=6)


def add_haystack(root, pos, radius, height, mats, name="Haystack"):
    cx, cy, cz = pos
    bm = bmesh.new()
    segs = 14
    rings = 7
    rng = random.Random(int(abs(cx * 13 + cz * 7)) + 42)
    ring_verts = []
    for r_i in range(rings):
        t = r_i / (rings - 1)
        # Classic Northeast cone-dome corn-stalk stack silhouette
        rad = radius * (1.0 - 0.15 * t) if t < 0.35 else radius * 0.95 * (1.0 - ((t - 0.35) / 0.65) ** 1.35)
        rad = max(0.08, rad)
        y_h = t * height
        rv = []
        for s_i in range(segs):
            a = (s_i / segs) * math.tau
            jitter = 1.0 + rng.uniform(-0.07, 0.07)
            rv.append(bm.verts.new(P((cx + math.cos(a) * rad * jitter, cy + y_h, cz + math.sin(a) * rad * jitter))))
        ring_verts.append(rv)
    top_v = bm.verts.new(P((cx, cy + height + 0.12, cz)))
    for r_i in range(rings - 1):
        for s_i in range(segs):
            ns = (s_i + 1) % segs
            bm.faces.new((ring_verts[r_i][s_i], ring_verts[r_i][ns], ring_verts[r_i + 1][ns], ring_verts[r_i + 1][s_i]))
    for s_i in range(segs):
        ns = (s_i + 1) % segs
        bm.faces.new((ring_verts[-1][s_i], ring_verts[-1][ns], top_v))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    add_box_uv(o, 1.4)
    o.data.materials.append(mats['thatch'])
    link_parent(o, root)
    # Snow cap on top of haystack
    mk_cyl(f"{name}_SnowCap", (cx, cy + height * 0.68, cz), (cx, cy + height + 0.15, cz), radius * 0.56, mats['snow'], root, r2=0.10, segs=10)


def export_glb(root_obj, filename):
    bpy.ops.object.select_all(action='DESELECT')
    def select_rec(o):
        o.select_set(True)
        for c in o.children:
            select_rec(c)
    select_rec(root_obj)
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
# 1. CHEN FAMILY ADOBE COURTYARD (陈家土坯农家大院)
# ==============================================================================
def build_adobe_courtyard():
    clear_scene()
    mats = get_mats()
    root = mk_root("AdobeCourtyard")

    w, h, d = 9.4, 3.6, 6.4
    base_h = 0.58
    ridge_h = 2.05

    # Stone foundation & weathered adobe walls
    mk_box("Foundation", (0, base_h * 0.5, 0), (w + 0.34, base_h, d + 0.34), mats['stone'], root, uv_scale=1.8)
    mk_box("AdobeWalls", (0, base_h + (h - base_h) * 0.5, 0), (w, h - base_h, d), mats['adobe'], root, uv_scale=2.4)
    mk_gable_wall("GableWalls", (0, h, 0), w, h, d, ridge_h, mats['adobe'], root, uv_scale=2.4)

    # Pitched clay-tile roof + organic snow blanket + icicles
    add_pitched_roof(root, w, h, d, ridge_h, mats, seed=101)

    # Twin brick chimneys (left & right-center as in kaoshan-village-gpt.png)
    add_chimney(root, (-w * 0.42, h + 0.2, 0.35), 2.3, mats, "Chimney_L")
    add_chimney(root, (w * 0.16, h + 0.9, -0.35), 2.1, mats, "Chimney_R")

    # Warm windows + doorway + red Spring Festival couplets & Fu
    win_y = base_h + 1.55
    add_window(root, -w * 0.28, win_y, d * 0.5, 1.85, 1.32, mats, 1, "Win_L")
    add_window(root, w * 0.28, win_y, d * 0.5, 1.85, 1.32, mats, 1, "Win_R")

    mk_box("DoorFrame", (0, base_h + 1.18, d * 0.5 + 0.05), (1.52, 2.36, 0.20), mats['wood_dark'], root)
    mk_box("DoorLeaf", (0, base_h + 1.12, d * 0.5 + 0.10), (1.28, 2.22, 0.12), mats['wood'], root)
    mk_box("DoorStep", (0, 0.18, d * 0.5 + 0.58), (2.2, 0.36, 1.05), mats['stone'], root)
    # Red couplets & diamond Fu
    mk_box("Couplet_L", (-0.88, base_h + 1.28, d * 0.5 + 0.14), (0.24, 1.68, 0.03), mats['red_banner'], root)
    mk_box("Couplet_R", (0.88, base_h + 1.28, d * 0.5 + 0.14), (0.24, 1.68, 0.03), mats['red_banner'], root)
    mk_box("Couplet_Top", (0, base_h + 2.38, d * 0.5 + 0.14), (1.15, 0.24, 0.03), mats['red_banner'], root)
    mk_box("FuDiamond", (0, base_h + 1.42, d * 0.5 + 0.18), (0.42, 0.42, 0.03), mats['red_banner'], root, rot=(0, 0, math.pi / 4))

    # Hanging golden corn strings & red chili strings under front eaves
    for i in range(6):
        cx = -3.4 + i * 0.36
        mk_cyl(f"Corn_{i}", (cx, h - 0.18, d * 0.5 + 0.35), (cx, h - 0.88 - (i % 2) * 0.12, d * 0.5 + 0.35), 0.065, mats['gold_corn'], root, r2=0.04, segs=7)
    for i in range(4):
        cx = 1.65 + i * 0.28
        mk_cyl(f"Chili_{i}", (cx, h - 0.20, d * 0.5 + 0.35), (cx, h - 0.72 - (i % 2) * 0.10, d * 0.5 + 0.35), 0.048, mats['chili'], root, r2=0.025, segs=6)

    # Right-side firewood lean-to shed (柴火棚)
    sx = w * 0.5 + 1.45
    mk_box("ShedRoof", (sx, 2.25, 0.2), (2.8, 0.16, 4.4), mats['wood_dark'], root, rot=(0, 0, -0.22))
    mk_box("ShedSnow", (sx, 2.38, 0.2), (2.7, 0.16, 4.3), mats['snow'], root, rot=(0, 0, -0.22), bevel=0.04)
    for pz in (-1.75, 1.95):
        mk_cyl(f"ShedPost_{pz}", (sx + 1.15, 0, pz), (sx + 1.15, 1.98, pz), 0.09, mats['wood_dark'], root, segs=7)
    add_woodpile(root, sx, 0.0, 0.2, 5, 8, 1.8, mats, axis='X', name="YardWood")

    # Left-side small adobe storage shed (西厢小仓房)
    ox, oz = -w * 0.5 - 2.3, 1.6
    mk_box("OuthouseWall", (ox, 1.15, oz), (3.1, 2.3, 3.4), mats['adobe'], root, uv_scale=2.0)
    mk_box("OuthouseRoof", (ox, 2.48, oz), (3.6, 0.18, 3.9), mats['tile'], root, rot=(0.18, 0, 0))
    mk_box("OuthouseSnow", (ox, 2.62, oz), (3.45, 0.16, 3.75), mats['snow'], root, rot=(0.18, 0, 0), bevel=0.04)
    mk_box("OuthouseDoor", (ox + 1.56, 0.95, oz), (0.10, 1.75, 0.95), mats['wood'], root)

    # Courtyard picket fence enclosing sides & front (leaving open gate in front for player & NPC)
    add_picket_fence_run(root, (-8.0, -3.5), (-8.0, 6.2), mats, seed=11, name="Fence_W")
    add_picket_fence_run(root, (7.6, -3.5), (7.6, 6.2), mats, seed=12, name="Fence_E")
    add_picket_fence_run(root, (-8.0, 6.2), (-2.1, 6.2), mats, seed=13, name="Fence_FL")
    add_picket_fence_run(root, (2.1, 6.2), (7.6, 6.2), mats, seed=14, name="Fence_FR")
    # Wooden gate posts flanking the open courtyard entry
    for gx in (-2.1, 2.1):
        mk_cyl(f"GatePost_{gx}", (gx, 0, 6.2), (gx, 1.85, 6.2), 0.13, mats['wood_dark'], root, segs=8)
        mk_box(f"GateCap_{gx}", (gx, 1.92, 6.2), (0.34, 0.12, 0.34), mats['snow'], root)

    export_glb(root, "adobe_courtyard.glb")


# ==============================================================================
# 2. STATE SUPPLY & MARKETING COOPERATIVE (靠山屯国营供销社)
# ==============================================================================
def build_coop_store():
    clear_scene()
    mats = get_mats()
    root = mk_root("CoopStore")

    w, h, d = 12.2, 4.7, 7.6
    base_h = 0.62
    ridge_h = 2.15

    # Concrete/stone base & weathered red-brick commercial facade
    mk_box("CoopBase", (0, base_h * 0.5, 0), (w + 0.32, base_h, d + 0.32), mats['stone'], root, uv_scale=2.0)
    mk_box("CoopWalls", (0, base_h + (h - base_h) * 0.5, 0), (w, h - base_h, d), mats['brick'], root, uv_scale=2.2)
    mk_gable_wall("CoopGables", (0, h, 0), w, h, d, ridge_h, mats['brick'], root, uv_scale=2.2)

    add_pitched_roof(root, w, h, d, ridge_h, mats, seed=202, overhang_x=0.55, overhang_z=0.52)
    add_chimney(root, (w * 0.32, h + 0.6, -d * 0.22), 2.2, mats, "CoopChimney")

    # Iconic 1983 '供 销 社' white signboard with crisp Blender 3D painted Chinese characters
    sign_w, sign_h = 5.0, 1.18
    sign_y = h - 0.72
    sign_z = d * 0.5 + 0.14
    white_board_mat = make_simple_mat("Mat_SignWhiteBoard", (0.90, 0.87, 0.80), rough=0.76)
    mk_box("SignFrame", (0, sign_y, sign_z - 0.04), (sign_w + 0.22, sign_h + 0.22, 0.14), mats['wood_dark'], root)
    mk_box("SignBoard", (0, sign_y, sign_z + 0.04), (sign_w, sign_h, 0.06), white_board_mat, root)
    # 3D Chinese lettering using Windows SimHei font converted to mesh
    bpy.ops.object.text_add(location=P((0, sign_y - 0.34, sign_z + 0.09)))
    txt = bpy.context.active_object
    txt.name = "SignText_Coop"
    txt.data.body = "供 销 社"
    txt.data.align_x = 'CENTER'
    txt.data.size = 0.92
    txt.data.extrude = 0.03
    for fp in (r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\simsun.ttc"):
        if os.path.exists(fp):
            txt.data.font = bpy.data.fonts.load(fp, check_existing=True)
            break
    # Face +Z in game coords (Blender -Y)
    txt.rotation_euler = Euler((math.pi / 2, 0, 0), 'XYZ')
    bpy.context.view_layer.objects.active = txt
    bpy.ops.object.convert(target='MESH')
    txt.data.materials.append(mats['red_banner'])
    link_parent(txt, root)

    # Large twin 6-pane shopfront display windows
    win_y = base_h + 1.48
    add_window(root, -w * 0.31, win_y, d * 0.5, 3.0, 1.88, mats, 1, "ShopWin_L")
    add_window(root, w * 0.31, win_y, d * 0.5, 3.0, 1.88, mats, 1, "ShopWin_R")

    # Recessed central double entry door & concrete stoop
    mk_box("DoorFrame", (0, base_h + 1.32, d * 0.5 + 0.05), (2.15, 2.64, 0.24), mats['wood_dark'], root)
    mk_box("Door_L", (-0.48, base_h + 1.25, d * 0.5 + 0.10), (0.90, 2.48, 0.10), mats['wood'], root)
    mk_box("Door_R", (0.48, base_h + 1.25, d * 0.5 + 0.10), (0.90, 2.48, 0.10), mats['wood'], root)
    mk_box("Stoop", (0, 0.24, d * 0.5 + 0.72), (3.4, 0.48, 1.35), mats['stone'], root)

    # Side lean-to firewood/crate shed (matching right side of Coop in GPT painting)
    sx = w * 0.5 + 1.5
    mk_box("CoopShedRoof", (sx, 2.45, 0.0), (3.0, 0.16, 4.8), mats['tile'], root, rot=(0, 0, -0.24))
    mk_box("CoopShedSnow", (sx, 2.60, 0.0), (2.85, 0.18, 4.65), mats['snow'], root, rot=(0, 0, -0.24), bevel=0.04)
    for pz in (-2.0, 2.0):
        mk_cyl(f"CSPost_{pz}", (sx + 1.25, 0, pz), (sx + 1.25, 2.1, pz), 0.10, mats['wood_dark'], root, segs=7)
    add_woodpile(root, sx, 0.0, 0.0, 5, 8, 2.1, mats, axis='X', name="CoopWood")

    # Supply crates & barrels outside shopfront
    mk_box("Crate1", (-4.8, 0.38, d * 0.5 + 0.85), (0.76, 0.76, 0.76), mats['wood'], root)
    mk_box("Crate2", (-3.9, 0.34, d * 0.5 + 0.92), (0.68, 0.68, 0.68), mats['wood'], root, rot=(0, 0.25, 0))
    mk_cyl("Barrel1", (-5.65, 0.0, d * 0.5 + 0.95), (-5.65, 0.96, d * 0.5 + 0.95), 0.32, mats['iron'], root, segs=12)

    export_glb(root, "coop_store.glb")


# ==============================================================================
# 3. NOTCHED LOG CABIN (老猎户木屋 & 半山猎人木屋 - 东北木刻楞)
# ==============================================================================
def build_log_cabin():
    clear_scene()
    mats = get_mats()
    root = mk_root("LogCabin")

    w, h, d = 7.4, 3.1, 5.4
    base_h = 0.45
    ridge_h = 1.95

    mk_box("StoneBase", (0, base_h * 0.5, 0), (w + 0.2, base_h, d + 0.2), mats['stone'], root)
    # Inner backing box to prevent light leaks between stacked logs
    mk_box("InnerCore", (0, base_h + (h - base_h) * 0.5, 0), (w - 0.32, h - base_h, d - 0.32), mats['wood_dark'], root)

    # Stacked horizontal notched logs (木刻楞 walls!)
    log_r = 0.165
    courses = int((h - base_h) / (log_r * 1.72))
    for i in range(courses):
        ly = base_h + log_r + i * (log_r * 1.72)
        # Front & back horizontal logs protruding past corners
        for sz in (-d * 0.5, d * 0.5):
            mk_cyl(f"LogFB_{i}_{sz}", (-w * 0.5 - 0.38, ly, sz), (w * 0.5 + 0.38, ly, sz), log_r, mats['log'], root, segs=9)
        # Left & right horizontal logs staggered half-log height
        ly2 = ly + log_r * 0.85
        for sx in (-w * 0.5, w * 0.5):
            mk_cyl(f"LogLR_{i}_{sx}", (sx, ly2, -d * 0.5 - 0.38), (sx, ly2, d * 0.5 + 0.38), log_r, mats['log'], root, segs=9)

    mk_gable_wall("LogGable", (0, h, 0), w - 0.1, h, d - 0.1, ridge_h, mats['wood'], root)
    # Extended front porch overhang
    add_pitched_roof(root, w, h, d + 1.2, ridge_h, mats, seed=303, overhang_x=0.72, overhang_z=0.68)

    # Rustic stone fireplace chimney on left gable
    mk_box("StoneChimBase", (-w * 0.5 - 0.38, 1.7, -0.35), (0.95, 3.4, 1.35), mats['stone'], root, uv_scale=1.3)
    mk_box("StoneChimTop", (-w * 0.5 - 0.32, 4.35, -0.35), (0.72, 2.1, 0.82), mats['stone'], root, uv_scale=1.2)
    mk_box("StoneChimSnow", (-w * 0.5 - 0.32, 5.44, -0.35), (0.80, 0.12, 0.90), mats['snow'], root)

    # Covered front porch deck & rough log posts
    mk_box("PorchDeck", (0, 0.22, d * 0.5 + 0.85), (w, 0.36, 1.75), mats['wood'], root)
    for px in (-w * 0.45, -1.35, 1.35, w * 0.45):
        mk_cyl(f"PorchPost_{px:.1f}", (px, 0.35, d * 0.5 + 1.52), (px, h - 0.15, d * 0.5 + 1.52), 0.10, mats['log'], root, segs=8)

    # Warm window & timber door
    add_window(root, -1.85, base_h + 1.42, d * 0.5 + 0.08, 1.38, 1.12, mats, 1, "CabinWinL")
    add_window(root, 1.85, base_h + 1.42, d * 0.5 + 0.08, 1.38, 1.12, mats, 1, "CabinWinR")
    mk_box("CabinDoor", (0, base_h + 1.08, d * 0.5 + 0.12), (1.18, 2.08, 0.14), mats['wood_dark'], root)
    add_woodpile(root, 2.35, 0.40, d * 0.5 + 0.72, 4, 6, 0.95, mats, axis='Z', name="PorchWood")

    export_glb(root, "log_cabin.glb")


# ==============================================================================
# 4. ZHAO LAOSAN RED-BRICK COMPOUND & LOGGING GANTRY (赵老三红砖大院与伐木场吊架)
# ==============================================================================
def build_zhao_compound():
    clear_scene()
    mats = get_mats()
    root = mk_root("ZhaoCompound")

    # Main imposing brick residence at back of walled yard
    w, h, d = 12.6, 4.2, 6.8
    ridge_h = 2.0
    mk_box("MainBase", (0, 0.32, -4.2), (w + 0.3, 0.64, d + 0.3), mats['stone'], root)
    mk_box("MainWall", (0, 0.64 + (h - 0.64) * 0.5, -4.2), (w, h - 0.64, d), mats['brick'], root, uv_scale=2.2)
    mk_gable_wall("MainGable", (0, h, -4.2), w, h, d, ridge_h, mats['brick'], root)
    # Pitched roof shifted to z=-4.2
    roof_holder = mk_root("MainRoofHolder")
    roof_holder.location = P((0, 0, -4.2))
    link_parent(roof_holder, root)
    add_pitched_roof(roof_holder, w, h, d, ridge_h, mats, seed=404)
    add_chimney(roof_holder, (-2.6, h + 0.7, -0.6), 2.1, mats, "ZhaoChim")

    for wx in (-4.0, -1.5, 1.5, 4.0):
        add_window(root, wx, 2.15, -4.2 + d * 0.5, 1.55, 1.25, mats, 1, f"ZWin_{wx}")
    mk_box("MainDoor", (0, 1.75, -4.2 + d * 0.5 + 0.08), (1.45, 2.3, 0.16), mats['wood_dark'], root)

    # East side wing inside compound
    mk_box("WingWall", (6.8, 1.65, 2.2), (4.2, 3.3, 6.2), mats['brick'], root, uv_scale=2.0)
    mk_box("WingRoof", (6.8, 3.65, 2.2), (4.8, 0.20, 6.8), mats['tile'], root, rot=(0, 0, 0.22))
    mk_box("WingSnow", (6.8, 3.80, 2.2), (4.65, 0.16, 6.65), mats['snow'], root, rot=(0, 0, 0.22), bevel=0.04)

    # Brick perimeter walls forming a walled Northern courtyard with wide open front gate
    wall_h = 2.45
    mk_box("Wall_W", (-9.8, wall_h * 0.5, 0.5), (0.55, wall_h, 15.2), mats['brick_dark'], root, uv_scale=2.2)
    mk_box("Wall_E", (9.8, wall_h * 0.5, 0.5), (0.55, wall_h, 15.2), mats['brick_dark'], root, uv_scale=2.2)
    mk_box("Wall_FL", (-6.1, wall_h * 0.5, 8.0), (7.6, wall_h, 0.55), mats['brick_dark'], root, uv_scale=2.2)
    mk_box("Wall_FR", (6.1, wall_h * 0.5, 8.0), (7.6, wall_h, 0.55), mats['brick_dark'], root, uv_scale=2.2)
    # Snow caps on brick courtyard walls
    mk_box("WallSnow_W", (-9.8, wall_h + 0.08, 0.5), (0.64, 0.16, 15.3), mats['snow'], root)
    mk_box("WallSnow_E", (9.8, wall_h + 0.08, 0.5), (0.64, 0.16, 15.3), mats['snow'], root)
    mk_box("WallSnow_FL", (-6.1, wall_h + 0.08, 8.0), (7.7, 0.16, 0.64), mats['snow'], root)
    mk_box("WallSnow_FR", (6.1, wall_h + 0.08, 8.0), (7.7, 0.16, 0.64), mats['snow'], root)
    # Gate pillars
    for gx in (-2.2, 2.2):
        mk_box(f"GatePillar_{gx}", (gx, 1.55, 8.0), (0.78, 3.1, 0.78), mats['brick'], root)
        mk_box(f"GateCap_{gx}", (gx, 3.18, 8.0), (0.94, 0.18, 0.94), mats['snow'], root)

    export_glb(root, "zhao_compound.glb")


# ==============================================================================
# 5. LOGGING YARD A-FRAME TIMBER GANTRY & LOG STACK (伐木场原木吊架与大原木垛)
# ==============================================================================
def build_logging_gantry():
    clear_scene()
    mats = get_mats()
    root = mk_root("LoggingGantry")

    # Classic A-frame twin timber derrick crane (top-right of kaoshan-village-gpt.png)
    span = 7.4
    top_y = 6.2
    for sx in (-span * 0.5, span * 0.5):
        mk_cyl(f"ALegF_{sx}", (sx, 0, 2.1), (sx, top_y, 0), 0.18, mats['log'], root, r2=0.14, segs=9)
        mk_cyl(f"ALegB_{sx}", (sx, 0, -2.1), (sx, top_y, 0), 0.18, mats['log'], root, r2=0.14, segs=9)
        mk_cyl(f"ACross_{sx}", (sx, 2.6, -1.2), (sx, 2.6, 1.2), 0.11, mats['wood_dark'], root, segs=7)
    mk_cyl("TopBeam", (-span * 0.5 - 0.8, top_y, 0), (span * 0.5 + 0.8, top_y, 0), 0.20, mats['log'], root, segs=10)
    # Pulley & hanging chain holding a pine log
    mk_box("Pulley", (0, top_y - 0.35, 0), (0.48, 0.48, 0.36), mats['iron'], root)
    mk_cyl("Chain", (0, top_y - 0.55, 0), (0, 2.35, 0), 0.04, mats['iron'], root, segs=6)
    mk_cyl("HoistLog", (-2.6, 2.1, 0), (2.6, 2.1, 0), 0.30, mats['log'], root, segs=10)

    # Massive stacked pine log pyramid beside the gantry
    r = 0.31
    for row in range(4):
        n_logs = 5 - row
        for c in range(n_logs):
            oz = (c - (n_logs - 1) * 0.5) * (r * 2.08) + 4.8
            oy = r + row * (r * 1.78)
            mk_cyl(f"BigLog_{row}_{c}", (-3.4, oy, oz), (3.4, oy, oz), r, mats['log'], root, segs=10)
    # Snow drift resting atop log stack
    mk_box("LogStackSnow", (0, 2.48, 4.8), (6.5, 0.16, 1.15), mats['snow'], root, bevel=0.05)

    export_glb(root, "logging_gantry.glb")


# ==============================================================================
# 6. VILLAGE ENTRY WOODEN ARCH GATE (靠山屯村口木牌门)
# ==============================================================================
def build_village_gate():
    clear_scene()
    mats = get_mats()
    root = mk_root("VillageGate")

    gate_w = 8.4
    gate_h = 4.6
    for sx in (-gate_w * 0.5, gate_w * 0.5):
        mk_cyl(f"Post_{sx}", (sx, 0, 0), (sx, gate_h, 0), 0.25, mats['log'], root, r2=0.20, segs=10)
        mk_cyl(f"Brace_{sx}", (sx, gate_h - 1.15, 0), (sx - math.copysign(1.15, sx), gate_h - 0.15, 0), 0.13, mats['wood_dark'], root, segs=8)
        mk_box(f"PostCap_{sx}", (sx, gate_h + 0.12, 0), (0.62, 0.18, 0.62), mats['snow'], root, bevel=0.04)

    mk_cyl("CrossBeamMain", (-gate_w * 0.5 - 0.9, gate_h - 0.25, 0), (gate_w * 0.5 + 0.9, gate_h - 0.25, 0), 0.21, mats['log'], root, segs=10)
    mk_box("BeamSnow", (0, gate_h + 0.04, 0), (gate_w + 1.6, 0.16, 0.42), mats['snow'], root, bevel=0.05)

    # Flanking rustic picket fences extending left and right along village entrance
    add_picket_fence_run(root, (-gate_w * 0.5 - 10.0, 0), (-gate_w * 0.5 - 0.3, 0), mats, seed=61, name="EntryFenceL")
    add_picket_fence_run(root, (gate_w * 0.5 + 0.3, 0), (gate_w * 0.5 + 10.0, 0), mats, seed=62, name="EntryFenceR")

    export_glb(root, "village_gate.glb")


# ==============================================================================
# 7. FOREST NARROW-GAUGE STEAM TRAIN (1983 森林蒸汽小火车与林木车厢)
# ==============================================================================
def build_forest_train():
    clear_scene()
    mats = get_mats()
    root = mk_root("ForestTrain")

    # --- Steam Locomotive (front pointing +Z) ---
    lz = 7.2
    # Steel chassis frame
    mk_box("LocoFrame", (0, 0.85, lz), (2.2, 0.42, 6.4), mats['iron'], root)
    # Cowcatcher at front
    mk_box("CowCatcher", (0, 0.52, lz + 3.45), (2.05, 0.56, 0.85), mats['iron'], root, rot=(0.45, 0, 0))
    # Cylindrical steam boiler
    mk_cyl("Boiler", (0, 1.85, lz - 0.6), (0, 1.85, lz + 2.9), 0.82, mats['iron'], root, segs=18)
    # Smokebox front brass headlamp
    mk_cyl("Headlamp", (0, 2.35, lz + 2.85), (0, 2.35, lz + 3.18), 0.22, mats['brass'], root, segs=12)
    # Flared forestry spark-arrestor smokestack
    mk_cyl("StackBase", (0, 2.55, lz + 2.25), (0, 3.65, lz + 2.25), 0.24, mats['iron'], root, r2=0.38, segs=14)
    mk_cyl("StackRim", (0, 3.65, lz + 2.25), (0, 3.92, lz + 2.25), 0.38, mats['iron'], root, r2=0.28, segs=14)
    # Steam dome & brass bell
    mk_cyl("SteamDome", (0, 2.55, lz + 0.85), (0, 3.15, lz + 0.85), 0.34, mats['iron'], root, r2=0.30, segs=12)
    mk_cyl("BrassBell", (0, 2.65, lz + 1.55), (0, 2.92, lz + 1.55), 0.14, mats['brass'], root, r2=0.09, segs=10)
    # Engineer Cab
    mk_box("CabBody", (0, 2.05, lz - 1.95), (2.35, 2.15, 2.25), mats['iron'], root)
    mk_box("CabRoof", (0, 3.22, lz - 1.95), (2.58, 0.18, 2.65), mats['iron'], root)
    mk_box("CabSnow", (0, 3.36, lz - 1.95), (2.42, 0.14, 2.48), mats['snow'], root, bevel=0.04)
    add_window(root, -1.18, 2.35, lz - 1.95, 0.72, 0.68, mats, 1, "CabWin")
    # Drive wheels & coupling rods
    for wz in (lz - 1.8, lz + 0.1, lz + 1.95):
        for wx in (-0.98, 0.98):
            mk_cyl(f"Wheel_{wx}_{wz}", (wx - 0.12, 0.58, wz), (wx + 0.12, 0.58, wz), 0.56, mats['iron'], root, segs=14)
    for wx in (-1.12, 1.12):
        mk_box(f"SideRod_{wx}", (wx, 0.58, lz + 0.1), (0.08, 0.14, 4.1), mats['brass'], root)

    # --- Timber Flatcar 1 (loaded with chained red-pine logs, centered z = 0) ---
    for car_idx, cz in enumerate((0.2, -7.8)):
        mk_box(f"FlatBed_{car_idx}", (0, 0.88, cz), (2.28, 0.30, 6.8), mats['wood_dark'], root)
        for wz in (cz - 2.2, cz + 2.2):
            for wx in (-0.95, 0.95):
                mk_cyl(f"FWheel_{car_idx}_{wx}_{wz}", (wx - 0.10, 0.44, wz), (wx + 0.10, 0.44, wz), 0.42, mats['iron'], root, segs=12)
        # Side timber stanchions
        for sz in (cz - 2.4, cz, cz + 2.4):
            for sx in (-1.10, 1.10):
                mk_cyl(f"Stanch_{car_idx}_{sx}_{sz}", (sx, 0.95, sz), (sx, 2.45, sz), 0.07, mats['iron'], root, segs=6)
        if car_idx == 0:
            # Stacked pine logs on flatcar
            for row in range(3):
                nc = 4 - row
                for c in range(nc):
                    ox = (c - (nc - 1) * 0.5) * 0.52
                    oy = 1.28 + row * 0.44
                    mk_cyl(f"CarLog_{row}_{c}", (ox, oy, cz - 3.1), (ox, oy, cz + 3.1), 0.25, mats['log'], root, segs=9)
            mk_box("CarLogSnow", (0, 2.45, cz), (1.1, 0.14, 5.8), mats['snow'], root, bevel=0.04)
        else:
            # Classic weathered dark-red wooden freight boxcar
            mk_box("BoxcarBody", (0, 2.25, cz), (2.42, 2.48, 6.6), mats['boxcar_red'], root, uv_scale=1.8)
            mk_box("BoxcarRoof", (0, 3.58, cz), (2.64, 0.20, 6.85), mats['iron'], root)
            mk_box("BoxcarSnow", (0, 3.74, cz), (2.48, 0.16, 6.65), mats['snow'], root, bevel=0.04)
        # Coupler bar
        mk_box(f"Coupler_{car_idx}", (0, 0.85, cz + 3.7), (0.36, 0.20, 0.95), mats['iron'], root)

    export_glb(root, "forest_train.glb")


# ==============================================================================
# 8. RAILWAY TIMBER FREIGHT SHED & HAYSTACK PROP
# ==============================================================================
def build_railway_shed_and_haystack():
    # Freight shed
    clear_scene()
    mats = get_mats()
    root = mk_root("RailwayShed")
    w, h, d = 6.4, 4.1, 13.5
    ridge_h = 1.65
    mk_box("Platform", (0, 0.35, 0), (w + 1.8, 0.70, d + 1.4), mats['wood_dark'], root)
    mk_box("BackWall", (w * 0.46, 0.70 + (h - 0.70) * 0.5, 0), (0.28, h - 0.70, d), mats['wood'], root, uv_scale=2.2)
    mk_box("EndWallN", (0, 0.70 + (h - 0.70) * 0.5, -d * 0.5), (w, h - 0.70, 0.28), mats['wood'], root, uv_scale=2.2)
    mk_box("EndWallS", (0, 0.70 + (h - 0.70) * 0.5, d * 0.5), (w, h - 0.70, 0.28), mats['wood'], root, uv_scale=2.2)
    for pz in (-5.8, -2.9, 0.0, 2.9, 5.8):
        mk_cyl(f"ShedCol_{pz}", (-w * 0.46, 0.70, pz), (-w * 0.46, h, pz), 0.14, mats['log'], root, segs=8)
    # Gable roof along Z axis (rotated 90 deg around Y)
    roof_g = mk_root("ShedRoofG")
    roof_g.rotation_euler = Euler((0, 0, math.pi / 2), 'XYZ')
    link_parent(roof_g, root)
    add_pitched_roof(roof_g, d, h, w, ridge_h, mats, seed=808, overhang_x=0.5, overhang_z=0.6)
    export_glb(root, "railway_shed.glb")

    # Corn-stalk Haystack prop
    clear_scene()
    mats = get_mats()
    root = mk_root("HaystackProp")
    add_haystack(root, (0, 0, 0), 1.45, 2.65, mats, "CornHaystack")
    export_glb(root, "haystack.glb")


if __name__ == "__main__":
    build_adobe_courtyard()
    build_coop_store()
    build_log_cabin()
    build_zhao_compound()
    build_logging_gantry()
    build_village_gate()
    build_forest_train()
    build_railway_shed_and_haystack()
    print("=== ALL 9 VILLAGE GLBs BUILT SUCCESSFULLY ===")
