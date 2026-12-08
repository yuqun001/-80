"""Linhai 1983 — Chen Dashan Hero Character Rebuild in Blender 5.3 (V2 Polished)
Faithfully modeled after GPT concept sheet: art/character-design/chen-dashan-gpt-concept.png

Coordinate convention:
  Game coords (X, Y, Z): +Z forward, +Y up, -X character's anatomical RIGHT, +X character's anatomical LEFT.
  Blender coords P((x, y, z)) = Vector((x, -z, y)) -> glTF export_yup=True outputs exact (x, y, z).

Required Three.js runtime pivots (ModelLoader.ts / GameEngine.ts):
  Leg_L, Leg_R, Arm_L, Arm_R, GunGroup, Barrel_Main, Barrel_Second, Gun_Mag56, MuzzlePoint, Basket
"""

import bpy
import bmesh
import math
import json
import random
from pathlib import Path
from mathutils import Vector, Matrix, Euler
import numpy as np

ROOT = Path(r"C:\Users\60403\AppData\Roaming\ohmygame\data\projects\da09ffe7-b962-4419-ac27-82586459ec1c\workspace")
OUT_DIR = ROOT / "blender-assets" / "rebuilt"
TEX_DIR = OUT_DIR / "hunter-gpt-textures"
MODELS_DIR = ROOT / "public" / "assets" / "models"
BLEND_OUT = ROOT / "blender-assets" / "hunter_gpt_1983.blend"

for d in (OUT_DIR, TEX_DIR, MODELS_DIR):
    d.mkdir(parents=True, exist_ok=True)

random.seed(198302)
MATS = {}


def P(p):
    """Map game coords (X, Y, Z) -> Blender (X, -Z, Y)."""
    return Vector((float(p[0]), -float(p[2]), float(p[1])))


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for img in list(bpy.data.images):
        bpy.data.images.remove(img)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    for lt in list(bpy.data.lights):
        bpy.data.lights.remove(lt)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)
    MATS.clear()


def make_empty(name, pos=(0, 0, 0), parent_obj=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = P(pos)
    if parent_obj is not None:
        bpy.context.view_layer.update()
        mw = obj.matrix_world.copy()
        obj.parent = parent_obj
        obj.matrix_world = mw
    bpy.context.view_layer.update()
    return obj


def set_parent_keep(obj, parent_obj):
    if parent_obj is not None:
        bpy.context.view_layer.update()
        mw = obj.matrix_world.copy()
        obj.parent = parent_obj
        obj.matrix_world = mw
    return obj


def save_image(name, arr, is_color=True):
    h, w = arr.shape[:2]
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name, width=w, height=h, alpha=True)
    if not is_color:
        img.colorspace_settings.name = "Non-Color"
    rgba = np.ones((h, w, 4), dtype=np.float32)
    if arr.ndim == 2:
        rgba[:, :, :3] = arr[:, :, None]
    else:
        rgba[:, :, :3] = arr
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(TEX_DIR / f"{name}.png")
    img.file_format = "PNG"
    img.save()
    img.pack()
    return img


def make_normal_from_height(height, strength=4.5):
    dy, dx = np.gradient(height.astype(np.float32))
    n = np.stack([-dx * strength, -dy * strength, np.ones_like(dx)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-6
    return n * 0.5 + 0.5


def build_pbr_shader(name, rgb, rough_map, height_map, metal=0.0, normal_strength=0.45, bump_scale=4.5, spec=0.28):
    albedo_img = save_image(f"{name}_albedo", np.clip(rgb, 0.008, 0.96), True)
    rough_img = save_image(f"{name}_rough", np.clip(rough_map, 0.08, 0.98), False)
    norm_img = save_image(f"{name}_normal", make_normal_from_height(height_map, bump_scale), False)

    m = bpy.data.materials.new(name)
    m.use_nodes = True
    mean_c = rgb.mean(axis=(0, 1))
    m.diffuse_color = (float(mean_c[0]), float(mean_c[1]), float(mean_c[2]), 1.0)
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    bs = nodes.get("Principled BSDF")
    bs.inputs["Metallic"].default_value = metal
    if "Specular IOR Level" in bs.inputs:
        bs.inputs["Specular IOR Level"].default_value = spec

    t_col = nodes.new("ShaderNodeTexImage")
    t_col.image = albedo_img
    links.new(t_col.outputs["Color"], bs.inputs["Base Color"])

    t_r = nodes.new("ShaderNodeTexImage")
    t_r.image = rough_img
    links.new(t_r.outputs["Color"], bs.inputs["Roughness"])

    t_n = nodes.new("ShaderNodeTexImage")
    t_n.image = norm_img
    nm = nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = normal_strength
    links.new(t_n.outputs["Color"], nm.inputs["Color"])
    links.new(nm.outputs["Normal"], bs.inputs["Normal"])

    MATS[name] = m
    return m


def make_plain_mat(name, color, rough=0.45, metal=0.0, spec=0.4):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1.0)
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1.0)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    if "Specular IOR Level" in bs.inputs:
        bs.inputs["Specular IOR Level"].default_value = spec
    MATS[name] = m
    return m


def fbm_grid(u, v, seed, octaves=((2, 0.42), (5, 0.24), (11, 0.14), (23, 0.08), (47, 0.04))):
    rng = np.random.default_rng(seed)
    out = np.zeros_like(u, dtype=np.float32)
    for freq, amp in octaves:
        p1 = rng.random() * math.tau
        p2 = rng.random() * math.tau
        p3 = rng.random() * math.tau
        out += amp * (
            np.sin(u * freq * math.tau + p1) * np.cos(v * freq * math.tau + p2)
            + 0.5 * np.sin((u - v * 0.7) * freq * math.tau + p3)
        )
    return out


def init_materials():
    """Generate high-resolution bespoke PBR textures tailored to Chen Dashan's GPT concept art."""

    # 1. Dedicated 1024x1024 UV-mapped Realistic Male Face PBR Texture
    n = 1024
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    u = xx / n
    v = yy / n
    rng = np.random.default_rng(19831)
    pores = rng.random((n, n)).astype(np.float32)
    mottle = fbm_grid(u, v, 19832, ((3, 0.35), (8, 0.22), (19, 0.12), (43, 0.06)))

    # Grounded northern Chinese outdoor weathered skin tone
    skin_base = np.array([0.50, 0.32, 0.23], dtype=np.float32)
    rgb = np.broadcast_to(skin_base, (n, n, 3)).copy()
    rgb *= (1.0 + mottle * 0.055 + (pores - 0.5) * 0.030)[:, :, None]

    # Natural under-jaw / neck AO shadow (v ~ 0.15..0.24)
    du_f = u - 0.50
    neck_shadow = np.exp(-((v - 0.20) / 0.055) ** 2) * np.exp(-(du_f / 0.24) ** 2)
    rgb *= (1.0 - 0.22 * neck_shadow)[:, :, None]

    # Subtle realistic winter wind-chapped warmth on cheekbones & nose (softened, natural!)
    cheek_r = np.exp(-(((u - 0.415) / 0.044) ** 2 + ((v - 0.455) / 0.046) ** 2))
    cheek_l = np.exp(-(((u - 0.585) / 0.044) ** 2 + ((v - 0.455) / 0.046) ** 2))
    nose_warm = np.exp(-(((u - 0.50) / 0.022) ** 2 + ((v - 0.455) / 0.048) ** 2))
    windburn = np.clip(cheek_r + cheek_l + 0.55 * nose_warm, 0.0, 1.0)
    rgb[:, :, 0] += 0.042 * windburn
    rgb[:, :, 1] -= 0.008 * windburn
    rgb[:, :, 2] -= 0.010 * windburn

    # Cheekbone & temple sculpting shadow
    hollow_r = np.exp(-(((u - 0.388) / 0.036) ** 2 + ((v - 0.39) / 0.052) ** 2))
    hollow_l = np.exp(-(((u - 0.612) / 0.036) ** 2 + ((v - 0.39) / 0.052) ** 2))
    rgb *= (1.0 - 0.12 * np.clip(hollow_r + hollow_l, 0, 1))[:, :, None]

    # Eye socket recessed shading + crisp upper/lower eyelid crease & lash shadow
    eye_u = (0.445, 0.555)
    eye_v = 0.525
    height = 0.50 + (pores - 0.5) * 0.03 + mottle * 0.02
    for eu in eye_u:
        socket = np.exp(-(((u - eu) / 0.035) ** 2 + ((v - eye_v) / 0.026) ** 2))
        rgb *= (1.0 - 0.32 * socket)[:, :, None]
        # Crisp dark upper lash line
        lid_curve = eye_v + 0.010 - 0.85 * ((u - eu) ** 2) * 3.8
        upper_lid = np.exp(-((v - lid_curve) / 0.0045) ** 2) * np.exp(-((u - eu) / 0.024) ** 2)
        rgb = rgb * (1.0 - 0.78 * upper_lid[:, :, None]) + np.array([0.032, 0.022, 0.018]) * (0.78 * upper_lid[:, :, None])
        # Subtle eye-bag / lower lid crease
        lower_lid = np.exp(-((v - (eye_v - 0.014)) / 0.005) ** 2) * np.exp(-((u - eu) / 0.022) ** 2)
        rgb *= (1.0 - 0.24 * lower_lid)[:, :, None]

    # Thick resolute dark masculine eyebrows (slightly lower & stronger, matching GPT portrait!)
    for side, eu in ((-1, 0.444), (1, 0.556)):
        brow_v = 0.562 + side * (u - eu) * 0.11 - ((u - eu) ** 2) * 4.2
        brow_mask = np.exp(-((v - brow_v) / 0.0115) ** 2) * np.clip(1.0 - ((u - eu) / 0.036) ** 4, 0.0, 1.0)
        hair_tex = 0.65 + 0.35 * np.sin((u * 360 + v * 150 * side) * math.tau)
        brow_a = np.clip(brow_mask * (0.85 + 0.25 * pores) * hair_tex, 0.0, 0.96)
        brow_col = np.array([0.028, 0.022, 0.018], dtype=np.float32)
        rgb = rgb * (1.0 - brow_a[:, :, None]) + brow_col * brow_a[:, :, None]
        height += 0.08 * brow_a

    # Nose bridge highlight + nostril shading + subtle nasolabial creases
    bridge_hi = np.exp(-(((u - 0.50) / 0.011) ** 2 + ((v - 0.485) / 0.048) ** 2))
    rgb *= (1.0 + 0.08 * bridge_hi)[:, :, None]
    for nu in (0.486, 0.514):
        nostril = np.exp(-(((u - nu) / 0.0072) ** 2 + ((v - 0.422) / 0.0062) ** 2))
        rgb *= (1.0 - 0.58 * nostril)[:, :, None]
    under_nose = np.exp(-(((u - 0.50) / 0.022) ** 2 + ((v - 0.412) / 0.010) ** 2))
    rgb *= (1.0 - 0.22 * under_nose)[:, :, None]
    for side in (-1, 1):
        nl_u = 0.50 + side * (0.032 + (0.43 - v) * 0.22)
        nl = np.exp(-((u - nl_u) / 0.0065) ** 2) * np.exp(-((v - 0.388) / 0.032) ** 2)
        rgb *= (1.0 - 0.14 * nl)[:, :, None]

    # Sculpted masculine lips (defined upper lip bow, lower lip cushion & parting crease)
    mouth_v = 0.356
    lip_u_mask = np.exp(-(((u - 0.50) / 0.034) ** 2 + ((v - (mouth_v + 0.007)) / 0.0075) ** 2))
    lip_l_mask = np.exp(-(((u - 0.50) / 0.031) ** 2 + ((v - (mouth_v - 0.007)) / 0.0085) ** 2))
    lip_u_col = np.array([0.33, 0.17, 0.14], dtype=np.float32)
    lip_l_col = np.array([0.42, 0.22, 0.18], dtype=np.float32)
    rgb = rgb * (1.0 - 0.55 * lip_u_mask[:, :, None]) + lip_u_col * (0.55 * lip_u_mask[:, :, None])
    rgb = rgb * (1.0 - 0.48 * lip_l_mask[:, :, None]) + lip_l_col * (0.48 * lip_l_mask[:, :, None])
    mouth_line = np.exp(-((v - mouth_v) / 0.0026) ** 2) * np.exp(-((u - 0.50) / 0.035) ** 2)
    rgb *= (1.0 - 0.68 * mouth_line)[:, :, None]
    # Subtle shadow under lower lip (mentolabial crease)
    under_lip = np.exp(-(((u - 0.50) / 0.025) ** 2 + ((v - 0.330) / 0.009) ** 2))
    rgb *= (1.0 - 0.22 * under_lip)[:, :, None]
    height -= 0.09 * mouth_line

    # Rugged short masculine stubble across upper lip, chin & jaw (matches GPT close-up!)
    stubble_speck = (pores > 0.48).astype(np.float32) * (0.45 + 0.55 * rng.random((n, n)).astype(np.float32))
    stache_zone = np.exp(-(((u - 0.50) / 0.044) ** 2 + ((v - 0.384) / 0.015) ** 2))
    chin_zone = np.exp(-(((u - 0.50) / 0.058) ** 2 + ((v - 0.292) / 0.044) ** 2))
    jaw_zone = (
        np.exp(-(((u - 0.420) / 0.050) ** 2 + ((v - 0.330) / 0.052) ** 2))
        + np.exp(-(((u - 0.580) / 0.050) ** 2 + ((v - 0.330) / 0.052) ** 2))
    )
    stubble_zone = np.clip(0.95 * stache_zone + 0.90 * chin_zone + 0.60 * jaw_zone, 0.0, 1.0)
    stubble_zone *= (1.0 - np.clip((lip_u_mask + lip_l_mask) * 1.35, 0.0, 1.0))
    stubble_tint = stubble_zone * (0.24 + 0.36 * stubble_speck)
    rgb = rgb * (1.0 - stubble_tint[:, :, None]) + np.array([0.055, 0.042, 0.035]) * stubble_tint[:, :, None]
    height += 0.05 * stubble_zone * stubble_speck

    # Signature weathered diagonal healed scar on right cheek (u ~ 0.408, v ~ 0.445)
    su = (u - 0.408) * math.cos(0.55) + (v - 0.445) * math.sin(0.55)
    sv = -(u - 0.408) * math.sin(0.55) + (v - 0.445) * math.cos(0.55)
    scar = np.exp(-((su / 0.020) ** 2 + (sv / 0.0024) ** 2))
    rgb = rgb * (1.0 - 0.36 * scar[:, :, None]) + np.array([0.36, 0.16, 0.14]) * (0.36 * scar[:, :, None])
    height -= 0.055 * scar

    # Dark hair ONLY on crown (v > 0.72) and back of skull above nape (v > 0.37) — neck stays natural skin!
    crown_hair = np.clip((v - 0.71) / 0.06, 0.0, 1.0)
    back_hair = np.clip((np.abs(du_f) - 0.25) / 0.06, 0.0, 1.0) * np.clip((v - 0.37) / 0.08, 0.0, 1.0)
    hair_mask = np.clip(crown_hair + back_hair, 0.0, 1.0)
    hair_col = np.array([0.035, 0.028, 0.024], dtype=np.float32) * (0.85 + 0.3 * pores[:, :, None])
    rgb = rgb * (1.0 - hair_mask[:, :, None]) + hair_col * hair_mask[:, :, None]

    # Roughness: realistic slight sheen on nose/cheekbones/lower lip, matte on stubble & hair
    rough_face = np.full((n, n), 0.60, dtype=np.float32)
    rough_face -= 0.12 * np.clip(bridge_hi + 0.5 * lip_l_mask + 0.25 * (cheek_r + cheek_l), 0, 1)
    rough_face += 0.20 * np.clip(stubble_zone + hair_mask, 0, 1)
    rough_face += (pores - 0.5) * 0.05

    build_pbr_shader("Face_ChenDashan", rgb, rough_face, height, metal=0.0, normal_strength=0.30, bump_scale=4.0, spec=0.34)

    # 2. Quilted 1983 Military Olive Cotton Jacket (1024x1024 — brightened slightly for crisp snow daylight!)
    rng = np.random.default_rng(19833)
    fine = rng.random((n, n)).astype(np.float32)
    cloud = fbm_grid(u, v, 19834)
    base_coat = np.array([0.185, 0.212, 0.118], dtype=np.float32)
    rgb = np.broadcast_to(base_coat, (n, n, 3)).copy()
    twill = np.sin((u * 260 + v * 260) * math.tau) * 0.022 + np.sin(u * 210 * math.tau) * 0.015
    puff_v = np.abs(np.sin(v * 9.0 * math.tau)) ** 0.52
    puff_u = np.abs(np.sin(u * 8.0 * math.tau)) ** 0.45
    puff = 0.62 * puff_v + 0.38 * puff_u
    seam_h = np.exp(-((np.sin(v * 9.0 * math.tau)) ** 2) * 145.0)
    seam_v = np.exp(-((np.sin(u * 8.0 * math.tau)) ** 2) * 125.0)
    seams = np.clip(seam_h + seam_v * 0.85, 0.0, 1.0)
    stitch_dots = ((np.sin(u * 220 * math.tau) > 0.25) * seam_h + (np.sin(v * 220 * math.tau) > 0.25) * seam_v)
    rgb *= (0.86 + 0.20 * puff + twill + cloud * 0.09 + (fine - 0.5) * 0.05)[:, :, None]
    rgb *= (1.0 - 0.24 * seams)[:, :, None]
    rgb += np.array([0.045, 0.048, 0.036]) * np.clip(stitch_dots * 0.45, 0, 1)[:, :, None]
    frost = np.clip((cloud * 0.6 + (fine - 0.5) * 0.55) - 0.35, 0.0, 1.0) * puff
    rgb = rgb * (1.0 - frost[:, :, None] * 0.36) + np.array([0.66, 0.68, 0.70]) * (frost[:, :, None] * 0.36)
    h_coat = 0.45 + 0.34 * puff - 0.25 * seams + twill * 2.2 + (fine - 0.5) * 0.04
    r_coat = np.clip(0.89 - 0.05 * puff + 0.06 * seams + (fine - 0.5) * 0.05, 0.72, 0.98)
    build_pbr_shader("MilitaryCoat_GPT", rgb, r_coat, h_coat, metal=0.0, normal_strength=0.68, bump_scale=6.5, spec=0.20)

    # 3. Isotropic Curly Shaggy Dark-Brown Dog-Fur Ushanka (ZERO diagonal striping!)
    rng = np.random.default_rng(19835)
    fine = rng.random((n, n)).astype(np.float32)
    cloud = fbm_grid(u, v, 19836, ((4, 0.34), (9, 0.24), (19, 0.18), (37, 0.14), (73, 0.10)))
    cloud2 = fbm_grid(u + 0.31, v + 0.17, 19899, ((7, 0.30), (15, 0.24), (31, 0.20), (61, 0.16), (113, 0.10)))
    base_fur = np.array([0.125, 0.076, 0.048], dtype=np.float32)
    rgb = np.broadcast_to(base_fur, (n, n, 3)).copy()
    # Multi-directional curly lamb/dog-fur tuft field (looks plush and organic from every angle!)
    curl_a = np.sin((u * 48 + cloud * 1.8) * math.tau) * np.cos((v * 52 + cloud2 * 1.8) * math.tau)
    curl_b = np.sin((v * 86 - cloud2 * 2.4) * math.tau + np.cos(u * 42 * math.tau) * 1.4)
    tuft = 0.45 * curl_a + 0.35 * curl_b + 0.20 * cloud2
    rgb *= (0.86 + 0.24 * tuft + cloud * 0.14 + (fine - 0.5) * 0.16)[:, :, None]
    tips = np.clip(tuft * 0.55 + cloud * 0.30, 0.0, 1.0)
    rgb += np.array([0.068, 0.040, 0.022]) * tips[:, :, None]
    # Subtle natural snow crystal flecks on outer fur tips
    snow_flecks = ((fine > 0.986) & (cloud > 0.10)).astype(np.float32)
    rgb = rgb * (1.0 - snow_flecks[:, :, None] * 0.78) + np.array([0.82, 0.84, 0.88]) * (snow_flecks[:, :, None] * 0.78)
    h_fur = 0.50 + 0.26 * curl_a + 0.22 * curl_b + (fine - 0.5) * 0.14
    r_fur = np.clip(0.93 - 0.06 * tips + (fine - 0.5) * 0.05, 0.78, 0.98)
    build_pbr_shader("DogFur_GPT", rgb, r_fur, h_fur, metal=0.0, normal_strength=0.75, bump_scale=7.5, spec=0.18)

    # 4. Chunky Ribbed Dark Crimson Knit Wool Scarf (1024x1024)
    rng = np.random.default_rng(19837)
    fine = rng.random((n, n)).astype(np.float32)
    cloud = fbm_grid(u, v, 19838)
    base_scarf = np.array([0.31, 0.064, 0.052], dtype=np.float32)
    rgb = np.broadcast_to(base_scarf, (n, n, 3)).copy()
    rib = np.sin(v * 44 * math.tau)
    loop_u = np.sin((u * 92 + np.abs((v * 44) % 1.0 - 0.5) * 2.2) * math.tau)
    knit = 0.58 * rib + 0.42 * loop_u
    rgb *= (0.88 + 0.24 * knit + cloud * 0.12 + (fine - 0.5) * 0.10)[:, :, None]
    fuzz = np.clip(knit, 0.0, 1.0)
    rgb += np.array([0.055, 0.020, 0.018]) * fuzz[:, :, None]
    h_scarf = 0.50 + 0.30 * rib + 0.20 * loop_u + (fine - 0.5) * 0.06
    r_scarf = np.clip(0.94 + (fine - 0.5) * 0.04, 0.86, 0.99)
    build_pbr_shader("RedScarf_GPT", rgb, r_scarf, h_scarf, metal=0.0, normal_strength=0.78, bump_scale=7.0, spec=0.16)

    # 5. Baggy Charcoal-Navy Heavy Winter Trousers (512x512 — lifted slightly so folds read clearly!)
    n5 = 512
    yy5, xx5 = np.mgrid[0:n5, 0:n5].astype(np.float32)
    u5, v5 = xx5 / n5, yy5 / n5
    rng = np.random.default_rng(19839)
    fine5 = rng.random((n5, n5)).astype(np.float32)
    cloud5 = fbm_grid(u5, v5, 19840)
    base_pants = np.array([0.092, 0.104, 0.132], dtype=np.float32)
    rgb = np.broadcast_to(base_pants, (n5, n5, 3)).copy()
    weave5 = np.sin(u5 * 160 * math.tau) * 0.022 + np.sin(v5 * 160 * math.tau) * 0.022
    folds = np.sin((u5 * 7 + v5 * 4 + cloud5 * 1.6) * math.tau) * 0.06
    rgb *= (1.0 + weave5 + folds + cloud5 * 0.14 + (fine5 - 0.5) * 0.07)[:, :, None]
    low_frost = np.clip((0.25 - v5) * 2.2, 0.0, 1.0) * np.clip(cloud5 + 0.4, 0.0, 1.0) * 0.22
    rgb = rgb * (1.0 - low_frost[:, :, None]) + np.array([0.58, 0.60, 0.64]) * low_frost[:, :, None]
    h_pants = 0.50 + folds * 3.0 + weave5 * 3.0 + (fine5 - 0.5) * 0.05
    r_pants = np.clip(0.92 + (fine5 - 0.5) * 0.05, 0.82, 0.98)
    build_pbr_shader("NavyPants_GPT", rgb, r_pants, h_pants, metal=0.0, normal_strength=0.48, bump_scale=5.0, spec=0.18)

    # 6. Khaki Cloth Puttees / Leg Wraps (512x512)
    rng = np.random.default_rng(19841)
    fine5 = rng.random((n5, n5)).astype(np.float32)
    cloud5 = fbm_grid(u5, v5, 19842)
    base_puttee = np.array([0.37, 0.31, 0.21], dtype=np.float32)
    rgb = np.broadcast_to(base_puttee, (n5, n5, 3)).copy()
    wrap_diag = np.sin((v5 * 14.0 + u5 * 1.4) * math.tau)
    linen = np.sin(u5 * 130 * math.tau) * 0.025 + np.sin(v5 * 130 * math.tau) * 0.025
    rgb *= (0.90 + 0.15 * wrap_diag + linen + cloud5 * 0.12 + (fine5 - 0.5) * 0.08)[:, :, None]
    h_puttee = 0.50 + 0.26 * wrap_diag + linen * 2.5 + (fine5 - 0.5) * 0.05
    r_puttee = np.clip(0.93 + (fine5 - 0.5) * 0.04, 0.84, 0.98)
    build_pbr_shader("KhakiPuttee_GPT", rgb, r_puttee, h_puttee, metal=0.0, normal_strength=0.58, bump_scale=6.0, spec=0.16)

    # 7. Worn Dark Brown Lace-Up Boot Leather with Snow Dust (512x512)
    rng = np.random.default_rng(19843)
    fine5 = rng.random((n5, n5)).astype(np.float32)
    cloud5 = fbm_grid(u5, v5, 19844)
    base_boot = np.array([0.135, 0.082, 0.054], dtype=np.float32)
    rgb = np.broadcast_to(base_boot, (n5, n5, 3)).copy()
    pebble = np.sin(u5 * 85 * math.tau + cloud5 * 2.5) * np.cos(v5 * 85 * math.tau - cloud5 * 2.5)
    scuff = np.clip(cloud5 + (fine5 - 0.5) * 0.35 - 0.25, 0.0, 1.0)
    rgb *= (1.0 + cloud5 * 0.16 + pebble * 0.05 + (fine5 - 0.5) * 0.07)[:, :, None]
    rgb += np.array([0.075, 0.052, 0.034]) * scuff[:, :, None]
    boot_snow = np.clip((0.30 - v5) * 3.0, 0.0, 1.0) * np.clip(cloud5 + 0.35 + (fine5 - 0.5) * 0.5, 0.0, 1.0) * 0.52
    rgb = rgb * (1.0 - boot_snow[:, :, None]) + np.array([0.68, 0.70, 0.74]) * boot_snow[:, :, None]
    h_boot = 0.50 + pebble * 0.08 + cloud5 * 0.09 + boot_snow * 0.18
    r_boot = np.clip(0.56 - 0.08 * scuff + 0.30 * boot_snow + (fine5 - 0.5) * 0.07, 0.36, 0.94)
    build_pbr_shader("BootLeather_GPT", rgb, r_boot, h_boot, metal=0.0, normal_strength=0.48, bump_scale=5.0, spec=0.32)

    # 8. Chestnut Belt & Sling Leather (512x512)
    rng = np.random.default_rng(19845)
    fine5 = rng.random((n5, n5)).astype(np.float32)
    cloud5 = fbm_grid(u5, v5, 19846)
    base_belt = np.array([0.18, 0.095, 0.052], dtype=np.float32)
    rgb = np.broadcast_to(base_belt, (n5, n5, 3)).copy()
    rgb *= (1.0 + cloud5 * 0.15 + (fine5 - 0.5) * 0.07)[:, :, None]
    h_belt = 0.50 + cloud5 * 0.07 + (fine5 - 0.5) * 0.05
    r_belt = np.clip(0.52 + (fine5 - 0.5) * 0.08 - cloud5 * 0.06, 0.34, 0.72)
    build_pbr_shader("BeltLeather_GPT", rgb, r_belt, h_belt, metal=0.0, normal_strength=0.38, bump_scale=4.0, spec=0.35)

    # 9. Weathered Khaki Canvas Pouch & Basket Shoulder Straps (512x512)
    rng = np.random.default_rng(19847)
    fine5 = rng.random((n5, n5)).astype(np.float32)
    cloud5 = fbm_grid(u5, v5, 19848)
    base_canv = np.array([0.34, 0.26, 0.17], dtype=np.float32)
    rgb = np.broadcast_to(base_canv, (n5, n5, 3)).copy()
    cweave = np.sin(u5 * 145 * math.tau) * 0.03 + np.sin(v5 * 145 * math.tau) * 0.03
    rgb *= (0.94 + cweave + cloud5 * 0.18 + (fine5 - 0.5) * 0.08)[:, :, None]
    h_canv = 0.50 + cweave * 3.0 + cloud5 * 0.06
    r_canv = np.clip(0.88 + (fine5 - 0.5) * 0.06, 0.76, 0.96)
    build_pbr_shader("CanvasPouch_GPT", rgb, r_canv, h_canv, metal=0.0, normal_strength=0.45, bump_scale=5.0, spec=0.20)

    # 10. Dark Brown Chunky Knit Winter Gloves (512x512)
    rng = np.random.default_rng(19849)
    fine5 = rng.random((n5, n5)).astype(np.float32)
    cloud5 = fbm_grid(u5, v5, 19850)
    base_glove = np.array([0.155, 0.098, 0.068], dtype=np.float32)
    rgb = np.broadcast_to(base_glove, (n5, n5, 3)).copy()
    gknit = np.sin(u5 * 72 * math.tau) * np.cos(v5 * 72 * math.tau)
    rgb *= (0.90 + 0.16 * gknit + cloud5 * 0.10 + (fine5 - 0.5) * 0.09)[:, :, None]
    h_glove = 0.50 + 0.22 * gknit + (fine5 - 0.5) * 0.07
    r_glove = np.clip(0.92 + (fine5 - 0.5) * 0.05, 0.84, 0.98)
    build_pbr_shader("KnitGlove_GPT", rgb, r_glove, h_glove, metal=0.0, normal_strength=0.55, bump_scale=6.0, spec=0.18)

    # 11. Woven Split-Bamboo Back Basket (1024x1024 — warmer honey tan with sharp weave crevices!)
    rng = np.random.default_rng(19851)
    fine = rng.random((n, n)).astype(np.float32)
    cloud = fbm_grid(u, v, 19852)
    base_bam = np.array([0.55, 0.42, 0.24], dtype=np.float32)
    rgb = np.broadcast_to(base_bam, (n, n, 3)).copy()
    sx = np.sin(u * 28 * math.tau)
    sy = np.sin(v * 20 * math.tau)
    checker = ((np.floor(u * 28) + np.floor(v * 20)) % 2) * 2.0 - 1.0
    slat = np.where(checker > 0, np.abs(sy) ** 0.55, np.abs(sx) ** 0.55)
    gap = np.clip((1.0 - np.abs(sx)) ** 3.5 + (1.0 - np.abs(sy)) ** 3.5, 0.0, 1.0)
    grain_b = np.sin(u * 240 * math.tau) * 0.028
    rgb *= (0.74 + 0.34 * slat - 0.30 * gap + grain_b + cloud * 0.11 + (fine - 0.5) * 0.06)[:, :, None]
    h_bam = 0.45 + 0.40 * slat - 0.32 * gap + grain_b
    r_bam = np.clip(0.76 - 0.08 * slat + 0.14 * gap + (fine - 0.5) * 0.05, 0.58, 0.95)
    build_pbr_shader("WovenBamboo_GPT", rgb, r_bam, h_bam, metal=0.0, normal_strength=0.78, bump_scale=8.0, spec=0.25)

    # 12. Carved Walnut Gunstock & Blued Gunsteel (512x512)
    rng = np.random.default_rng(19853)
    fine5 = rng.random((n5, n5)).astype(np.float32)
    cloud5 = fbm_grid(u5, v5, 19854)
    base_wal = np.array([0.23, 0.11, 0.052], dtype=np.float32)
    rgb = np.broadcast_to(base_wal, (n5, n5, 3)).copy()
    wgrain = np.sin(v5 * 58 * math.tau + np.sin(u5 * 10 * math.tau) * 2.4 + cloud5 * 3.0)
    rgb *= (0.90 + 0.18 * wgrain + cloud5 * 0.12 + (fine5 - 0.5) * 0.05)[:, :, None]
    h_wal = 0.50 + 0.10 * wgrain
    r_wal = np.clip(0.46 - 0.06 * wgrain + (fine5 - 0.5) * 0.05, 0.32, 0.62)
    build_pbr_shader("GunWalnut_GPT", rgb, r_wal, h_wal, metal=0.0, normal_strength=0.35, bump_scale=4.0, spec=0.40)

    base_stl = np.array([0.105, 0.118, 0.135], dtype=np.float32)
    rgb = np.broadcast_to(base_stl, (n5, n5, 3)).copy()
    brush = np.sin(v5 * 140 * math.tau) * 0.03 + cloud5 * 0.10 + (fine5 - 0.5) * 0.06
    rgb *= (1.0 + brush)[:, :, None]
    h_stl = 0.50 + brush * 0.4
    r_stl = np.clip(0.34 + (fine5 - 0.5) * 0.06 - cloud5 * 0.05, 0.20, 0.52)
    build_pbr_shader("GunSteel_GPT", rgb, r_stl, h_stl, metal=0.86, normal_strength=0.28, bump_scale=3.0, spec=0.55)

    # Plain PBR materials
    make_plain_mat("AntiqueBrass", (0.58, 0.42, 0.16), rough=0.34, metal=0.86, spec=0.55)
    make_plain_mat("StarRedEnamel", (0.46, 0.058, 0.042), rough=0.36, metal=0.10, spec=0.45)
    make_plain_mat("ShellRed", (0.46, 0.078, 0.065), rough=0.48, metal=0.0, spec=0.35)
    make_plain_mat("BrightSteel", (0.56, 0.58, 0.60), rough=0.28, metal=0.88, spec=0.55)
    make_plain_mat("BootSole", (0.048, 0.044, 0.042), rough=0.86, metal=0.0, spec=0.18)
    make_plain_mat("BootLace", (0.095, 0.062, 0.042), rough=0.84, metal=0.0, spec=0.20)
    make_plain_mat("SkinEyelid", (0.44, 0.27, 0.19), rough=0.62, metal=0.0, spec=0.28)
    make_plain_mat("DarkBrowHair", (0.030, 0.024, 0.020), rough=0.78, metal=0.0, spec=0.18)
    make_plain_mat("EyeSclera", (0.74, 0.70, 0.66), rough=0.14, metal=0.0, spec=0.65)
    make_plain_mat("EyeIris", (0.042, 0.024, 0.015), rough=0.08, metal=0.0, spec=0.85)
    make_plain_mat("EyePupil", (0.005, 0.004, 0.004), rough=0.04, metal=0.0, spec=0.90)
    make_plain_mat("StudioFloor", (0.24, 0.26, 0.29), rough=0.88, metal=0.0, spec=0.15)


# ---------------------------------------------------------------------------
# Mesh helpers
# ---------------------------------------------------------------------------

def finalize_mesh(obj, mat, parent_obj=None, smooth=True, bevel=0.0, subsurf=0):
    if mat is not None:
        if len(obj.data.materials) == 0:
            obj.data.materials.append(mat)
        else:
            obj.data.materials[0] = mat
    bpy.context.view_layer.objects.active = obj
    if bevel > 0.0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    if subsurf > 0:
        mod = obj.modifiers.new("Subsurf", "SUBSURF")
        mod.levels = subsurf
        mod.render_levels = subsurf
        bpy.ops.object.modifier_apply(modifier=mod.name)
    for poly in obj.data.polygons:
        poly.use_smooth = smooth
    return set_parent_keep(obj, parent_obj)


def make_grid_surface(name, grid_pts_game, grid_uvs, mat, parent_obj=None, wrap_u=True, cap_bot=False, cap_top=False, subsurf=0):
    m = len(grid_pts_game)
    n = len(grid_pts_game[0])
    verts = []
    uvs = []
    for j in range(m):
        for i in range(n):
            verts.append(P(grid_pts_game[j][i]))
            uvs.append(grid_uvs[j][i])
    faces = []
    u_lim = n if wrap_u else n - 1
    for j in range(m - 1):
        for i in range(u_lim):
            ni = (i + 1) % n
            faces.append((j * n + i, j * n + ni, (j + 1) * n + ni, (j + 1) * n + i))
    if cap_bot and wrap_u:
        cb = sum((Vector(verts[i]) for i in range(n)), Vector()) / n
        idx_b = len(verts)
        verts.append(cb)
        uvs.append((0.5, 0.0))
        for i in range(n):
            ni = (i + 1) % n
            faces.append((idx_b, ni, i))
    if cap_top and wrap_u:
        base = (m - 1) * n
        ct = sum((Vector(verts[base + i]) for i in range(n)), Vector()) / n
        idx_t = len(verts)
        verts.append(ct)
        uvs.append((0.5, 1.0))
        for i in range(n):
            ni = (i + 1) % n
            faces.append((idx_t, base + i, base + ni))

    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)

    uv_layer = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            uv_layer.data[li].uv = uvs[vi]

    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()

    return finalize_mesh(obj, mat, parent_obj, smooth=True, subsurf=subsurf)


def make_box(name, pos, size, mat, parent_obj=None, bevel=0.006, rot_game=(0, 0, 0), smooth=False):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=P(pos))
    o = bpy.context.object
    o.name = name
    o.dimensions = (size[0], size[2], size[1])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.rotation_euler = (rot_game[0], -rot_game[2], rot_game[1])
    uv = o.data.uv_layers.active
    for face in o.data.polygons:
        axis = max(range(3), key=lambda k: abs(face.normal[k]))
        axes = [k for k in range(3) if k != axis]
        for li in face.loop_indices:
            co = o.data.vertices[o.data.loops[li].vertex_index].co
            uv.data[li].uv = (co[axes[0]] * 1.8 + 0.5, co[axes[1]] * 1.8 + 0.5)
    return finalize_mesh(o, mat, parent_obj, smooth=smooth, bevel=bevel)


def make_cyl(name, a, b, r1, mat, parent_obj=None, r2=None, verts=16):
    pa, pb = P(a), P(b)
    v = pb - pa
    bpy.ops.mesh.primitive_cone_add(
        vertices=verts,
        radius1=r1,
        radius2=r1 if r2 is None else r2,
        depth=max(v.length, 1e-4),
        location=(pa + pb) * 0.5,
    )
    o = bpy.context.object
    o.name = name
    o.rotation_euler = v.to_track_quat("Z", "Y").to_euler()
    return finalize_mesh(o, mat, parent_obj, smooth=True)


def make_sphere(name, pos, scale, mat, parent_obj=None, seg=20, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, radius=1.0, location=P(pos))
    o = bpy.context.object
    o.name = name
    o.scale = (scale[0], scale[2], scale[1])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finalize_mesh(o, mat, parent_obj, smooth=True)


def make_tube(name, pts_game, radii, mat, parent_obj=None, n=14, cap=True, uv_v_scale=1.0, rib_amp=0.0, rib_freq=24.0):
    pts = [P(p) for p in pts_game]
    m = len(pts)
    grid = []
    uvs = []
    for j, co in enumerate(pts):
        d = pts[min(j + 1, m - 1)] - pts[max(0, j - 1)]
        if d.length < 1e-6:
            d = Vector((0, 0, 1))
        d.normalize()
        ref = Vector((1, 0, 0)) if abs(d.x) < 0.88 else Vector((0, 1, 0))
        u_ax = d.cross(ref).normalized()
        v_ax = d.cross(u_ax).normalized()
        t = j / max(1, m - 1)
        row = []
        uv_row = []
        for i in range(n):
            a = math.tau * i / n
            r = radii[j] * (1.0 + rib_amp * math.sin(t * rib_freq * math.tau + a * 2.0))
            pt = co + (u_ax * math.cos(a) + v_ax * math.sin(a)) * r
            row.append((pt.x, pt.z, -pt.y))
            uv_row.append((i / n, t * uv_v_scale))
        grid.append(row)
        uvs.append(uv_row)
    return make_grid_surface(name, grid, uvs, mat, parent_obj, wrap_u=True, cap_bot=cap, cap_top=cap)


def make_star_5(name, pos, outer_r, inner_r, depth, mat, parent_obj=None):
    cx, cy, cz = pos
    verts = [P((cx, cy, cz + depth * 0.95)), P((cx, cy, cz - depth * 0.35))]
    for k in range(10):
        ang = math.pi * 0.5 + k * math.pi / 5.0
        r = outer_r if k % 2 == 0 else inner_r
        px = cx + math.cos(ang) * r
        py = cy + math.sin(ang) * r
        verts.append(P((px, py, cz + depth * 0.35)))
        verts.append(P((px, py, cz - depth * 0.35)))
    faces = []
    for k in range(10):
        nk = (k + 1) % 10
        f0, b0 = 2 + 2 * k, 3 + 2 * k
        f1, b1 = 2 + 2 * nk, 3 + 2 * nk
        faces.append((0, f0, f1))
        faces.append((1, b1, b0))
        faces.append((f0, b0, b1, f1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return finalize_mesh(obj, mat, parent_obj, smooth=False)


# ---------------------------------------------------------------------------
# 1. Sculpted Realistic Male Head with Hooded Eyelids & Exposed Neck/Jaw!
# ---------------------------------------------------------------------------

def build_head_gpt(root):
    """High-res anatomically sculpted male head (elevated cleanly above scarf so neck & square jaw show!)."""
    y_bot = 1.520
    y_top = 1.885
    m = 46
    n = 56
    grid = []
    uvs = []

    # Refined realistic jawline & tapered chin profile (less boxy, more masculine oval-square!)
    profile_keys = [
        (0.00, -0.008, 0.066, 0.066),
        (0.11, -0.004, 0.058, 0.060),
        (0.20,  0.000, 0.056, 0.062),  # sturdy visible neck emerging from red scarf!
        (0.24,  0.020, 0.054, 0.078),  # crisp chin underside
        (0.30,  0.014, 0.068, 0.092),  # tapered masculine jaw
        (0.40,  0.008, 0.080, 0.102),  # lower cheek / mouth
        (0.50,  0.002, 0.085, 0.106),  # zygomatic cheekbone / eyes
        (0.62, -0.002, 0.085, 0.108),  # brow ridge / forehead
        (0.76, -0.008, 0.082, 0.105),  # upper forehead
        (0.88, -0.012, 0.066, 0.084),  # upper cranium
        (0.96, -0.012, 0.034, 0.042),
        (1.00, -0.012, 0.006, 0.007),
    ]

    def interp_profile(v):
        for k in range(len(profile_keys) - 1):
            v0, z0, rx0, rz0 = profile_keys[k]
            v1, z1, rx1, rz1 = profile_keys[k + 1]
            if v <= v1 or k == len(profile_keys) - 2:
                t = max(0.0, min(1.0, (v - v0) / max(1e-6, v1 - v0)))
                s = t * t * (3.0 - 2.0 * t)
                return (
                    z0 + (z1 - z0) * s,
                    rx0 + (rx1 - rx0) * s,
                    rz0 + (rz1 - rz0) * s,
                )
        return profile_keys[-1][1:]

    for j in range(m):
        v = j / (m - 1)
        y = y_bot + (y_top - y_bot) * v
        cz, rx, rz = interp_profile(v)
        row = []
        uv_row = []
        for i in range(n):
            u = i / n
            ang = (u - 0.50) * math.tau
            sx = math.sin(ang)
            sz = math.cos(ang)

            x = rx * sx
            z = cz + rz * sz

            if sz > 0.0:
                du = u - 0.50

                # 1. Defined masculine chin & subtle jaw angle
                chin_bump = math.exp(-((du / 0.038) ** 2 + ((v - 0.280) / 0.036) ** 2))
                jaw_corner = math.exp(-(((abs(du) - 0.135) / 0.045) ** 2 + ((v - 0.335) / 0.048) ** 2))
                z += 0.015 * chin_bump
                x += (1.0 if du >= 0 else -1.0) * 0.005 * jaw_corner

                # 2. Strong brow ridge & supraorbital arch
                brow_ridge = math.exp(-((v - 0.568) / 0.028) ** 2) * math.exp(-((du / 0.125) ** 2))
                z += 0.013 * brow_ridge

                # 3. Deep recessed eye sockets
                socket_r = math.exp(-(((du + 0.055) / 0.032) ** 2 + ((v - 0.525) / 0.025) ** 2))
                socket_l = math.exp(-(((du - 0.055) / 0.032) ** 2 + ((v - 0.525) / 0.025) ** 2))
                z -= 0.018 * (socket_r + socket_l)

                # 4. High rugged cheekbones
                cheek_r = math.exp(-(((du + 0.092) / 0.042) ** 2 + ((v - 0.462) / 0.038) ** 2))
                cheek_l = math.exp(-(((du - 0.092) / 0.042) ** 2 + ((v - 0.462) / 0.038) ** 2))
                z += 0.009 * (cheek_r + cheek_l)
                x += (1.0 if du >= 0 else -1.0) * 0.004 * (cheek_r + cheek_l)

                # 5. Subtle cheek hollow
                hol_r = math.exp(-(((du + 0.108) / 0.034) ** 2 + ((v - 0.388) / 0.038) ** 2))
                hol_l = math.exp(-(((du - 0.108) / 0.034) ** 2 + ((v - 0.388) / 0.038) ** 2))
                z -= 0.005 * (hol_r + hol_l)

                # 6. Sculpted masculine nose bridge, nasal tip & nostril wings
                nose_bridge = math.exp(-((du / 0.016) ** 2)) * math.exp(-(((v - 0.485) / 0.050) ** 2))
                nose_tip = math.exp(-(((du / 0.019) ** 2) + ((v - 0.440) / 0.023) ** 2))
                ala_r = math.exp(-(((du + 0.021) / 0.012) ** 2 + ((v - 0.432) / 0.015) ** 2))
                ala_l = math.exp(-(((du - 0.021) / 0.012) ** 2 + ((v - 0.432) / 0.015) ** 2))
                z += 0.020 * nose_bridge + 0.018 * nose_tip + 0.009 * (ala_r + ala_l)
                under_n = math.exp(-(((du / 0.024) ** 2) + ((v - 0.408) / 0.012) ** 2))
                z -= 0.007 * under_n

                # 7. Sculpted upper & lower lips + parting crease
                lip_u = math.exp(-(((du / 0.033) ** 2) + ((v - 0.366) / 0.010) ** 2))
                lip_l = math.exp(-(((du / 0.029) ** 2) + ((v - 0.344) / 0.011) ** 2))
                mouth_c = math.exp(-(((du / 0.034) ** 2) + ((v - 0.355) / 0.004) ** 2))
                z += 0.009 * lip_u + 0.0085 * lip_l - 0.007 * mouth_c

                # 8. Subtle Adam's apple & sternocleidomastoid on visible neck!
                adam = math.exp(-(((du / 0.022) ** 2) + ((v - 0.145) / 0.032) ** 2))
                z += 0.005 * adam

            row.append((x, y, z))
            uv_row.append((u, v))
        grid.append(row)
        uvs.append(uv_row)

    head_mesh = make_grid_surface(
        "Head_Sculpt", grid, uvs, MATS["Face_ChenDashan"], root, wrap_u=True, cap_bot=True, cap_top=True
    )

    # Recessed realistic eyeballs + properly opened sculpted almond eyelids + 3D dark eyebrows!
    eye_y = y_bot + (y_top - y_bot) * 0.525  # ~1.7116
    lid_mat = MATS["SkinEyelid"]
    brow_mat = MATS["DarkBrowHair"]
    for side in (-1, 1):
        ex = side * 0.0305
        ez = 0.0835  # Recessed inside orbital socket
        # Almond-proportioned sclera
        make_sphere(f"Eye_Sclera_{'R' if side < 0 else 'L'}", (ex, eye_y, ez), (0.0114, 0.0088, 0.0102), MATS["EyeSclera"], root, 16, 12)
        # Clear dark-brown iris protruding smoothly on cornea surface
        make_sphere(f"Eye_Iris_{'R' if side < 0 else 'L'}", (ex, eye_y, ez + 0.0074), (0.0060, 0.0060, 0.0040), MATS["EyeIris"], root, 14, 10)
        make_sphere(f"Eye_Pupil_{'R' if side < 0 else 'L'}", (ex, eye_y, ez + 0.0102), (0.0029, 0.0029, 0.0018), MATS["EyePupil"], root, 12, 8)

        # Upper eyelid fold — cleanly arched just grazing top of iris for calm resolute gaze!
        u_lid_pts = [
            (ex - side * 0.0135, eye_y + 0.0010, ez + 0.0064),
            (ex - side * 0.0055, eye_y + 0.0065, ez + 0.0108),
            (ex + side * 0.0055, eye_y + 0.0062, ez + 0.0106),
            (ex + side * 0.0135, eye_y + 0.0006, ez + 0.0060),
        ]
        make_tube(f"UpperEyelid_{'R' if side < 0 else 'L'}", u_lid_pts, [0.0018, 0.0029, 0.0028, 0.0017], lid_mat, root, n=10)
        # Subtle dark upper lash line just under upper eyelid
        lash_pts = [(p[0], p[1] - 0.0018, p[2] + 0.0009) for p in u_lid_pts]
        make_tube(f"UpperLash_{'R' if side < 0 else 'L'}", lash_pts, [0.0008, 0.0012, 0.0012, 0.0008], brow_mat, root, n=6)

        # Lower eyelid rim — cleanly BELOW iris bottom
        l_lid_pts = [
            (ex - side * 0.0125, eye_y - 0.0010, ez + 0.0060),
            (ex - side * 0.0050, eye_y - 0.0068, ez + 0.0099),
            (ex + side * 0.0050, eye_y - 0.0066, ez + 0.0097),
            (ex + side * 0.0125, eye_y - 0.0012, ez + 0.0058),
        ]
        make_tube(f"LowerEyelid_{'R' if side < 0 else 'L'}", l_lid_pts, [0.0014, 0.0021, 0.0021, 0.0014], lid_mat, root, n=8)

        # Sculpted 3D thick straight masculine eyebrow sitting cleanly flush along the entire brow ridge!
        brow_pts = [
            (ex - side * 0.0175, eye_y + 0.0155, ez + 0.0225),
            (ex - side * 0.0055, eye_y + 0.0185, ez + 0.0235),
            (ex + side * 0.0075, eye_y + 0.0182, ez + 0.0205),
            (ex + side * 0.0185, eye_y + 0.0150, ez + 0.0145),
        ]
        make_tube(f"Brow3D_{'R' if side < 0 else 'L'}", brow_pts, [0.0036, 0.0044, 0.0038, 0.0024], brow_mat, root, n=8)

    # Subtle ears tucked neatly beside Ushanka earflaps
    for side in (-1, 1):
        make_sphere(
            f"Ear_{'R' if side < 0 else 'L'}",
            (side * 0.085, y_bot + (y_top - y_bot) * 0.48, -0.006),
            (0.011, 0.026, 0.017),
            MATS["Face_ChenDashan"],
            root,
            12,
            8,
        )

    return head_mesh


# ---------------------------------------------------------------------------
# 2. Plush Dog-Fur Ushanka (No Center Seam, No Crown Peek Under Visor!)
# ---------------------------------------------------------------------------

def make_fuzzy_fur_mesh(name, grid_pts, grid_uvs, mat, parent_obj, clump_amp=0.009, seed=101, cap_bot=True, cap_top=True):
    obj = make_grid_surface(name, grid_pts, grid_uvs, mat, parent_obj, wrap_u=True, cap_bot=cap_bot, cap_top=cap_top)
    me = obj.data
    rng = random.Random(seed)
    waves = [(rng.uniform(22, 48), rng.uniform(22, 48), rng.uniform(22, 48), rng.uniform(0, 6.28)) for _ in range(7)]
    for v in me.vertices:
        co = v.co
        nrm = v.normal
        disp = 0.0
        for fx, fy, fz, ph in waves:
            disp += math.sin(co.x * fx + co.y * fy + ph) * math.cos(co.z * fz - ph * 0.7)
        disp = (disp / len(waves)) * clump_amp + rng.uniform(-0.22, 0.22) * clump_amp
        v.co = co + nrm * disp
    me.update()
    return obj


def build_ushanka_gpt(root):
    """Authentic 1983 dog-fur Lei Feng Ushanka shifted cleanly to match elevated sculpted head."""
    dy = 0.032  # Matches head elevation above scarf!
    hat = make_empty("Ushanka_Pivot", (0, 1.74 + dy, -0.005), root)

    # 1. Domed olive-green quilted canvas crown (starts at 1.750 + dy so zero green peeks under front visor!)
    m_c, n_c = 16, 32
    crown_grid, crown_uv = [], []
    crown_prof = [
        (1.742 + dy, -0.012, 0.095, 0.112),
        (1.785 + dy, -0.014, 0.102, 0.118),
        (1.832 + dy, -0.015, 0.094, 0.110),
        (1.868 + dy, -0.015, 0.072, 0.084),
        (1.888 + dy, -0.015, 0.034, 0.040),
        (1.896 + dy, -0.015, 0.006, 0.007),
    ]
    for j in range(m_c):
        t = j / (m_c - 1)
        idx_f = t * (len(crown_prof) - 1)
        k = min(len(crown_prof) - 2, int(idx_f))
        f = idx_f - k
        y = crown_prof[k][0] + (crown_prof[k + 1][0] - crown_prof[k][0]) * f
        cz = crown_prof[k][1] + (crown_prof[k + 1][1] - crown_prof[k][1]) * f
        rx = crown_prof[k][2] + (crown_prof[k + 1][2] - crown_prof[k][2]) * f
        rz = crown_prof[k][3] + (crown_prof[k + 1][3] - crown_prof[k][3]) * f
        row, uvr = [], []
        for i in range(n_c):
            a = math.tau * i / n_c
            seam = 1.0 - 0.016 * (abs(math.sin(a * 2.0)) ** 10)
            row.append((rx * seam * math.cos(a), y, cz + rz * seam * math.sin(a)))
            uvr.append((i / n_c, t))
        crown_grid.append(row)
        crown_uv.append(uvr)
    make_grid_surface("Hat_Crown", crown_grid, crown_uv, MATS["MilitaryCoat_GPT"], hat, wrap_u=True, cap_bot=True, cap_top=True)

    # 2. Thick curved front dog-fur visor (UV seam rotated to BACK hidden side -> zero front stripe!)
    m_v, n_v = 18, 36
    visor_grid, visor_uv = [], []
    for j in range(m_v):
        v = j / (m_v - 1)  # sits cleanly at 1.725+dy (~1.757, right above eyebrows!) up to 1.895
        y = (1.722 + dy) + v * 0.142
        bulge_v = math.sin(v * math.pi) ** 0.52
        row, uvr = [], []
        for i in range(n_v):
            u = i / n_v
            # Offset a by +pi so u=0/1 seam is on the BACK (hidden) side against the crown, NOT front center!
            a = (u + 0.5) * math.tau
            ang_front = math.sin(a) * 1.02
            thick = (0.028 + 0.022 * bulge_v) * (0.5 + 0.5 * math.cos(a))
            width_scale = 1.0 - 0.10 * (v ** 1.3)
            ang_s = ang_front * width_scale
            r_base = 0.104 + thick
            x = r_base * math.sin(ang_s) * 0.95
            z = -0.008 + r_base * math.cos(ang_s) * 1.10
            y_cur = y - 0.011 * (math.sin(a) ** 2) * v
            row.append((x, y_cur, z))
            # Smooth planar-like front UV mapping (u proportional to x, v proportional to y) -> ZERO vertical pinch!
            uvr.append((x * 3.8 + 0.5, v * 1.2))
        visor_grid.append(row)
        visor_uv.append(uvr)
    make_fuzzy_fur_mesh("Hat_FrontFur", visor_grid, visor_uv, MATS["DogFur_GPT"], hat, clump_amp=0.0095, seed=201)

    # 3. Fluffy cheek-hugging earflaps (tighter and slightly shorter so jaw & cheekbones frame cleanly!)
    for side in (-1, 1):
        m_e, n_e = 18, 24
        ef_grid, ef_uv = [], []
        for j in range(m_e):
            v = j / (m_e - 1)
            y = (1.600 + dy) + v * 0.205
            bulge = math.sin(v * math.pi) ** 0.45
            cx = side * (0.098 + 0.017 * (1.0 - v * 0.55) + 0.007 * math.sin(v * math.pi))
            cz = -0.008 + 0.012 * (1.0 - v)
            rx = (0.024 + 0.020 * bulge)
            rz = (0.042 + 0.026 * bulge)
            row, uvr = [], []
            for i in range(n_e):
                a = math.tau * i / n_e
                row.append((cx + rx * math.cos(a), y, cz + rz * math.sin(a)))
                uvr.append((i / n_e * 1.5, v * 1.5))
            ef_grid.append(row)
            ef_uv.append(uvr)
        make_fuzzy_fur_mesh(
            f"Hat_EarFlap_{'R' if side < 0 else 'L'}",
            ef_grid,
            ef_uv,
            MATS["DogFur_GPT"],
            hat,
            clump_amp=0.010,
            seed=210 + side,
        )

    # 4. Fur nape band wrapping around back of skull
    m_b, n_b = 14, 28
    back_grid, back_uv = [], []
    for j in range(m_b):
        v = j / (m_b - 1)
        y = (1.668 + dy) + v * 0.118
        bulge_v = math.sin(v * math.pi) ** 0.50
        row, uvr = [], []
        for i in range(n_b):
            u = i / n_b
            a = (u + 0.5) * math.tau
            ang_back = math.pi + math.sin(a) * 1.15
            thick = (0.024 + 0.018 * bulge_v) * (0.5 + 0.5 * math.cos(a))
            r_b = 0.098 + thick
            x = r_b * math.sin(ang_back) * 0.96
            z = -0.010 + r_b * math.cos(ang_back) * 1.06
            row.append((x, y, z))
            uvr.append((x * 3.8 + 0.5, v * 1.2))
        back_grid.append(row)
        back_uv.append(uvr)
    make_fuzzy_fur_mesh("Hat_BackFur", back_grid, back_uv, MATS["DogFur_GPT"], hat, clump_amp=0.0085, seed=222)

    # 5. Crisp beveled 3D 5-pointed Red Star Badge centered on front fur visor!
    make_star_5("Hat_RedStar", (0.0, 1.798 + dy, 0.163), 0.026, 0.0105, 0.010, MATS["StarRedEnamel"], hat)


# ---------------------------------------------------------------------------
# 3. Chunky Red Knit Wool Scarf (Sits snugly at collarbone -> exposes neck & jaw!)
# ---------------------------------------------------------------------------

def build_scarf_gpt(root):
    scarf_mat = MATS["RedScarf_GPT"]

    # Lowered slightly so neck (~1.555..1.61) and full square jawline are completely clear!
    coils = [
        (1.482,  0.14,  0.07, 0.128, 0.132, 0.040, 0.0),
        (1.520,  0.10, -0.05, 0.112, 0.118, 0.036, 1.4),
        (1.548,  0.05,  0.05, 0.098, 0.104, 0.027, 2.8),
    ]
    for idx, (yc, tx, tz, rx, rz, tr, ph) in enumerate(coils):
        n_ring = 44
        n_tube = 16
        grid, uvs = [], []
        for j in range(n_ring):
            t = j / n_ring
            a = t * math.tau
            wob_y = 0.010 * math.sin(a * 2.0 + ph) + 0.006 * math.cos(a * 3.0 - ph)
            wob_r = 1.0 + 0.050 * math.sin(a * 3.0 + ph)
            cx = rx * wob_r * math.cos(a)
            cz = 0.004 + rz * wob_r * math.sin(a)
            cy = yc + wob_y + cz * math.sin(tx) + cx * math.sin(tz)

            a_next = a + 0.02
            nx = rx * math.cos(a_next) - rx * math.cos(a)
            nz = rz * math.sin(a_next) - rz * math.sin(a)
            ny = 0.010 * (math.sin(a_next * 2.0 + ph) - math.sin(a * 2.0 + ph))
            tang = Vector((nx, ny, nz)).normalized()
            up_v = Vector((0, 1, 0))
            rad_v = tang.cross(up_v).normalized()
            binorm = rad_v.cross(tang).normalized()

            row, uvr = [], []
            for i in range(n_tube):
                b = math.tau * i / n_tube
                rib = 1.0 + 0.070 * math.sin(a * 22.0 + b * 2.0)
                rr = tr * rib
                offset = rad_v * (math.cos(b) * rr * 0.92) + binorm * (math.sin(b) * rr * 1.12)
                pt = Vector((cx, cy, cz)) + offset
                row.append((pt.x, pt.y, pt.z))
                uvr.append((t * 3.5, i / n_tube))
            grid.append(row)
            uvs.append(uvr)
        grid.append(grid[0])
        uvs.append([(3.5, i / n_tube) for i in range(n_tube)])
        make_grid_surface(f"Scarf_Coil_{idx}", grid, uvs, scarf_mat, root, wrap_u=True, cap_bot=False, cap_top=False)

    # Draped scarf tail hanging down character's RIGHT chest (-X)
    m_t, n_t = 20, 18
    tail_grid, tail_uv = [], []
    for j in range(m_t):
        v = j / (m_t - 1)
        y = 1.495 - v * 0.345
        cx = -0.102 - 0.016 * math.sin(v * math.pi * 0.85) + 0.008 * v
        cz = 0.142 + 0.036 * math.sin(v * math.pi * 0.72) + 0.012 * (1.0 - v)
        half_w = 0.042 + 0.014 * v
        half_t = 0.016 * (1.0 - 0.18 * v)
        row, uvr = [], []
        for i in range(n_t):
            a = math.tau * i / n_t
            pleat = 0.007 * math.sin(a * 3.0 + v * 4.0)
            lx = math.cos(a) * half_w
            lz = math.sin(a) * half_t + pleat
            rot_y = 0.28
            rx_p = cx + lx * math.cos(rot_y) + lz * math.sin(rot_y)
            rz_p = cz - lx * math.sin(rot_y) + lz * math.cos(rot_y)
            row.append((rx_p, y, rz_p))
            uvr.append((i / n_t, v * 2.2))
        tail_grid.append(row)
        tail_uv.append(uvr)
    make_grid_surface("Scarf_Tail", tail_grid, tail_uv, scarf_mat, root, wrap_u=True, cap_bot=True, cap_top=True)

    # 11 hanging yarn tassel fringes
    for k in range(11):
        fk = (k / 10.0) * 2.0 - 1.0
        rot_y = 0.28
        bx = -0.106 + fk * 0.050 * math.cos(rot_y)
        bz = 0.168 - fk * 0.050 * math.sin(rot_y) + 0.004 * math.sin(k * 1.9)
        tlen = 0.064 + 0.014 * math.sin(k * 2.7)
        sway_x = 0.005 * math.sin(k * 1.5)
        sway_z = 0.005 * math.cos(k * 2.1)
        make_cyl(
            f"Scarf_Fringe_{k}",
            (bx, 1.158, bz),
            (bx + sway_x, 1.158 - tlen, bz + sway_z),
            0.0046,
            scarf_mat,
            root,
            r2=0.0030,
            verts=6,
        )


# ---------------------------------------------------------------------------
# 4. 3D Quilted Military-Green Cotton Padded Jacket (Heroic Athletic Proportion!)
# ---------------------------------------------------------------------------

def build_jacket_gpt(root):
    coat = MATS["MilitaryCoat_GPT"]
    brass = MATS["AntiqueBrass"]

    # Shorter hip-length hem (y = 0.825) + higher belt waist (y = 1.045) -> longer athletic legs like GPT!
    m, n = 36, 48
    prof = [
        (0.820, -0.004, 0.236, 0.168, 0.008),  # flared bottom hem at upper hip
        (0.895, -0.002, 0.224, 0.162, 0.008),
        (0.975,  0.000, 0.206, 0.152, 0.006),
        (1.045,  0.002, 0.184, 0.138, 0.004),  # crisp cinched waist at belt!
        (1.115,  0.004, 0.206, 0.154, 0.012),  # blousing above belt
        (1.245,  0.006, 0.228, 0.164, 0.018),  # broad athletic chest
        (1.380,  0.004, 0.248, 0.162, 0.016),  # wide shoulder back & pectorals
        (1.472, -0.002, 0.226, 0.136, 0.006),  # shoulder yoke slope
        (1.515, -0.006, 0.130, 0.108, 0.000),  # rounded cotton collar base
        (1.540, -0.006, 0.090, 0.088, 0.000),
    ]

    def interp_p(t):
        idx_f = t * (len(prof) - 1)
        k = min(len(prof) - 2, int(idx_f))
        f = idx_f - k
        s = f * f * (3.0 - 2.0 * f)
        return tuple(prof[k][c] + (prof[k + 1][c] - prof[k][c]) * s for c in range(5))

    grid, uvs = [], []
    for j in range(m):
        v = j / (m - 1)
        y, cz, rx, rz, bulge = interp_p(v)
        belt_d = abs(y - 1.045)
        belt_pinch = math.exp(-((belt_d / 0.042) ** 2))
        row, uvr = [], []
        for i in range(n):
            u = i / n
            a = u * math.tau
            ca, sa = math.cos(a), math.sin(a)
            sq = 1.0 + 0.055 * math.cos(a * 4.0)
            puff_h = abs(math.sin(v * 6.5 * math.pi)) ** 0.55
            puff_v = abs(math.sin(u * 10.0 * math.pi)) ** 0.50
            quilt_disp = (0.0065 * puff_h + 0.0038 * puff_v) * (1.0 - 0.72 * belt_pinch) * (1.0 - max(0.0, (v - 0.85) * 6.0))
            belt_gather = 0.0052 * math.sin(a * 11.0 + v * 5.0) * math.exp(-((belt_d / 0.12) ** 2))
            hem_notch = 0.0
            if v < 0.12 and sa > 0.85:
                hem_notch = 0.012 * (1.0 - v / 0.12) * ((sa - 0.85) / 0.15)

            rad_x = rx * sq + quilt_disp + belt_gather
            rad_z = rz * sq + quilt_disp + belt_gather
            extra_front = bulge * (max(0.0, sa) ** 1.6)
            back_groove = -0.007 * (max(0.0, -sa) ** 4.0) * math.sin(v * math.pi)

            x = rad_x * ca
            z = cz + rad_z * sa + extra_front + back_groove
            row.append((x, y + hem_notch, z))
            uvr.append((u * 1.4, v * 1.15))
        grid.append(row)
        uvs.append(uvr)

    make_grid_surface("Jacket_Torso", grid, uvs, coat, root, wrap_u=True, cap_bot=True, cap_top=True)

    # Center front overlapping button placket
    m_p = 18
    p_pts = []
    for j in range(m_p):
        t = j / (m_p - 1)
        y = 0.835 + t * 0.650
        v_approx = (y - 0.820) / (1.540 - 0.820)
        _, cz, _, rz, bulge = interp_p(max(0.0, min(1.0, v_approx)))
        p_pts.append((0.0, y, cz + rz * 1.05 + bulge + 0.006))
    pl_grid, pl_uv = [], []
    for j, (px, py, pz) in enumerate(p_pts):
        t = j / (m_p - 1)
        row, uvr = [], []
        for k, (ox, oz) in enumerate([(-0.026, -0.008), (0.026, -0.008), (0.026, 0.007), (-0.026, 0.007)]):
            row.append((px + ox, py, pz + oz))
            uvr.append((k * 0.25, t))
        pl_grid.append(row)
        pl_uv.append(uvr)
    make_grid_surface("Jacket_Placket", pl_grid, pl_uv, coat, root, wrap_u=True, cap_bot=True, cap_top=True)

    # 5 antique brass round buttons down the front placket
    for idx, by in enumerate([1.420, 1.312, 1.205, 1.105, 0.930]):
        v_approx = (by - 0.820) / (1.540 - 0.820)
        _, cz, _, rz, bulge = interp_p(v_approx)
        bz = cz + rz * 1.05 + bulge + 0.014
        make_cyl(f"Jacket_Button_{idx}", (0.0, by, bz - 0.006), (0.0, by, bz + 0.006), 0.013, brass, root, r2=0.011, verts=14)

    # Dark wool pelvis cap tucked inside jacket hem
    make_sphere("Pelvis_Cap", (0.0, 0.875, 0.0), (0.200, 0.130, 0.145), MATS["NavyPants_GPT"], root, 20, 12)


# ---------------------------------------------------------------------------
# 5. Waist Belt, Hollow Brass Buckle, 5 Shotgun Shells & Left-Hip Canvas Pouch
# ---------------------------------------------------------------------------

def build_belt_gear_gpt(root):
    belt_mat = MATS["BeltLeather_GPT"]
    brass = MATS["AntiqueBrass"]
    shell_red = MATS["ShellRed"]
    pouch_mat = MATS["CanvasPouch_GPT"]

    # Waist belt at y = 1.045
    y0, y1 = 1.010, 1.080
    n_b = 44
    b_grid, b_uv = [], []
    for j, (y, r_off) in enumerate([(y0, 0.0), (y0 + 0.010, 0.006), (y1 - 0.010, 0.006), (y1, 0.0)]):
        row, uvr = [], []
        for i in range(n_b):
            a = math.tau * i / n_b
            ca, sa = math.cos(a), math.sin(a)
            sq = 1.0 + 0.055 * math.cos(a * 4.0)
            rx = 0.194 * sq + r_off
            rz = 0.148 * sq + r_off
            row.append((rx * ca, y, 0.003 + rz * sa))
            uvr.append((i / n_b * 3.0, j / 3.0))
        b_grid.append(row)
        b_uv.append(uvr)
    make_grid_surface("Waist_Belt", b_grid, b_uv, belt_mat, root, wrap_u=True, cap_bot=True, cap_top=True)

    # Hollow rectangular antique brass frame buckle
    bz = 0.162
    by = 1.045
    make_box("Buckle_Top", (0.0, by + 0.036, bz), (0.070, 0.011, 0.013), brass, root, bevel=0.003)
    make_box("Buckle_Bot", (0.0, by - 0.036, bz), (0.070, 0.011, 0.013), brass, root, bevel=0.003)
    make_box("Buckle_L", (0.031, by, bz), (0.011, 0.082, 0.013), brass, root, bevel=0.003)
    make_box("Buckle_R", (-0.031, by, bz), (0.011, 0.082, 0.013), brass, root, bevel=0.003)
    make_cyl("Buckle_Prong", (-0.029, by, bz + 0.002), (0.027, by, bz + 0.004), 0.004, brass, root, verts=8)
    make_box("Belt_Keeper", (0.054, by, bz - 0.006), (0.015, 0.078, 0.020), belt_mat, root, bevel=0.004, rot_game=(0, 0.22, 0))

    # 5 detailed 12-gauge shotgun shells on character's front-LEFT waist (+X)
    for idx in range(5):
        ang = 0.34 + idx * 0.125
        a_belt = math.pi * 0.5 - ang
        sq = 1.0 + 0.055 * math.cos(a_belt * 4.0)
        sx = (0.204 * sq) * math.sin(ang)
        sz = 0.003 + (0.158 * sq) * math.cos(ang)
        make_cyl(f"Shell_Red_{idx}", (sx, 1.014, sz), (sx, 1.076, sz), 0.0105, shell_red, root, verts=12)
        make_cyl(f"Shell_Brass_{idx}", (sx, 1.074, sz), (sx, 1.094, sz), 0.0112, brass, root, verts=12)
        make_cyl(f"Shell_Rim_{idx}", (sx, 1.092, sz), (sx, 1.096, sz), 0.0124, brass, root, verts=12)
        make_cyl(f"Shell_Loop_{idx}", (sx * 0.99, 1.030, sz * 0.99), (sx * 0.99, 1.062, sz * 0.99), 0.0122, belt_mat, root, verts=10)

    # Weathered khaki canvas hip pouch on character's LEFT hip (+X)
    pouch = make_empty("Canvas_Pouch_Group", (0.210, 0.945, 0.065), root)
    make_box("Pouch_Body", (0.210, 0.935, 0.065), (0.080, 0.150, 0.156), pouch_mat, pouch, bevel=0.018, rot_game=(0.04, 0.35, -0.06), smooth=True)
    make_box("Pouch_Flap", (0.224, 0.972, 0.078), (0.070, 0.094, 0.160), pouch_mat, pouch, bevel=0.016, rot_game=(0.04, 0.35, -0.14), smooth=True)
    make_cyl("Pouch_Stud", (0.250, 0.935, 0.094), (0.260, 0.935, 0.100), 0.008, brass, pouch, verts=10)
    for off_z in (-0.040, 0.040):
        make_box(f"Pouch_Loop_{off_z:.2f}", (0.206, 1.035, 0.062 + off_z), (0.022, 0.082, 0.024), pouch_mat, pouch, bevel=0.004, rot_game=(0, 0.35, 0))


# ---------------------------------------------------------------------------
# 6. Tall Woven Bamboo Back Basket & Contoured Shoulder Straps
# ---------------------------------------------------------------------------

def build_basket_gpt(root):
    bamboo = MATS["WovenBamboo_GPT"]
    strap_mat = MATS["CanvasPouch_GPT"]
    brass = MATS["AntiqueBrass"]

    basket = make_empty("Basket", (0.0, 1.27, -0.285), root)

    m_b, n_b = 22, 36
    b_prof = [
        (1.020, -0.262, 0.114, 0.092),
        (1.090, -0.270, 0.138, 0.110),
        (1.190, -0.282, 0.160, 0.128),
        (1.310, -0.296, 0.182, 0.144),
        (1.430, -0.308, 0.200, 0.156),
        (1.515, -0.314, 0.212, 0.164),
    ]

    def interp_b(t):
        idx_f = t * (len(b_prof) - 1)
        k = min(len(b_prof) - 2, int(idx_f))
        f = idx_f - k
        return tuple(b_prof[k][c] + (b_prof[k + 1][c] - b_prof[k][c]) * f for c in range(4))

    outer_grid, outer_uv = [], []
    for j in range(m_b):
        v = j / (m_b - 1)
        y, cz, rx, rz = interp_b(v)
        weave_h = 0.0048 * math.sin(v * 14.0 * math.tau)
        row, uvr = [], []
        for i in range(n_b):
            u = i / n_b
            a = u * math.tau
            stave = 0.0032 * (abs(math.sin(a * 9.0)) ** 3.0)
            back_flat = 0.84 if math.sin(a) > 0 else 1.0
            px = (rx + weave_h + stave) * math.cos(a)
            pz = cz + (rz * back_flat + weave_h + stave) * math.sin(a)
            row.append((px, y, pz))
            uvr.append((u * 2.4, v * 1.8))
        outer_grid.append(row)
        outer_uv.append(uvr)

    shell = make_grid_surface("Bamboo_Basket_Shell", outer_grid, outer_uv, bamboo, basket, wrap_u=True, cap_bot=True, cap_top=False)
    bpy.context.view_layer.objects.active = shell
    sol = shell.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.016
    sol.offset = -1.0
    bpy.ops.object.modifier_apply(modifier=sol.name)

    rim_pts = []
    for i in range(37):
        a = math.tau * (i % 36) / 36.0
        back_flat = 0.84 if math.sin(a) > 0 else 1.0
        px = 0.215 * math.cos(a)
        pz = -0.314 + 0.167 * back_flat * math.sin(a)
        rim_pts.append((px, 1.518, pz))
    make_tube("Basket_BraidedRim", rim_pts, [0.019] * len(rim_pts), bamboo, basket, n=12, cap=False, uv_v_scale=4.0, rib_amp=0.10, rib_freq=28.0)
    band_pts = [(p[0] * 0.985, 1.478, p[2] * 0.995 - 0.002) for p in rim_pts]
    make_tube("Basket_SubRim", band_pts, [0.012] * len(band_pts), bamboo, basket, n=10, cap=False, uv_v_scale=4.0)

    # Wide tan canvas shoulder straps with rectangular brass adjuster buckles
    for side in (-1, 1):
        pts_strap = [
            (side * 0.162, 1.460, -0.200),
            (side * 0.174, 1.498, -0.090),
            (side * 0.170, 1.508,  0.010),
            (side * 0.164, 1.448,  0.122),
            (side * 0.170, 1.335,  0.158),
            (side * 0.188, 1.200,  0.142),
            (side * 0.214, 1.105,  0.055),
            (side * 0.196, 1.060, -0.090),
            (side * 0.142, 1.060, -0.210),
        ]
        s_grid, s_uv = [], []
        p_vec = [P(p) for p in pts_strap]
        for j, co in enumerate(p_vec):
            d = p_vec[min(j + 1, len(p_vec) - 1)] - p_vec[max(0, j - 1)]
            d.normalize()
            out_n = Vector((co.x * 1.1, co.y, (co.z - 1.30) * 0.45)).normalized()
            side_ax = d.cross(out_n).normalized()
            out_ax = side_ax.cross(d).normalized()
            hw, ht = 0.022, 0.0065
            row, uvr = [], []
            for k, (su, sv) in enumerate([(-hw, -ht), (hw, -ht), (hw, ht), (-hw, ht)]):
                pt = co + side_ax * su + out_ax * sv
                row.append((pt.x, pt.z, -pt.y))
                uvr.append((k * 0.25, j / (len(p_vec) - 1) * 3.0))
            s_grid.append(row)
            s_uv.append(uvr)
        make_grid_surface(f"Basket_Strap_{'R' if side < 0 else 'L'}", s_grid, s_uv, strap_mat, root, wrap_u=True, cap_bot=True, cap_top=True)

        bx, by, bz = side * 0.168, 1.375, 0.156
        make_box(f"Strap_Buckle_{'R' if side < 0 else 'L'}", (bx, by, bz), (0.050, 0.035, 0.015), brass, root, bevel=0.003, rot_game=(-0.18, side * 0.25, 0))


# ---------------------------------------------------------------------------
# 7. Longer Athletic Legs: Baggy Bloused Trousers + Spiral Puttees + Boots
# ---------------------------------------------------------------------------

def build_leg_gpt(name, hip_x, root):
    """Articulated realistic winter leg (longer athletic proportions, subtle natural stance)."""
    leg = make_empty(name, (hip_x, 0.90, 0.0), root)
    pants = MATS["NavyPants_GPT"]
    puttee = MATS["KhakiPuttee_GPT"]
    boot_mat = MATS["BootLeather_GPT"]
    sole_mat = MATS["BootSole"]
    lace_mat = MATS["BootLace"]
    brass = MATS["AntiqueBrass"]
    side = -1.0 if hip_x < 0 else 1.0

    # Slight heroic outward splay of lower leg/foot (matches GPT full-body stance!)
    stance_x = side * 0.018

    # 1. Baggy bloused heavy winter wool trouser leg (y = 0.41..0.945)
    m_p, n_p = 24, 28
    p_prof = [
        (0.405, stance_x * 0.85,  0.004, 0.066, 0.070),  # tucked into puttee
        (0.450, stance_x * 0.80,  0.012, 0.098, 0.100),  # pronounced bloused overhang above puttee!
        (0.515, stance_x * 0.65,  0.016, 0.108, 0.110),  # full knee volume
        (0.610, stance_x * 0.45,  0.012, 0.105, 0.108),  # mid thigh
        (0.730, stance_x * 0.20,  0.006, 0.114, 0.118),  # full upper thigh
        (0.840, 0.0,              0.002, 0.114, 0.118),  # hip
        (0.945, -side * 0.012,    0.000, 0.100, 0.104),  # hip cap inside pelvis
    ]
    tr_grid, tr_uv = [], []
    for j in range(m_p):
        v = j / (m_p - 1)
        idx_f = v * (len(p_prof) - 1)
        k = min(len(p_prof) - 2, int(idx_f))
        f = idx_f - k
        s = f * f * (3.0 - 2.0 * f)
        y = p_prof[k][0] + (p_prof[k + 1][0] - p_prof[k][0]) * s
        ox = p_prof[k][1] + (p_prof[k + 1][1] - p_prof[k][1]) * s
        oz = p_prof[k][2] + (p_prof[k + 1][2] - p_prof[k][2]) * s
        rx = p_prof[k][3] + (p_prof[k + 1][3] - p_prof[k][3]) * s
        rz = p_prof[k][4] + (p_prof[k + 1][4] - p_prof[k][4]) * s
        row, uvr = [], []
        for i in range(n_p):
            u = i / n_p
            a = u * math.tau
            fold = (
                0.0085 * math.sin(a * 3.0 + v * 7.5 + side * 0.9)
                + 0.0060 * math.cos(a * 5.0 - v * 9.0)
            ) * math.sin(v * math.pi)
            px = hip_x + ox + (rx + fold) * math.cos(a)
            pz = oz + (rz + fold) * math.sin(a)
            row.append((px, y, pz))
            uvr.append((u * 1.4, v * 1.4))
        tr_grid.append(row)
        tr_uv.append(uvr)
    make_grid_surface(f"{name}_Trouser", tr_grid, tr_uv, pants, leg, wrap_u=True, cap_bot=True, cap_top=True)

    # 2. Spirally-wrapped khaki cloth puttees (y = 0.205..0.445)
    foot_x = hip_x + stance_x
    m_g, n_g = 28, 24
    g_grid, g_uv = [], []
    for j in range(m_g):
        v = j / (m_g - 1)
        y = 0.205 + v * 0.242
        cx = hip_x + stance_x * (1.0 - 0.15 * v)
        r_base = 0.062 + 0.011 * (v ** 0.85)
        row, uvr = [], []
        for i in range(n_g):
            u = i / n_g
            a = u * math.tau
            spiral_phase = (v * 7.5 + u * side) % 1.0
            wrap_ridge = 0.0072 * (spiral_phase ** 0.55) * (1.0 - 0.85 * (spiral_phase ** 6.0))
            wrinkle = 0.0022 * math.sin(a * 4.0 + v * 12.0)
            r = r_base + wrap_ridge + wrinkle
            px = cx + r * math.cos(a)
            pz = 0.005 + r * 1.04 * math.sin(a)
            row.append((px, y, pz))
            uvr.append((u * 1.5, v * 1.6))
        g_grid.append(row)
        g_uv.append(uvr)
    make_grid_surface(f"{name}_Puttee", g_grid, g_uv, puttee, leg, wrap_u=True, cap_bot=True, cap_top=True)

    # 3. Lace-up leather winter boot with slight natural outward toe turn (6 deg!)
    toe_yaw = side * 0.105  # ~6 deg outward heroic stance
    cyaw, syaw = math.cos(toe_yaw), math.sin(toe_yaw)

    def rot_foot(lx, ly, lz):
        # Rotate local foot offset (lx, lz) around ankle (foot_x, 0)
        return (foot_x + lx * cyaw + lz * syaw, ly, -lx * syaw + lz * cyaw)

    # Boot shaft
    m_bs, n_bs = 14, 24
    bs_prof = [
        (0.032, 0.022, 0.062, 0.094),
        (0.090, 0.014, 0.062, 0.080),
        (0.160, 0.008, 0.064, 0.074),
        (0.222, 0.005, 0.069, 0.076),
    ]
    bs_grid, bs_uv = [], []
    for j in range(m_bs):
        v = j / (m_bs - 1)
        idx_f = v * (len(bs_prof) - 1)
        k = min(len(bs_prof) - 2, int(idx_f))
        f = idx_f - k
        y = bs_prof[k][0] + (bs_prof[k + 1][0] - bs_prof[k][0]) * f
        cz = bs_prof[k][1] + (bs_prof[k + 1][1] - bs_prof[k][1]) * f
        rx = bs_prof[k][2] + (bs_prof[k + 1][2] - bs_prof[k][2]) * f
        rz = bs_prof[k][3] + (bs_prof[k + 1][3] - bs_prof[k][3]) * f
        row, uvr = [], []
        for i in range(n_bs):
            a = math.tau * i / n_bs
            row.append(rot_foot(rx * math.cos(a), y, cz + rz * math.sin(a)))
            uvr.append((i / n_bs * 1.4, v * 0.75 + 0.15))
        bs_grid.append(row)
        bs_uv.append(uvr)
    make_grid_surface(f"{name}_BootShaft", bs_grid, bs_uv, boot_mat, leg, wrap_u=True, cap_bot=True, cap_top=True)

    # Contoured boot foot & toe box
    m_f, n_f = 16, 22
    foot_prof = [
        (-0.074, 0.070, 0.045, 0.042),
        (-0.042, 0.072, 0.060, 0.048),
        ( 0.025, 0.074, 0.063, 0.052),
        ( 0.088, 0.062, 0.063, 0.042),
        ( 0.142, 0.054, 0.057, 0.034),
        ( 0.178, 0.048, 0.042, 0.026),
        ( 0.194, 0.044, 0.016, 0.014),
    ]
    ft_grid, ft_uv = [], []
    for j in range(m_f):
        t = j / (m_f - 1)
        idx_f = t * (len(foot_prof) - 1)
        k = min(len(foot_prof) - 2, int(idx_f))
        f = idx_f - k
        s = f * f * (3.0 - 2.0 * f)
        z = foot_prof[k][0] + (foot_prof[k + 1][0] - foot_prof[k][0]) * s
        cy = foot_prof[k][1] + (foot_prof[k + 1][1] - foot_prof[k][1]) * s
        rx = foot_prof[k][2] + (foot_prof[k + 1][2] - foot_prof[k][2]) * s
        ry = foot_prof[k][3] + (foot_prof[k + 1][3] - foot_prof[k][3]) * s
        row, uvr = [], []
        for i in range(n_f):
            a = math.tau * i / n_f
            ca, sa = math.cos(a), math.sin(a)
            py = max(0.026, cy + ry * sa)
            row.append(rot_foot(rx * ca, py, z))
            uvr.append((i / n_f, t * 0.45))
        ft_grid.append(row)
        ft_uv.append(uvr)
    make_grid_surface(f"{name}_BootFoot", ft_grid, ft_uv, boot_mat, leg, wrap_u=True, cap_bot=True, cap_top=True)

    # Chunky lugged rubber sole flat on Y = 0
    sl_grid, sl_uv = [], []
    for j, (y_s, scale_r) in enumerate([(0.006, 0.96), (0.016, 1.02), (0.028, 1.03), (0.034, 0.98)]):
        row, uvr = [], []
        for i in range(24):
            a = math.tau * i / 24.0
            ca, sa = math.cos(a), math.sin(a)
            arch = 1.0 - 0.12 * math.exp(-((sa + 0.12) / 0.25) ** 2)
            row.append(rot_foot(0.066 * scale_r * arch * ca, y_s, 0.058 + 0.144 * scale_r * sa))
            uvr.append((i / 24.0, j / 3.0))
        sl_grid.append(row)
        sl_uv.append(uvr)
    make_grid_surface(f"{name}_BootSole", sl_grid, sl_uv, sole_mat, leg, wrap_u=True, cap_bot=True, cap_top=True)

    for lz in (-0.055, -0.022, 0.058, 0.095, 0.132, 0.168):
        lw = 0.114 if lz < 0.15 else 0.082
        p_lug = rot_foot(0.0, 0.005, lz)
        make_box(f"{name}_Lug_{lz:.2f}", p_lug, (lw, 0.010, 0.022), sole_mat, leg, bevel=0.002, rot_game=(0, toe_yaw, 0))

    # Criss-cross bootlaces & brass eyelets
    for idx in range(5):
        ly = 0.100 + idx * 0.025
        lz = 0.095 - idx * 0.006
        for es in (-1, 1):
            make_cyl(
                f"{name}_Eyelet_{idx}_{es}",
                rot_foot(es * 0.023, ly, lz - 0.004),
                rot_foot(es * 0.023, ly, lz + 0.005),
                0.0044,
                brass,
                leg,
                verts=8,
            )
        if idx < 4:
            ly_n = ly + 0.025
            lz_n = lz - 0.006
            make_cyl(f"{name}_LaceA_{idx}", rot_foot(-0.022, ly, lz + 0.004), rot_foot(0.022, ly_n, lz_n + 0.004), 0.0036, lace_mat, leg, verts=6)
            make_cyl(f"{name}_LaceB_{idx}", rot_foot(0.022, ly, lz + 0.004), rot_foot(-0.022, ly_n, lz_n + 0.004), 0.0036, lace_mat, leg, verts=6)

    return leg


# ---------------------------------------------------------------------------
# 8. Articulated Puffy Quilted Sleeves + Chunky Knit Gloves
# ---------------------------------------------------------------------------

def build_arm_gpt(name, sh_x, sh_y, root, holding_gun=False):
    arm = make_empty(name, (sh_x, sh_y, 0.0), root)
    coat = MATS["MilitaryCoat_GPT"]
    glove = MATS["KnitGlove_GPT"]
    side = -1.0 if sh_x < 0 else 1.0

    m_a, n_a = 24, 24
    a_prof = [
        (-side * 0.042, sh_y + 0.030, -0.004, 0.068, 0.076),
        (-side * 0.008, sh_y + 0.002, -0.002, 0.080, 0.086),
        ( side * 0.022, sh_y - 0.115,  0.004, 0.078, 0.082),
        ( side * 0.028, sh_y - 0.245,  0.018, 0.074, 0.076),
        ( side * 0.024, sh_y - 0.375,  0.038, 0.068, 0.070),
        ( side * 0.018, sh_y - 0.468,  0.052, 0.063, 0.065),
        ( side * 0.018, sh_y - 0.492,  0.056, 0.055, 0.057),
    ]
    sl_grid, sl_uv = [], []
    for j in range(m_a):
        v = j / (m_a - 1)
        idx_f = v * (len(a_prof) - 1)
        k = min(len(a_prof) - 2, int(idx_f))
        f = idx_f - k
        s = f * f * (3.0 - 2.0 * f)
        ox = a_prof[k][0] + (a_prof[k + 1][0] - a_prof[k][0]) * s
        y = a_prof[k][1] + (a_prof[k + 1][1] - a_prof[k][1]) * s
        oz = a_prof[k][2] + (a_prof[k + 1][2] - a_prof[k][2]) * s
        rx = a_prof[k][3] + (a_prof[k + 1][3] - a_prof[k][3]) * s
        rz = a_prof[k][4] + (a_prof[k + 1][4] - a_prof[k][4]) * s
        puff = 0.0058 * (abs(math.sin(v * 6.5 * math.pi)) ** 0.55) * math.sin(v * math.pi)
        row, uvr = [], []
        for i in range(n_a):
            u = i / n_a
            a = u * math.tau
            crease = 0.003 * math.sin(a * 3.0 + v * 8.0) * math.sin(v * math.pi)
            px = sh_x + ox + (rx + puff + crease) * math.cos(a)
            pz = oz + (rz + puff + crease) * math.sin(a)
            row.append((px, y, pz))
            uvr.append((u * 1.1, v * 1.25))
        sl_grid.append(row)
        sl_uv.append(uvr)
    make_grid_surface(f"{name}_Sleeve", sl_grid, sl_uv, coat, arm, wrap_u=True, cap_bot=True, cap_top=True)

    hx = sh_x + side * 0.018
    hy = sh_y - 0.505
    hz = 0.060

    make_cyl(f"{name}_GloveCuff", (hx, hy + 0.032, hz - 0.006), (hx, hy - 0.015, hz + 0.002), 0.043, glove, arm, r2=0.041, verts=16)
    make_box(f"{name}_GlovePalm", (hx, hy - 0.052, hz + 0.008), (0.046, 0.086, 0.074), glove, arm, bevel=0.018, smooth=True)
    in_dir = -side
    make_tube(
        f"{name}_GloveThumb",
        [
            (hx + in_dir * 0.016, hy - 0.035, hz + 0.028),
            (hx + in_dir * 0.028, hy - 0.068, hz + 0.050),
            (hx + in_dir * 0.018, hy - 0.095, hz + 0.054 if holding_gun else hz + 0.046),
        ],
        [0.0155, 0.014, 0.0115],
        glove,
        arm,
        n=10,
    )
    for f_idx, fz_off in enumerate((-0.022, -0.007, 0.009, 0.024)):
        flen = 0.056 if f_idx in (1, 2) else (0.050 if f_idx == 3 else 0.042)
        curl = 0.024 if holding_gun else 0.012
        make_tube(
            f"{name}_Finger_{f_idx}",
            [
                (hx, hy - 0.086, hz + 0.008 + fz_off),
                (hx + in_dir * curl * 0.45, hy - 0.086 - flen * 0.55, hz + 0.012 + fz_off),
                (hx + in_dir * curl, hy - 0.086 - flen, hz + 0.008 + fz_off),
            ],
            [0.0112, 0.0102, 0.0088],
            glove,
            arm,
            n=8,
        )

    return arm


# ---------------------------------------------------------------------------
# 9. Detailed 1983 Hunting Shotgun + Switchable Weapon Parts + Leather Sling
# ---------------------------------------------------------------------------

def build_gun_gpt(arm_r, sh_x, sh_y):
    gx = sh_x - 0.014
    gy = sh_y - 0.555
    gz = 0.162
    gun = make_empty("GunGroup", (gx, gy, gz), arm_r)

    wood = MATS["GunWalnut_GPT"]
    steel = MATS["GunSteel_GPT"]
    brass = MATS["AntiqueBrass"]
    sling = MATS["BeltLeather_GPT"]
    bright = MATS["BrightSteel"]

    stock_grid, stock_uv = [], []
    st_prof = [
        (gz - 0.365, gy - 0.048, 0.022, 0.064),
        (gz - 0.245, gy - 0.036, 0.024, 0.056),
        (gz - 0.115, gy - 0.018, 0.021, 0.038),
        (gz - 0.015, gy + 0.002, 0.022, 0.034),
    ]
    for j, (sz, sy, rx, ry) in enumerate(st_prof):
        row, uvr = [], []
        for i in range(16):
            a = math.tau * i / 16.0
            row.append((gx + rx * math.cos(a), sy + ry * math.sin(a), sz))
            uvr.append((i / 16.0, j / 3.0))
        stock_grid.append(row)
        stock_uv.append(uvr)
    make_grid_surface("Gun_Buttstock", stock_grid, stock_uv, wood, gun, wrap_u=True, cap_bot=True, cap_top=True)
    make_box("Gun_Buttplate", (gx, gy - 0.048, gz - 0.372), (0.046, 0.130, 0.014), steel, gun, bevel=0.004)

    make_box("Gun_Receiver", (gx, gy + 0.012, gz + 0.085), (0.048, 0.072, 0.205), steel, gun, bevel=0.008, smooth=True)
    make_box("Gun_TopLever", (gx, gy + 0.052, gz + 0.020), (0.018, 0.016, 0.068), steel, gun, bevel=0.003)
    make_cyl("Gun_Hammer", (gx, gy + 0.035, gz - 0.010), (gx, gy + 0.068, gz - 0.030), 0.009, steel, gun, verts=10)
    tg_pts = [
        (gx, gy - 0.022, gz - 0.020),
        (gx, gy - 0.056, gz + 0.005),
        (gx, gy - 0.058, gz + 0.055),
        (gx, gy - 0.022, gz + 0.078),
    ]
    make_tube("Gun_TriggerGuard", tg_pts, [0.0055] * 4, steel, gun, n=8)
    make_cyl("Gun_Trigger", (gx, gy - 0.018, gz + 0.038), (gx, gy - 0.048, gz + 0.026), 0.0042, steel, gun, verts=8)

    make_box("Gun_Forend", (gx, gy - 0.004, gz + 0.345), (0.048, 0.052, 0.340), wood, gun, bevel=0.012, smooth=True)
    for bz in (gz + 0.24, gz + 0.48):
        make_cyl(f"Gun_Band_{bz:.2f}", (gx, gy + 0.024, bz - 0.010), (gx, gy + 0.024, bz + 0.010), 0.028, steel, gun, verts=14)

    barrel_main = make_empty("Barrel_Main", (gx, gy + 0.034, gz + 0.18), gun)
    make_cyl("Barrel_Tube", (gx, gy + 0.034, gz + 0.16), (gx, gy + 0.034, gz + 0.92), 0.0185, steel, barrel_main, r2=0.0155, verts=18)
    make_cyl("Under_Tube", (gx, gy + 0.006, gz + 0.46), (gx, gy + 0.006, gz + 0.78), 0.0115, steel, barrel_main, r2=0.0105, verts=12)
    make_box("Front_Sight", (gx, gy + 0.056, gz + 0.895), (0.010, 0.028, 0.022), steel, barrel_main, bevel=0.002)
    make_sphere("Sight_Bead", (gx, gy + 0.072, gz + 0.895), (0.0055, 0.0055, 0.0055), brass, barrel_main, 8, 6)

    barrel_second = make_empty("Barrel_Second", (gx - 0.036, gy + 0.034, gz + 0.18), gun)
    make_cyl("Barrel_Tube_2", (gx - 0.036, gy + 0.034, gz + 0.16), (gx - 0.036, gy + 0.034, gz + 0.92), 0.018, steel, barrel_second, r2=0.015, verts=18)

    mag56 = make_empty("Gun_Mag56", (gx, gy - 0.07, gz + 0.18), gun)
    make_box("Mag_Body", (gx, gy - 0.105, gz + 0.21), (0.040, 0.170, 0.082), steel, mag56, bevel=0.006, rot_game=(0.24, 0, 0))
    make_cyl("Gas_Tube", (gx, gy + 0.062, gz + 0.20), (gx, gy + 0.062, gz + 0.60), 0.013, steel, mag56, verts=12)
    make_cyl("Bayonet_Folded", (gx, gy + 0.002, gz + 0.54), (gx, gy + 0.002, gz + 0.90), 0.010, bright, mag56, r2=0.003, verts=8)

    sling_pts = [
        (gx, gy - 0.078, gz - 0.295),
        (gx - 0.010, gy - 0.165, gz - 0.120),
        (gx - 0.014, gy - 0.205, gz + 0.145),
        (gx - 0.008, gy - 0.155, gz + 0.425),
        (gx, gy - 0.018, gz + 0.610),
    ]
    make_tube("Gun_LeatherSling", sling_pts, [0.009, 0.010, 0.010, 0.010, 0.009], sling, gun, n=8, uv_v_scale=4.0)
    make_cyl("Sling_Swivel_R", (gx, gy - 0.068, gz - 0.295), (gx, gy - 0.088, gz - 0.295), 0.007, brass, gun, verts=8)
    make_cyl("Sling_Swivel_F", (gx, gy - 0.006, gz + 0.610), (gx, gy - 0.026, gz + 0.610), 0.007, brass, gun, verts=8)

    make_empty("MuzzlePoint", (gx, gy + 0.034, gz + 0.95), gun)
    return gun


# ---------------------------------------------------------------------------
# Assemble, Merge per Pivot, Save .blend, Export GLB & Studio Preview
# ---------------------------------------------------------------------------

def merge_by_pivot(root):
    empties = [root] + [o for o in root.children_recursive if o.type == "EMPTY"]
    for pivot in empties:
        meshes = [o for o in pivot.children if o.type == "MESH"]
        if len(meshes) <= 1:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        for m in meshes:
            m.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
        bpy.context.object.name = f"{pivot.name}_Mesh"


def build_chen_dashan(do_merge=True, do_export=True, do_preview=False):
    clear_scene()
    init_materials()

    root = make_empty("Hunter_1983", (0, 0, 0))

    build_head_gpt(root)
    build_ushanka_gpt(root)
    build_scarf_gpt(root)
    build_jacket_gpt(root)
    build_belt_gear_gpt(root)
    build_basket_gpt(root)

    # +X = Character's LEFT (Leg_L, Arm_L); -X = Character's RIGHT (Leg_R, Arm_R + GunGroup)
    build_leg_gpt("Leg_L",  0.122, root)
    build_leg_gpt("Leg_R", -0.122, root)
    build_arm_gpt("Arm_L",  0.256, 1.448, root, holding_gun=False)
    arm_r = build_arm_gpt("Arm_R", -0.256, 1.448, root, holding_gun=True)
    build_gun_gpt(arm_r, -0.256, 1.448)

    if do_merge:
        merge_by_pivot(root)

    bpy.context.view_layer.update()

    objs = [root] + list(root.children_recursive)
    meshes = [o for o in objs if o.type == "MESH"]
    for m in meshes:
        m.data.calc_loop_triangles()
    pts = [m.matrix_world @ Vector(c) for m in meshes for c in m.bound_box]
    bounds = [[round(min(p[i] for p in pts), 4), round(max(p[i] for p in pts), 4)] for i in range(3)]
    total_tris = sum(len(m.data.loop_triangles) for m in meshes)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT), compress=True)

    glb_bytes = 0
    if do_export:
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = root
        glb_path = MODELS_DIR / "hunter.glb"
        bpy.ops.export_scene.gltf(
            filepath=str(glb_path),
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_apply=True,
            export_materials="EXPORT",
            export_animations=False,
            export_image_format="WEBP",
            export_image_quality=85,
        )
        glb_bytes = glb_path.stat().st_size

    info = {
        "asset": "hunter",
        "triangles": total_tris,
        "meshes": len(meshes),
        "pivots": [o.name for o in objs if o.type == "EMPTY"],
        "bounds_blender_xyz": bounds,
        "height_m": round(bounds[2][1] - bounds[2][0], 3),
        "glb_bytes": glb_bytes,
    }
    print("HUNTER_GPT_REBUILD_V2:", json.dumps(info, ensure_ascii=False))
    return info


if __name__ == "__main__":
    build_chen_dashan(do_merge=True, do_export=True, do_preview=False)
