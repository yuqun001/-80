"""Linhai 1983 — GTA-Quality Skinned & Rigged Chen Dashan Hero Character (Blender 5.3)

Upgrades from rigid 4-hinge doll to a full GTA-proportioned skinned humanoid:
  - Authentic athletic masculine GTA proportions (sloping traps, broad chest, trim waist, long legs)
  - Faithful to GPT concept sheet: art/character-design/chen-dashan-gpt-concept.png
  - Full 22-bone Blender Armature + deterministic smooth anatomical vertex skinning (zero gaps!)
  - 6 baked NLA skeletal animation clips exported directly inside public/assets/models/hunter.glb:
      Idle, Walk, Run, AimIdle, AimWalk, SitDrive
  - Preserves all runtime Three.js hooks:
      GunGroup, Barrel_Main, Barrel_Second, Gun_Mag56, MuzzlePoint (parented to GunSocket bone)
      Basket (parented to Chest bone)
"""

import bpy
import bmesh
import math
import json
import random
from pathlib import Path
from mathutils import Vector, Matrix, Euler
import numpy as np

# Reuse the proven high-res PBR texture generator & geometry primitives from build_hunter_gpt
import sys
THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))
import build_hunter_gpt as base

ROOT = base.ROOT
OUT_DIR = base.OUT_DIR
MODELS_DIR = base.MODELS_DIR
BLEND_OUT = ROOT / "blender-assets" / "hunter_gta_1983.blend"

P = base.P


def smoothstep(edge0, edge1, x):
    if edge1 == edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# Skeleton layout in GAME coordinates (X left+, Y up+, Z forward+)
# ---------------------------------------------------------------------------
# Proportions calibrated to realistic 1.86m athletic GTA protagonist:
#   Foot sole:  Y = 0.00
#   Ankle:      Y = 0.105
#   Knee:       Y = 0.505  (exact junction of bloused trousers & spiral puttees!)
#   Hip:        Y = 0.945  (long athletic legs = ~51% of height)
#   Waist/Belt: Y = 1.065
#   Chest:      Y = 1.320
#   Shoulder:   Y = 1.465, X = +/- 0.215
#   Elbow:      Y = 1.210, X = +/- 0.305 (natural 19 deg A-pose for clean armpit & elbow skinning!)
#   Wrist:      Y = 0.980, X = +/- 0.365
#   Neck base:  Y = 1.525
#   Head base:  Y = 1.615
#   Head top:   Y = 1.860

BONE_JOINTS = {
    "Hips":       ((0.0,   0.955,  0.000), (0.0,   1.065,  0.000), None),
    "Spine":      ((0.0,   1.065,  0.000), (0.0,   1.205,  0.002), "Hips"),
    "Spine1":     ((0.0,   1.205,  0.002), (0.0,   1.345,  0.002), "Spine"),
    "Chest":      ((0.0,   1.345,  0.002), (0.0,   1.525, -0.004), "Spine1"),
    "Neck":       ((0.0,   1.525, -0.004), (0.0,   1.615,  0.000), "Chest"),
    "Head":       ((0.0,   1.615,  0.000), (0.0,   1.855, -0.005), "Neck"),

    # Left arm (+X = character's anatomical LEFT)
    "Shoulder_L": (( 0.055, 1.455, -0.005), ( 0.212, 1.455, -0.005), "Chest"),
    "UpperArm_L": (( 0.212, 1.455, -0.005), ( 0.305, 1.205,  0.004), "Shoulder_L"),
    "ForeArm_L":  (( 0.305, 1.205,  0.004), ( 0.365, 0.975,  0.025), "UpperArm_L"),
    "Hand_L":     (( 0.365, 0.975,  0.025), ( 0.388, 0.855,  0.035), "ForeArm_L"),

    # Right arm (-X = character's anatomical RIGHT, holds shotgun!)
    "Shoulder_R": ((-0.055, 1.455, -0.005), (-0.212, 1.455, -0.005), "Chest"),
    "UpperArm_R": ((-0.212, 1.455, -0.005), (-0.305, 1.205,  0.004), "Shoulder_R"),
    "ForeArm_R":  ((-0.305, 1.205,  0.004), (-0.365, 0.975,  0.025), "UpperArm_R"),
    "Hand_R":     ((-0.365, 0.975,  0.025), (-0.388, 0.855,  0.035), "ForeArm_R"),
    # GunSocket attached to Hand_R pointing straight +Z forward along palm grip!
    "GunSocket":  ((-0.376, 0.915,  0.038), (-0.376, 0.915,  0.220), "Hand_R"),

    # Left leg (+X)
    "Thigh_L":    (( 0.112, 0.945,  0.000), ( 0.120, 0.505,  0.008), "Hips"),
    "Shin_L":     (( 0.120, 0.505,  0.008), ( 0.124, 0.105,  0.002), "Thigh_L"),
    "Foot_L":     (( 0.124, 0.105,  0.002), ( 0.128, 0.038,  0.118), "Shin_L"),
    "Toe_L":      (( 0.128, 0.038,  0.118), ( 0.132, 0.032,  0.195), "Foot_L"),

    # Right leg (-X)
    "Thigh_R":    ((-0.112, 0.945,  0.000), (-0.120, 0.505,  0.008), "Hips"),
    "Shin_R":     ((-0.120, 0.505,  0.008), (-0.124, 0.105,  0.002), "Thigh_R"),
    "Foot_R":     ((-0.124, 0.105,  0.002), (-0.128, 0.038,  0.118), "Shin_R"),
    "Toe_R":      ((-0.128, 0.038,  0.118), (-0.132, 0.032,  0.195), "Foot_R"),
}


def build_armature():
    """Create the 23-bone GTA humanoid armature with clean, predictable local axes."""
    arm_data = bpy.data.armatures.new("Hunter_Armature")
    arm_obj = bpy.data.objects.new("Hunter_Armature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    ebones = {}
    for bname, (head_g, tail_g, par_name) in BONE_JOINTS.items():
        eb = arm_data.edit_bones.new(bname)
        eb.head = P(head_g)
        eb.tail = P(tail_g)
        eb.use_connect = False
        ebones[bname] = eb

    for bname, (_, _, par_name) in BONE_JOINTS.items():
        if par_name:
            ebones[bname].parent = ebones[par_name]

    # Align local bone rolls cleanly so local +X is ALWAYS consistent for intuitive animation!
    # In Blender coords:
    #   Game +Z forward = Blender (0, -1, 0)
    #   Game -Z back    = Blender (0, +1, 0)
    #   Game +Y up      = Blender (0,  0, +1)
    for bname, eb in ebones.items():
        if bname in ("Hips", "Spine", "Spine1", "Chest", "Neck", "Head"):
            # Bone points +Z_bl (up). Align local +Z to Blender (0, -1, 0) (game +Z forward)
            # -> local +X = (1, 0, 0); +rx pitches FORWARD, +ry twists, +rz rolls!
            eb.align_roll(Vector((0, -1, 0)))
        elif bname.startswith(("Thigh", "Shin", "UpperArm", "ForeArm", "Hand")):
            # Bone points downward (-Z_bl). Align local +Z to Blender (0, +1, 0) (game -Z back)
            # -> local +X ~ (1, 0, 0); -rx swings FORWARD / bends elbow forward; +rx swings BACK / bends knee back!
            eb.align_roll(Vector((0, 1, 0)))
        elif bname.startswith(("Foot", "Toe", "GunSocket")):
            # Bone points forward (Blender -Y). Align local +Z to Blender (0, 0, +1) (up)
            # -> local +X = (1, 0, 0); +rx tilts toe UP (dorsiflex), -rx points toe DOWN (plantarflex)!
            eb.align_roll(Vector((0, 0, 1)))
        elif bname.startswith("Shoulder"):
            # Shoulder points left/right. Align local +Z to game +Z forward (0, -1, 0)
            eb.align_roll(Vector((0, -1, 0)))

    bpy.ops.object.mode_set(mode="OBJECT")
    # Set pose bones to XYZ Euler for clean predictable curve interpolation
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"

    return arm_obj


# ---------------------------------------------------------------------------
# GTA-Proportioned Sculpted Character Geometry (A-Pose for Flawless Skinning!)
# ---------------------------------------------------------------------------

def tag_part(obj, part_tag):
    obj["skin_part"] = part_tag
    return obj


def build_gta_torso_and_jacket(parts):
    """V-tapered athletic masculine quilted military jacket with natural sloping shoulders."""
    coat = base.MATS["MilitaryCoat_GPT"]
    brass = base.MATS["AntiqueBrass"]

    # Hem at y=0.84, belt waist at y=1.065, broad chest at y=1.35, sloping shoulders to y=1.525
    m, n = 40, 48
    prof = [
        (0.835, -0.004, 0.218, 0.156, 0.006),  # hip-length jacket hem
        (0.915, -0.002, 0.206, 0.150, 0.006),  # lower waist
        (0.995,  0.000, 0.192, 0.142, 0.005),  # just below belt
        (1.065,  0.002, 0.172, 0.130, 0.004),  # trim athletic cinched waist!
        (1.135,  0.005, 0.192, 0.146, 0.012),  # bloused quilted ribs above belt
        (1.255,  0.007, 0.218, 0.156, 0.018),  # broad masculine chest
        (1.375,  0.004, 0.236, 0.154, 0.016),  # strong upper chest / lats (V-taper!)
        (1.455, -0.003, 0.214, 0.130, 0.005),  # natural sloping trapezius!
        (1.505, -0.006, 0.145, 0.110, 0.000),  # neck-shoulder slope
        (1.535, -0.006, 0.088, 0.088, 0.000),  # cotton band collar under scarf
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
        belt_d = abs(y - 1.065)
        belt_pinch = math.exp(-((belt_d / 0.042) ** 2))
        row, uvr = [], []
        for i in range(n):
            u = i / n
            a = u * math.tau
            ca, sa = math.cos(a), math.sin(a)
            sq = 1.0 + 0.045 * math.cos(a * 4.0)
            puff_h = abs(math.sin(v * 6.5 * math.pi)) ** 0.55
            puff_v = abs(math.sin(u * 10.0 * math.pi)) ** 0.50
            quilt_disp = (0.0058 * puff_h + 0.0032 * puff_v) * (1.0 - 0.72 * belt_pinch) * (1.0 - max(0.0, (v - 0.84) * 6.0))
            belt_gather = 0.0048 * math.sin(a * 11.0 + v * 5.0) * math.exp(-((belt_d / 0.12) ** 2))
            hem_notch = 0.0
            if v < 0.12 and sa > 0.85:
                hem_notch = 0.012 * (1.0 - v / 0.12) * ((sa - 0.85) / 0.15)
            rad_x = rx * sq + quilt_disp + belt_gather
            rad_z = rz * sq + quilt_disp + belt_gather
            extra_front = bulge * (max(0.0, sa) ** 1.6)
            back_groove = -0.006 * (max(0.0, -sa) ** 4.0) * math.sin(v * math.pi)
            row.append((rad_x * ca, y + hem_notch, cz + rad_z * sa + extra_front + back_groove))
            uvr.append((u * 1.4, v * 1.15))
        grid.append(row)
        uvs.append(uvr)

    parts.append(tag_part(base.make_grid_surface("Jacket_Torso", grid, uvs, coat, wrap_u=True, cap_bot=True, cap_top=True), "torso"))

    # Front center button placket
    m_p = 20
    pl_grid, pl_uv = [], []
    for j in range(m_p):
        t = j / (m_p - 1)
        y = 0.850 + t * 0.635
        v_a = max(0.0, min(1.0, (y - 0.835) / (1.535 - 0.835)))
        _, cz, _, rz, bulge = interp_p(v_a)
        pz = cz + rz * 1.045 + bulge + 0.006
        row, uvr = [], []
        for k, (ox, oz) in enumerate([(-0.024, -0.008), (0.024, -0.008), (0.024, 0.007), (-0.024, 0.007)]):
            row.append((ox, y, pz + oz))
            uvr.append((k * 0.25, t))
        pl_grid.append(row)
        pl_uv.append(uvr)
    parts.append(tag_part(base.make_grid_surface("Jacket_Placket", pl_grid, pl_uv, coat, wrap_u=True, cap_bot=True, cap_top=True), "torso"))

    # 5 antique brass dome buttons
    for idx, by in enumerate([1.425, 1.320, 1.215, 1.120, 0.945]):
        v_a = (by - 0.835) / (1.535 - 0.835)
        _, cz, _, rz, bulge = interp_p(v_a)
        bz = cz + rz * 1.045 + bulge + 0.013
        parts.append(tag_part(base.make_cyl(f"Jacket_Btn_{idx}", (0, by, bz - 0.006), (0, by, bz + 0.006), 0.0125, brass, r2=0.0105, verts=14), "torso"))

    # Sculpted dark-wool pelvis/crotch inner shell (smoothly bridges hips & both thighs during wide sprint strides!)
    parts.append(tag_part(base.make_sphere("Pelvis_Inner", (0.0, 0.915, 0.0), (0.188, 0.135, 0.140), base.MATS["NavyPants_GPT"], seg=24, rings=14), "pelvis"))


def build_gta_belt_and_gear(parts):
    """Trim waist belt, open brass frame buckle, 5 shotgun shells & left-hip khaki canvas pouch."""
    belt_mat = base.MATS["BeltLeather_GPT"]
    brass = base.MATS["AntiqueBrass"]
    shell_red = base.MATS["ShellRed"]
    pouch_mat = base.MATS["CanvasPouch_GPT"]

    y0, y1 = 1.032, 1.098
    n_b = 44
    b_grid, b_uv = [], []
    for j, (y, r_off) in enumerate([(y0, 0.0), (y0 + 0.009, 0.006), (y1 - 0.009, 0.006), (y1, 0.0)]):
        row, uvr = [], []
        for i in range(n_b):
            a = math.tau * i / n_b
            ca, sa = math.cos(a), math.sin(a)
            sq = 1.0 + 0.045 * math.cos(a * 4.0)
            row.append(((0.182 * sq + r_off) * ca, y, 0.003 + (0.140 * sq + r_off) * sa))
            uvr.append((i / n_b * 3.0, j / 3.0))
        b_grid.append(row)
        b_uv.append(uvr)
    parts.append(tag_part(base.make_grid_surface("Waist_Belt", b_grid, b_uv, belt_mat, wrap_u=True, cap_bot=True, cap_top=True), "belt"))

    # Hollow rectangular brass buckle at front center (+Z)
    bz, by = 0.154, 1.065
    for nm, pos, sz in [
        ("Buckle_Top", (0.0, by + 0.034, bz), (0.066, 0.010, 0.012)),
        ("Buckle_Bot", (0.0, by - 0.034, bz), (0.066, 0.010, 0.012)),
        ("Buckle_L",   (0.029, by, bz),       (0.010, 0.078, 0.012)),
        ("Buckle_R",   (-0.029, by, bz),      (0.010, 0.078, 0.012)),
    ]:
        parts.append(tag_part(base.make_box(nm, pos, sz, brass, bevel=0.003), "belt"))
    parts.append(tag_part(base.make_cyl("Buckle_Prong", (-0.027, by, bz + 0.002), (0.025, by, bz + 0.004), 0.0038, brass, verts=8), "belt"))
    parts.append(tag_part(base.make_box("Belt_Keeper", (0.050, by, bz - 0.006), (0.014, 0.074, 0.018), belt_mat, bevel=0.004, rot_game=(0, 0.22, 0)), "belt"))

    # 5 shotgun shells on character's front-LEFT waist (+X)
    for idx in range(5):
        ang = 0.34 + idx * 0.130
        a_belt = math.pi * 0.5 - ang
        sq = 1.0 + 0.045 * math.cos(a_belt * 4.0)
        sx = (0.192 * sq) * math.sin(ang)
        sz = 0.003 + (0.150 * sq) * math.cos(ang)
        parts.append(tag_part(base.make_cyl(f"Shell_Red_{idx}",   (sx, 1.036, sz), (sx, 1.096, sz), 0.0102, shell_red, verts=12), "belt"))
        parts.append(tag_part(base.make_cyl(f"Shell_Brass_{idx}", (sx, 1.094, sz), (sx, 1.112, sz), 0.0108, brass, verts=12), "belt"))
        parts.append(tag_part(base.make_cyl(f"Shell_Rim_{idx}",   (sx, 1.110, sz), (sx, 1.114, sz), 0.0120, brass, verts=12), "belt"))
        parts.append(tag_part(base.make_cyl(f"Shell_Loop_{idx}",  (sx * 0.99, 1.050, sz * 0.99), (sx * 0.99, 1.082, sz * 0.99), 0.0118, belt_mat, verts=10), "belt"))

    # Left-hip khaki canvas flap pouch (+X)
    parts.append(tag_part(base.make_box("Pouch_Body", (0.198, 0.960, 0.060), (0.076, 0.144, 0.148), pouch_mat, bevel=0.016, rot_game=(0.04, 0.35, -0.06), smooth=True), "belt"))
    parts.append(tag_part(base.make_box("Pouch_Flap", (0.212, 0.995, 0.072), (0.066, 0.088, 0.152), pouch_mat, bevel=0.015, rot_game=(0.04, 0.35, -0.14), smooth=True), "belt"))
    parts.append(tag_part(base.make_cyl("Pouch_Stud", (0.236, 0.960, 0.088), (0.246, 0.960, 0.094), 0.0075, brass, verts=10), "belt"))
    for off_z in (-0.038, 0.038):
        parts.append(tag_part(base.make_box(f"Pouch_Loop_{off_z:.2f}", (0.194, 1.055, 0.058 + off_z), (0.020, 0.078, 0.022), pouch_mat, bevel=0.004, rot_game=(0, 0.35, 0)), "belt"))


def build_gta_scarf(parts):
    """Chunky ribbed brick-red knit wool scarf wrapped snugly on collarbone + draped fringed tail."""
    scarf_mat = base.MATS["RedScarf_GPT"]

    coils = [
        (1.495,  0.14,  0.07, 0.120, 0.124, 0.037, 0.0),
        (1.530,  0.10, -0.05, 0.106, 0.112, 0.033, 1.4),
        (1.556,  0.05,  0.05, 0.094, 0.100, 0.025, 2.8),
    ]
    for idx, (yc, tx, tz, rx, rz, tr, ph) in enumerate(coils):
        n_ring, n_tube = 40, 14
        grid, uvs = [], []
        for j in range(n_ring):
            t = j / n_ring
            a = t * math.tau
            wob_y = 0.009 * math.sin(a * 2.0 + ph) + 0.005 * math.cos(a * 3.0 - ph)
            wob_r = 1.0 + 0.048 * math.sin(a * 3.0 + ph)
            cx = rx * wob_r * math.cos(a)
            cz = 0.004 + rz * wob_r * math.sin(a)
            cy = yc + wob_y + cz * math.sin(tx) + cx * math.sin(tz)
            a_next = a + 0.02
            tang = Vector((rx * (math.cos(a_next) - math.cos(a)), 0.009 * (math.sin(a_next * 2.0 + ph) - math.sin(a * 2.0 + ph)), rz * (math.sin(a_next) - math.sin(a)))).normalized()
            rad_v = tang.cross(Vector((0, 1, 0))).normalized()
            binorm = rad_v.cross(tang).normalized()
            row, uvr = [], []
            for i in range(n_tube):
                b = math.tau * i / n_tube
                rr = tr * (1.0 + 0.068 * math.sin(a * 22.0 + b * 2.0))
                pt = Vector((cx, cy, cz)) + rad_v * (math.cos(b) * rr * 0.92) + binorm * (math.sin(b) * rr * 1.10)
                row.append((pt.x, pt.y, pt.z))
                uvr.append((t * 3.5, i / n_tube))
            grid.append(row)
            uvs.append(uvr)
        grid.append(grid[0])
        uvs.append([(3.5, i / n_tube) for i in range(n_tube)])
        parts.append(tag_part(base.make_grid_surface(f"Scarf_Coil_{idx}", grid, uvs, scarf_mat, wrap_u=True), "scarf"))

    # Draped chest tail on right chest (-X)
    m_t, n_t = 18, 16
    tail_grid, tail_uv = [], []
    for j in range(m_t):
        v = j / (m_t - 1)
        y = 1.505 - v * 0.330
        cx = -0.095 - 0.015 * math.sin(v * math.pi * 0.85) + 0.007 * v
        cz = 0.136 + 0.032 * math.sin(v * math.pi * 0.72) + 0.012 * (1.0 - v)
        half_w = 0.040 + 0.013 * v
        half_t = 0.015 * (1.0 - 0.18 * v)
        row, uvr = [], []
        for i in range(n_t):
            a = math.tau * i / n_t
            pleat = 0.006 * math.sin(a * 3.0 + v * 4.0)
            lx, lz = math.cos(a) * half_w, math.sin(a) * half_t + pleat
            rot_y = 0.28
            row.append((cx + lx * math.cos(rot_y) + lz * math.sin(rot_y), y, cz - lx * math.sin(rot_y) + lz * math.cos(rot_y)))
            uvr.append((i / n_t, v * 2.2))
        tail_grid.append(row)
        tail_uv.append(uvr)
    parts.append(tag_part(base.make_grid_surface("Scarf_Tail", tail_grid, tail_uv, scarf_mat, wrap_u=True, cap_bot=True, cap_top=True), "scarf"))

    for k in range(11):
        fk = (k / 10.0) * 2.0 - 1.0
        rot_y = 0.28
        bx = -0.099 + fk * 0.048 * math.cos(rot_y)
        bz = 0.160 - fk * 0.048 * math.sin(rot_y) + 0.004 * math.sin(k * 1.9)
        tlen = 0.060 + 0.012 * math.sin(k * 2.7)
        parts.append(tag_part(base.make_cyl(f"Scarf_Fringe_{k}", (bx, 1.182, bz), (bx + 0.004 * math.sin(k * 1.5), 1.182 - tlen, bz + 0.004 * math.cos(k * 2.1)), 0.0044, scarf_mat, r2=0.0028, verts=6), "scarf"))


def build_gta_head_and_hat(parts):
    """Sculpted realistic 1:7.8 male head (y=1.525..1.860) + plush dog-fur Ushanka with 3D red star."""
    # Reuse our refined V3 head & Ushanka geometry cleanly scaled/positioned for 1.86m GTA stature!
    y_bot, y_top = 1.525, 1.855
    m, n = 44, 52
    profile_keys = [
        (0.00, -0.006, 0.062, 0.062),
        (0.11, -0.003, 0.055, 0.058),
        (0.21,  0.000, 0.054, 0.060),
        (0.25,  0.018, 0.052, 0.074),
        (0.31,  0.013, 0.064, 0.088),
        (0.41,  0.007, 0.075, 0.097),
        (0.51,  0.002, 0.080, 0.101),
        (0.63, -0.002, 0.080, 0.102),
        (0.76, -0.007, 0.077, 0.099),
        (0.88, -0.011, 0.062, 0.080),
        (0.96, -0.011, 0.032, 0.040),
        (1.00, -0.011, 0.006, 0.007),
    ]

    def interp_profile(v):
        for k in range(len(profile_keys) - 1):
            v0, z0, rx0, rz0 = profile_keys[k]
            v1, z1, rx1, rz1 = profile_keys[k + 1]
            if v <= v1 or k == len(profile_keys) - 2:
                t = max(0.0, min(1.0, (v - v0) / max(1e-6, v1 - v0)))
                s = t * t * (3.0 - 2.0 * t)
                return (z0 + (z1 - z0) * s, rx0 + (rx1 - rx0) * s, rz0 + (rz1 - rz0) * s)
        return profile_keys[-1][1:]

    grid, uvs = [], []
    for j in range(m):
        v = j / (m - 1)
        y = y_bot + (y_top - y_bot) * v
        cz, rx, rz = interp_profile(v)
        row, uvr = [], []
        for i in range(n):
            u = i / n
            ang = (u - 0.50) * math.tau
            sx, sz = math.sin(ang), math.cos(ang)
            x, z = rx * sx, cz + rz * sz
            if sz > 0.0:
                du = u - 0.50
                chin_bump = math.exp(-((du / 0.038) ** 2 + ((v - 0.285) / 0.036) ** 2))
                jaw_corner = math.exp(-(((abs(du) - 0.135) / 0.045) ** 2 + ((v - 0.340) / 0.048) ** 2))
                z += 0.014 * chin_bump
                x += (1.0 if du >= 0 else -1.0) * 0.0045 * jaw_corner
                brow_ridge = math.exp(-((v - 0.568) / 0.028) ** 2) * math.exp(-((du / 0.125) ** 2))
                z += 0.012 * brow_ridge
                socket_r = math.exp(-(((du + 0.055) / 0.032) ** 2 + ((v - 0.525) / 0.025) ** 2))
                socket_l = math.exp(-(((du - 0.055) / 0.032) ** 2 + ((v - 0.525) / 0.025) ** 2))
                z -= 0.017 * (socket_r + socket_l)
                cheek_r = math.exp(-(((du + 0.092) / 0.042) ** 2 + ((v - 0.462) / 0.038) ** 2))
                cheek_l = math.exp(-(((du - 0.092) / 0.042) ** 2 + ((v - 0.462) / 0.038) ** 2))
                z += 0.0085 * (cheek_r + cheek_l)
                nose_bridge = math.exp(-((du / 0.016) ** 2)) * math.exp(-(((v - 0.485) / 0.050) ** 2))
                nose_tip = math.exp(-(((du / 0.019) ** 2) + ((v - 0.440) / 0.023) ** 2))
                ala_r = math.exp(-(((du + 0.021) / 0.012) ** 2 + ((v - 0.432) / 0.015) ** 2))
                ala_l = math.exp(-(((du - 0.021) / 0.012) ** 2 + ((v - 0.432) / 0.015) ** 2))
                z += 0.019 * nose_bridge + 0.017 * nose_tip + 0.008 * (ala_r + ala_l)
                under_n = math.exp(-(((du / 0.024) ** 2) + ((v - 0.408) / 0.012) ** 2))
                z -= 0.0065 * under_n
                lip_u = math.exp(-(((du / 0.033) ** 2) + ((v - 0.366) / 0.010) ** 2))
                lip_l = math.exp(-(((du / 0.029) ** 2) + ((v - 0.344) / 0.011) ** 2))
                mouth_c = math.exp(-(((du / 0.034) ** 2) + ((v - 0.355) / 0.004) ** 2))
                z += 0.0085 * lip_u + 0.0080 * lip_l - 0.0065 * mouth_c
                adam = math.exp(-(((du / 0.022) ** 2) + ((v - 0.145) / 0.032) ** 2))
                z += 0.0045 * adam
            row.append((x, y, z))
            uvr.append((u, v))
        grid.append(row)
        uvs.append(uvr)
    parts.append(tag_part(base.make_grid_surface("Head_Sculpt", grid, uvs, base.MATS["Face_ChenDashan"], wrap_u=True, cap_bot=True, cap_top=True), "head_neck"))

    # Eyes, eyelids, lashes & 3D brows (100% Head bone!)
    eye_y = y_bot + (y_top - y_bot) * 0.525
    lid_mat = base.MATS["SkinEyelid"]
    brow_mat = base.MATS["DarkBrowHair"]
    for side in (-1, 1):
        ex = side * 0.0285
        ez = 0.0790
        parts.append(tag_part(base.make_sphere(f"Eye_Sclera_{side}", (ex, eye_y, ez), (0.0108, 0.0084, 0.0098), base.MATS["EyeSclera"], seg=14, rings=10), "head"))
        parts.append(tag_part(base.make_sphere(f"Eye_Iris_{side}",   (ex, eye_y, ez + 0.0070), (0.0056, 0.0056, 0.0038), base.MATS["EyeIris"], seg=12, rings=8), "head"))
        parts.append(tag_part(base.make_sphere(f"Eye_Pupil_{side}",  (ex, eye_y, ez + 0.0096), (0.0027, 0.0027, 0.0017), base.MATS["EyePupil"], seg=10, rings=6), "head"))
        u_lid = [
            (ex - side * 0.0128, eye_y + 0.0009, ez + 0.0060),
            (ex - side * 0.0052, eye_y + 0.0062, ez + 0.0102),
            (ex + side * 0.0052, eye_y + 0.0059, ez + 0.0100),
            (ex + side * 0.0128, eye_y + 0.0006, ez + 0.0056),
        ]
        parts.append(tag_part(base.make_tube(f"UpperLid_{side}", u_lid, [0.0017, 0.0027, 0.0026, 0.0016], lid_mat, n=8), "head"))
        parts.append(tag_part(base.make_tube(f"UpperLash_{side}", [(p[0], p[1] - 0.0017, p[2] + 0.0008) for p in u_lid], [0.0008, 0.0011, 0.0011, 0.0008], brow_mat, n=6), "head"))
        l_lid = [
            (ex - side * 0.0118, eye_y - 0.0009, ez + 0.0056),
            (ex - side * 0.0048, eye_y - 0.0064, ez + 0.0094),
            (ex + side * 0.0048, eye_y - 0.0062, ez + 0.0092),
            (ex + side * 0.0118, eye_y - 0.0011, ez + 0.0054),
        ]
        parts.append(tag_part(base.make_tube(f"LowerLid_{side}", l_lid, [0.0013, 0.0019, 0.0019, 0.0013], lid_mat, n=8), "head"))
        brow_pts = [
            (ex - side * 0.0165, eye_y + 0.0145, ez + 0.0215),
            (ex - side * 0.0050, eye_y + 0.0172, ez + 0.0225),
            (ex + side * 0.0070, eye_y + 0.0170, ez + 0.0195),
            (ex + side * 0.0175, eye_y + 0.0140, ez + 0.0135),
        ]
        parts.append(tag_part(base.make_tube(f"Brow3D_{side}", brow_pts, [0.0034, 0.0042, 0.0036, 0.0022], brow_mat, n=8), "head"))
        parts.append(tag_part(base.make_sphere(f"Ear_{side}", (side * 0.080, y_bot + (y_top - y_bot) * 0.48, -0.006), (0.010, 0.024, 0.016), base.MATS["Face_ChenDashan"], seg=10, rings=8), "head"))

    # Snug, well-proportioned dog-fur Ushanka (NOT oversized mushroom!)
    m_c, n_c = 14, 28
    crown_prof = [
        (1.745, -0.011, 0.089, 0.105),
        (1.785, -0.013, 0.095, 0.111),
        (1.828, -0.014, 0.088, 0.103),
        (1.860, -0.014, 0.068, 0.079),
        (1.878, -0.014, 0.032, 0.038),
        (1.886, -0.014, 0.006, 0.007),
    ]
    c_grid, c_uv = [], []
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
        c_grid.append(row)
        c_uv.append(uvr)
    parts.append(tag_part(base.make_grid_surface("Hat_Crown", c_grid, c_uv, base.MATS["MilitaryCoat_GPT"], wrap_u=True, cap_bot=True, cap_top=True), "head"))

    # Curved front fur visor (seamless front UV)
    v_grid, v_uv = [], []
    for j in range(16):
        v = j / 15.0
        y = 1.728 + v * 0.132
        bulge_v = math.sin(v * math.pi) ** 0.52
        row, uvr = [], []
        for i in range(32):
            u = i / 32.0
            a = (u + 0.5) * math.tau
            ang_front = math.sin(a) * 1.00 * (1.0 - 0.10 * (v ** 1.3))
            thick = (0.025 + 0.020 * bulge_v) * (0.5 + 0.5 * math.cos(a))
            r_b = 0.097 + thick
            x = r_b * math.sin(ang_front) * 0.94
            z = -0.008 + r_b * math.cos(ang_front) * 1.09
            row.append((x, y - 0.010 * (math.sin(a) ** 2) * v, z))
            uvr.append((x * 3.8 + 0.5, v * 1.2))
        v_grid.append(row)
        v_uv.append(uvr)
    parts.append(tag_part(base.make_fuzzy_fur_mesh("Hat_FrontFur", v_grid, v_uv, base.MATS["DogFur_GPT"], None, clump_amp=0.0085, seed=201), "head"))

    # Cheek-hugging earflaps
    for side in (-1, 1):
        ef_grid, ef_uv = [], []
        for j in range(16):
            v = j / 15.0
            y = 1.612 + v * 0.195
            bulge = math.sin(v * math.pi) ** 0.45
            cx = side * (0.092 + 0.015 * (1.0 - v * 0.55))
            cz = -0.008 + 0.011 * (1.0 - v)
            rx, rz = 0.022 + 0.018 * bulge, 0.039 + 0.024 * bulge
            row, uvr = [], []
            for i in range(20):
                a = math.tau * i / 20.0
                row.append((cx + rx * math.cos(a), y, cz + rz * math.sin(a)))
                uvr.append((i / 20.0 * 1.5, v * 1.5))
            ef_grid.append(row)
            ef_uv.append(uvr)
        parts.append(tag_part(base.make_fuzzy_fur_mesh(f"Hat_EarFlap_{side}", ef_grid, ef_uv, base.MATS["DogFur_GPT"], None, clump_amp=0.009, seed=210 + side), "head"))

    # Back fur nape band
    b_grid, b_uv = [], []
    for j in range(12):
        v = j / 11.0
        y = 1.678 + v * 0.110
        bulge_v = math.sin(v * math.pi) ** 0.50
        row, uvr = [], []
        for i in range(24):
            u = i / 24.0
            a = (u + 0.5) * math.tau
            ang_back = math.pi + math.sin(a) * 1.15
            thick = (0.022 + 0.016 * bulge_v) * (0.5 + 0.5 * math.cos(a))
            r_b = 0.092 + thick
            x = r_b * math.sin(ang_back) * 0.96
            z = -0.010 + r_b * math.cos(ang_back) * 1.06
            row.append((x, y, z))
            uvr.append((x * 3.8 + 0.5, v * 1.2))
        b_grid.append(row)
        b_uv.append(uvr)
    parts.append(tag_part(base.make_fuzzy_fur_mesh("Hat_BackFur", b_grid, b_uv, base.MATS["DogFur_GPT"], None, clump_amp=0.008, seed=222), "head"))
    parts.append(tag_part(base.make_star_5("Hat_RedStar", (0.0, 1.798, 0.151), 0.024, 0.0098, 0.009, base.MATS["StarRedEnamel"]), "head"))


def build_gta_arm_apose(side, parts):
    """Build sculpted quilted sleeve + knit winter glove cleanly along the A-pose arm bones!
    side = +1 for Left (+X), -1 for Right (-X).
    """
    coat = base.MATS["MilitaryCoat_GPT"]
    glove = base.MATS["KnitGlove_GPT"]
    tag = "arm_L" if side > 0 else "arm_R"

    sh = Vector((side * 0.212, 1.455, -0.005))
    el = Vector((side * 0.305, 1.205,  0.004))
    wr = Vector((side * 0.365, 0.975,  0.025))
    hd = Vector((side * 0.388, 0.855,  0.035))

    # Build continuous quilted sleeve along spine of (inward shoulder anchor -> sh -> el -> wr)
    anchor_in = Vector((side * 0.145, 1.455, -0.005))
    # Sample 30 rings along the arm path with dense loops at shoulder & elbow for silky bending!
    pts_path = []
    radii_x = []
    radii_z = []
    # (seg_t, pt, rx, rz)
    samples = [
        (anchor_in,                              0.072, 0.082),
        (anchor_in.lerp(sh, 0.55),               0.078, 0.086),
        (sh,                                     0.078, 0.084),
        (sh.lerp(el, 0.22),                      0.074, 0.078),
        (sh.lerp(el, 0.48),                      0.071, 0.074),
        (sh.lerp(el, 0.76),                      0.068, 0.070),
        (sh.lerp(el, 0.90),                      0.066, 0.068),
        (el,                                     0.065, 0.067),  # elbow joint
        (el.lerp(wr, 0.12),                      0.064, 0.066),
        (el.lerp(wr, 0.35),                      0.062, 0.064),
        (el.lerp(wr, 0.65),                      0.058, 0.060),
        (el.lerp(wr, 0.90),                      0.055, 0.057),
        (wr,                                     0.050, 0.052),  # cuff rim tucked onto glove wrist
    ]

    # Interpolate smoothly to 28 rings
    sl_grid, sl_uv = [], []
    n_rad = 24
    m_rings = len(samples)
    for j, (co_g, rx, rz) in enumerate(samples):
        v = j / (m_rings - 1)
        p_prev = samples[max(0, j - 1)][0]
        p_next = samples[min(m_rings - 1, j + 1)][0]
        tang = (p_next - p_prev).normalized()
        # Reference forward (+Z game) to build clean orthonormal ring frame
        fwd = Vector((0, 0, 1))
        out_ax = tang.cross(fwd).normalized()
        fwd_ax = out_ax.cross(tang).normalized()
        puff = 0.0048 * (abs(math.sin(v * 6.0 * math.pi)) ** 0.55) * math.sin(v * math.pi)
        row, uvr = [], []
        for i in range(n_rad):
            u = i / n_rad
            a = u * math.tau
            crease = 0.0025 * math.sin(a * 3.0 + v * 7.0) * math.sin(v * math.pi)
            pt = co_g + out_ax * ((rx + puff + crease) * math.cos(a)) + fwd_ax * ((rz + puff + crease) * math.sin(a))
            row.append((pt.x, pt.y, pt.z))
            uvr.append((u * 1.1, v * 1.25))
        sl_grid.append(row)
        sl_uv.append(uvr)
    parts.append(tag_part(base.make_grid_surface(f"Sleeve_{tag}", sl_grid, sl_uv, coat, wrap_u=True, cap_bot=True, cap_top=True), tag))

    # Sculpted knit winter glove aligned along Hand bone (wr -> hd)!
    h_dir = (hd - wr).normalized()
    h_fwd = Vector((0, 0, 1))
    h_side = h_dir.cross(h_fwd).normalized()  # points roughly along -side*X or +side*X
    if h_side.x * side < 0:
        h_side = -h_side
    h_fwd = h_side.cross(h_dir).normalized()
    if h_fwd.z < 0:
        h_fwd = -h_fwd
    in_ax = -h_side  # points inward toward palm grip!

    def Hpt(s_along, s_in, s_fwd):
        pt = wr + h_dir * s_along + in_ax * s_in + h_fwd * s_fwd
        return (pt.x, pt.y, pt.z)

    # Ribbed glove wrist cuff + sculpted palm + thumb + 4 curled fingers
    parts.append(tag_part(base.make_cyl(f"GloveCuff_{tag}", Hpt(-0.025, 0, 0), Hpt(0.022, 0, 0), 0.040, glove, r2=0.038, verts=16), tag))
    palm_pts = [Hpt(0.015, 0, 0), Hpt(0.055, 0.003, 0.004), Hpt(0.092, 0.006, 0.005)]
    parts.append(tag_part(base.make_tube(f"GlovePalm_{tag}", palm_pts, [0.036, 0.039, 0.035], glove, n=14), tag))

    # Thumb
    thumb_pts = [Hpt(0.038, 0.022, 0.024), Hpt(0.070, 0.036, 0.044), Hpt(0.098, 0.026, 0.048)]
    parts.append(tag_part(base.make_tube(f"GloveThumb_{tag}", thumb_pts, [0.0145, 0.013, 0.0105], glove, n=10), tag))

    # 4 natural curled fingers
    curl = 0.026 if side < 0 else 0.014
    for f_idx, fz in enumerate((-0.021, -0.007, 0.008, 0.022)):
        flen = 0.056 if f_idx in (1, 2) else (0.048 if f_idx == 3 else 0.042)
        fpts = [
            Hpt(0.088, 0.005, fz),
            Hpt(0.088 + flen * 0.55, 0.005 + curl * 0.5, fz + 0.004),
            Hpt(0.088 + flen, 0.005 + curl, fz),
        ]
        parts.append(tag_part(base.make_tube(f"GloveFinger_{tag}_{f_idx}", fpts, [0.0108, 0.0098, 0.0082], glove, n=8), tag))


def build_gta_leg(side, parts):
    """Build articulated long athletic leg: baggy bloused navy trousers + helical khaki puttees + lace-up winter boot!
    Dense knee & ankle edge loops for smooth GTA walk/run bending.
    """
    tag = "leg_L" if side > 0 else "leg_R"
    pants = base.MATS["NavyPants_GPT"]
    puttee = base.MATS["KhakiPuttee_GPT"]
    boot_mat = base.MATS["BootLeather_GPT"]
    sole_mat = base.MATS["BootSole"]
    lace_mat = base.MATS["BootLace"]
    brass = base.MATS["AntiqueBrass"]

    hip_x = side * 0.112
    knee_x = side * 0.120
    ank_x = side * 0.124

    # 1. Baggy bloused heavy winter wool trousers (y = 0.445..0.990, extra rings around knee y=0.505!)
    p_prof = [
        (0.438, knee_x, 0.006, 0.064, 0.068),  # tucked cleanly into top of puttee
        (0.472, knee_x, 0.012, 0.092, 0.095),  # pronounced bloused overhang right below knee!
        (0.505, knee_x, 0.014, 0.098, 0.100),  # KNEE JOINT CENTER
        (0.545, knee_x, 0.014, 0.100, 0.103),  # upper knee
        (0.625, hip_x * 0.4 + knee_x * 0.6, 0.010, 0.102, 0.106),  # mid thigh
        (0.735, hip_x * 0.7 + knee_x * 0.3, 0.006, 0.108, 0.112),  # upper thigh
        (0.855, hip_x, 0.002, 0.108, 0.112),   # hip
        (0.955, hip_x - side * 0.008, 0.000, 0.098, 0.102),        # hip joint cap inside pelvis
    ]
    m_p, n_p = 28, 28
    tr_grid, tr_uv = [], []
    for j in range(m_p):
        v = j / (m_p - 1)
        idx_f = v * (len(p_prof) - 1)
        k = min(len(p_prof) - 2, int(idx_f))
        f = idx_f - k
        s = f * f * (3.0 - 2.0 * f)
        y = p_prof[k][0] + (p_prof[k + 1][0] - p_prof[k][0]) * s
        cx = p_prof[k][1] + (p_prof[k + 1][1] - p_prof[k][1]) * s
        oz = p_prof[k][2] + (p_prof[k + 1][2] - p_prof[k][2]) * s
        rx = p_prof[k][3] + (p_prof[k + 1][3] - p_prof[k][3]) * s
        rz = p_prof[k][4] + (p_prof[k + 1][4] - p_prof[k][4]) * s
        row, uvr = [], []
        for i in range(n_p):
            u = i / n_p
            a = u * math.tau
            fold = (0.0075 * math.sin(a * 3.0 + v * 7.5 + side * 0.9) + 0.0052 * math.cos(a * 5.0 - v * 9.0)) * math.sin(v * math.pi)
            row.append((cx + (rx + fold) * math.cos(a), y, oz + (rz + fold) * math.sin(a)))
            uvr.append((u * 1.4, v * 1.4))
        tr_grid.append(row)
        tr_uv.append(uvr)
    parts.append(tag_part(base.make_grid_surface(f"Trouser_{tag}", tr_grid, tr_uv, pants, wrap_u=True, cap_bot=True, cap_top=True), tag))

    # 2. Helically-wrapped khaki cloth puttees (y = 0.210..0.468)
    m_g, n_g = 26, 24
    g_grid, g_uv = [], []
    for j in range(m_g):
        v = j / (m_g - 1)
        y = 0.210 + v * 0.258
        cx = ank_x + (knee_x - ank_x) * v
        r_base = 0.058 + 0.011 * (v ** 0.85)
        row, uvr = [], []
        for i in range(n_g):
            u = i / n_g
            a = u * math.tau
            spiral_phase = (v * 7.5 + u * side) % 1.0
            wrap_ridge = 0.0066 * (spiral_phase ** 0.55) * (1.0 - 0.85 * (spiral_phase ** 6.0))
            r = r_base + wrap_ridge + 0.002 * math.sin(a * 4.0 + v * 12.0)
            row.append((cx + r * math.cos(a), y, 0.005 + r * 1.04 * math.sin(a)))
            uvr.append((u * 1.5, v * 1.6))
        g_grid.append(row)
        g_uv.append(uvr)
    parts.append(tag_part(base.make_grid_surface(f"Puttee_{tag}", g_grid, g_uv, puttee, wrap_u=True, cap_bot=True, cap_top=True), tag))

    # 3. Lace-up leather winter boot (straight forward in bind pose so ankle/toe bend cleanly; animations add natural toe-out!)
    bs_prof = [
        (0.032, 0.022, 0.058, 0.090),
        (0.095, 0.014, 0.058, 0.076),
        (0.165, 0.008, 0.060, 0.070),
        (0.228, 0.005, 0.065, 0.072),
    ]
    bs_grid, bs_uv = [], []
    for j in range(14):
        v = j / 13.0
        idx_f = v * (len(bs_prof) - 1)
        k = min(len(bs_prof) - 2, int(idx_f))
        f = idx_f - k
        y = bs_prof[k][0] + (bs_prof[k + 1][0] - bs_prof[k][0]) * f
        cz = bs_prof[k][1] + (bs_prof[k + 1][1] - bs_prof[k][1]) * f
        rx = bs_prof[k][2] + (bs_prof[k + 1][2] - bs_prof[k][2]) * f
        rz = bs_prof[k][3] + (bs_prof[k + 1][3] - bs_prof[k][3]) * f
        row, uvr = [], []
        for i in range(22):
            a = math.tau * i / 22.0
            row.append((ank_x + rx * math.cos(a), y, cz + rz * math.sin(a)))
            uvr.append((i / 22.0 * 1.4, v * 0.75 + 0.15))
        bs_grid.append(row)
        bs_uv.append(uvr)
    parts.append(tag_part(base.make_grid_surface(f"BootShaft_{tag}", bs_grid, bs_uv, boot_mat, wrap_u=True, cap_bot=True, cap_top=True), tag))

    foot_prof = [
        (-0.072, 0.068, 0.044, 0.040),
        (-0.040, 0.070, 0.058, 0.046),
        ( 0.025, 0.072, 0.060, 0.050),
        ( 0.090, 0.060, 0.060, 0.040),
        ( 0.145, 0.052, 0.054, 0.032),
        ( 0.180, 0.046, 0.040, 0.024),
        ( 0.196, 0.042, 0.015, 0.013),
    ]
    ft_grid, ft_uv = [], []
    for j in range(18):
        t = j / 17.0
        idx_f = t * (len(foot_prof) - 1)
        k = min(len(foot_prof) - 2, int(idx_f))
        f = idx_f - k
        s = f * f * (3.0 - 2.0 * f)
        z = foot_prof[k][0] + (foot_prof[k + 1][0] - foot_prof[k][0]) * s
        cy = foot_prof[k][1] + (foot_prof[k + 1][1] - foot_prof[k][1]) * s
        rx = foot_prof[k][2] + (foot_prof[k + 1][2] - foot_prof[k][2]) * s
        ry = foot_prof[k][3] + (foot_prof[k + 1][3] - foot_prof[k][3]) * s
        row, uvr = [], []
        for i in range(20):
            a = math.tau * i / 20.0
            ca, sa = math.cos(a), math.sin(a)
            row.append((ank_x + rx * ca, max(0.026, cy + ry * sa), z))
            uvr.append((i / 20.0, t * 0.45))
        ft_grid.append(row)
        ft_uv.append(uvr)
    parts.append(tag_part(base.make_grid_surface(f"BootFoot_{tag}", ft_grid, ft_uv, boot_mat, wrap_u=True, cap_bot=True, cap_top=True), tag))

    # Molded chunky rubber sole flat at Y = 0
    sl_grid, sl_uv = [], []
    for j, (y_s, sr) in enumerate([(0.006, 0.96), (0.016, 1.02), (0.028, 1.03), (0.034, 0.98)]):
        row, uvr = [], []
        for i in range(24):
            a = math.tau * i / 24.0
            ca, sa = math.cos(a), math.sin(a)
            arch = 1.0 - 0.12 * math.exp(-((sa + 0.12) / 0.25) ** 2)
            row.append((ank_x + 0.063 * sr * arch * ca, y_s, 0.058 + 0.144 * sr * sa))
            uvr.append((i / 24.0, j / 3.0))
        sl_grid.append(row)
        sl_uv.append(uvr)
    parts.append(tag_part(base.make_grid_surface(f"BootSole_{tag}", sl_grid, sl_uv, sole_mat, wrap_u=True, cap_bot=True, cap_top=True), tag))

    for lz in (-0.055, -0.022, 0.058, 0.095, 0.132, 0.168):
        lw = 0.108 if lz < 0.15 else 0.078
        parts.append(tag_part(base.make_box(f"Lug_{tag}_{lz:.2f}", (ank_x, 0.005, lz), (lw, 0.010, 0.022), sole_mat, bevel=0.002), tag))

    for idx in range(5):
        ly = 0.102 + idx * 0.025
        lz = 0.092 - idx * 0.006
        for es in (-1, 1):
            parts.append(tag_part(base.make_cyl(f"Eyelet_{tag}_{idx}_{es}", (ank_x + es * 0.022, ly, lz - 0.004), (ank_x + es * 0.022, ly, lz + 0.005), 0.0042, brass, verts=8), tag))
        if idx < 4:
            parts.append(tag_part(base.make_cyl(f"LaceA_{tag}_{idx}", (ank_x - 0.021, ly, lz + 0.004), (ank_x + 0.021, ly + 0.025, lz - 0.002), 0.0034, lace_mat, verts=6), tag))
            parts.append(tag_part(base.make_cyl(f"LaceB_{tag}_{idx}", (ank_x + 0.021, ly, lz + 0.004), (ank_x - 0.021, ly + 0.025, lz - 0.002), 0.0034, lace_mat, verts=6), tag))


def build_gta_basket_and_straps(arm_obj, parts):
    """Woven bamboo basket parented to Chest bone + skinned canvas shoulder straps."""
    bamboo = base.MATS["WovenBamboo_GPT"]
    strap_mat = base.MATS["CanvasPouch_GPT"]
    brass = base.MATS["AntiqueBrass"]

    # Basket Empty parented directly to Chest bone so Three.js loot bundles follow torso lean & twist!
    basket = base.make_empty("Basket", (0.0, 1.29, -0.275))
    basket.parent = arm_obj
    basket.parent_type = "BONE"
    basket.parent_bone = "Chest"
    # Compensate parent_inverse so Basket stays at exact world P((0, 1.29, -0.275))!
    bpy.context.view_layer.update()
    bone_mat = arm_obj.matrix_world @ arm_obj.pose.bones["Chest"].matrix
    # In Blender, bone-parenting attaches to bone TAIL!
    tail_mat = bone_mat @ Matrix.Translation((0, arm_obj.data.bones["Chest"].length, 0))
    basket.matrix_parent_inverse = tail_mat.inverted()
    basket.location = P((0.0, 1.29, -0.275))

    m_b, n_b = 20, 32
    b_prof = [
        (1.045, -0.250, 0.110, 0.088),
        (1.115, -0.258, 0.132, 0.106),
        (1.215, -0.270, 0.154, 0.122),
        (1.330, -0.282, 0.175, 0.138),
        (1.445, -0.294, 0.192, 0.148),
        (1.525, -0.300, 0.202, 0.156),
    ]
    outer_grid, outer_uv = [], []
    for j in range(m_b):
        v = j / (m_b - 1)
        idx_f = v * (len(b_prof) - 1)
        k = min(len(b_prof) - 2, int(idx_f))
        f = idx_f - k
        y, cz, rx, rz = [b_prof[k][c] + (b_prof[k + 1][c] - b_prof[k][c]) * f for c in range(4)]
        weave_h = 0.0045 * math.sin(v * 14.0 * math.tau)
        row, uvr = [], []
        for i in range(n_b):
            u = i / n_b
            a = u * math.tau
            stave = 0.003 * (abs(math.sin(a * 9.0)) ** 3.0)
            back_flat = 0.84 if math.sin(a) > 0 else 1.0
            row.append(((rx + weave_h + stave) * math.cos(a), y, cz + (rz * back_flat + weave_h + stave) * math.sin(a)))
            uvr.append((u * 2.4, v * 1.8))
        outer_grid.append(row)
        outer_uv.append(uvr)
    shell = base.make_grid_surface("Bamboo_Basket_Shell", outer_grid, outer_uv, bamboo, basket, wrap_u=True, cap_bot=True, cap_top=False)
    bpy.context.view_layer.objects.active = shell
    sol = shell.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.015
    sol.offset = -1.0
    bpy.ops.object.modifier_apply(modifier=sol.name)

    rim_pts = []
    for i in range(33):
        a = math.tau * (i % 32) / 32.0
        back_flat = 0.84 if math.sin(a) > 0 else 1.0
        rim_pts.append((0.205 * math.cos(a), 1.528, -0.300 + 0.159 * back_flat * math.sin(a)))
    base.make_tube("Basket_BraidedRim", rim_pts, [0.018] * len(rim_pts), bamboo, basket, n=10, cap=False, uv_v_scale=4.0, rib_amp=0.10, rib_freq=28.0)
    band_pts = [(p[0] * 0.985, 1.490, p[2] * 0.995 - 0.002) for p in rim_pts]
    base.make_tube("Basket_SubRim", band_pts, [0.011] * len(band_pts), bamboo, basket, n=8, cap=False, uv_v_scale=4.0)

    # Shoulder straps skinned to torso/chest
    for side in (-1, 1):
        pts_strap = [
            (side * 0.152, 1.470, -0.190),
            (side * 0.162, 1.500, -0.085),
            (side * 0.158, 1.505,  0.010),
            (side * 0.154, 1.448,  0.118),
            (side * 0.160, 1.340,  0.152),
            (side * 0.175, 1.215,  0.138),
            (side * 0.198, 1.120,  0.055),
            (side * 0.184, 1.078, -0.085),
            (side * 0.135, 1.078, -0.200),
        ]
        s_grid, s_uv = [], []
        p_vec = [P(p) for p in pts_strap]
        for j, co in enumerate(p_vec):
            d = (p_vec[min(j + 1, len(p_vec) - 1)] - p_vec[max(0, j - 1)]).normalized()
            out_n = Vector((co.x * 1.1, co.y, (co.z - 1.30) * 0.45)).normalized()
            side_ax = d.cross(out_n).normalized()
            out_ax = side_ax.cross(d).normalized()
            hw, ht = 0.020, 0.006
            row, uvr = [], []
            for k, (su, sv) in enumerate([(-hw, -ht), (hw, -ht), (hw, ht), (-hw, ht)]):
                pt = co + side_ax * su + out_ax * sv
                row.append((pt.x, pt.z, -pt.y))
                uvr.append((k * 0.25, j / (len(p_vec) - 1) * 3.0))
            s_grid.append(row)
            s_uv.append(uvr)
        parts.append(tag_part(base.make_grid_surface(f"Basket_Strap_{side}", s_grid, s_uv, strap_mat, wrap_u=True, cap_bot=True, cap_top=True), "torso"))
        parts.append(tag_part(base.make_box(f"Strap_Buckle_{side}", (side * 0.158, 1.380, 0.150), (0.046, 0.032, 0.014), brass, bevel=0.003, rot_game=(-0.18, side * 0.25, 0)), "torso"))

    return basket


def build_gta_gun(arm_obj):
    """Build detailed wooden-stock hunting shotgun + toggleable weapon parts parented to GunSocket bone!"""
    gx, gy, gz = -0.376, 0.915, 0.038
    gun = base.make_empty("GunGroup", (gx, gy, gz))
    gun.parent = arm_obj
    gun.parent_type = "BONE"
    gun.parent_bone = "GunSocket"
    bpy.context.view_layer.update()
    bone_mat = arm_obj.matrix_world @ arm_obj.pose.bones["GunSocket"].matrix
    tail_mat = bone_mat @ Matrix.Translation((0, arm_obj.data.bones["GunSocket"].length, 0))
    gun.matrix_parent_inverse = tail_mat.inverted()
    gun.location = P((gx, gy, gz))

    wood = base.MATS["GunWalnut_GPT"]
    steel = base.MATS["GunSteel_GPT"]
    brass = base.MATS["AntiqueBrass"]
    sling = base.MATS["BeltLeather_GPT"]
    bright = base.MATS["BrightSteel"]

    # Buttstock aligned so grip sits right inside Hand_R palm at (gx, gy, gz), barrel along +Z!
    stock_grid, stock_uv = [], []
    st_prof = [
        (gz - 0.340, gy - 0.044, 0.021, 0.060),
        (gz - 0.220, gy - 0.032, 0.023, 0.052),
        (gz - 0.095, gy - 0.014, 0.020, 0.034),
        (gz + 0.010, gy + 0.004, 0.021, 0.032),
    ]
    for j, (sz, sy, rx, ry) in enumerate(st_prof):
        row, uvr = [], []
        for i in range(16):
            a = math.tau * i / 16.0
            row.append((gx + rx * math.cos(a), sy + ry * math.sin(a), sz))
            uvr.append((i / 16.0, j / 3.0))
        stock_grid.append(row)
        stock_uv.append(uvr)
    base.make_grid_surface("Gun_Buttstock", stock_grid, stock_uv, wood, gun, wrap_u=True, cap_bot=True, cap_top=True)
    base.make_box("Gun_Buttplate", (gx, gy - 0.044, gz - 0.347), (0.044, 0.122, 0.014), steel, gun, bevel=0.004)

    base.make_box("Gun_Receiver", (gx, gy + 0.014, gz + 0.105), (0.046, 0.068, 0.195), steel, gun, bevel=0.008, smooth=True)
    base.make_box("Gun_TopLever", (gx, gy + 0.052, gz + 0.042), (0.016, 0.015, 0.064), steel, gun, bevel=0.003)
    base.make_cyl("Gun_Hammer", (gx, gy + 0.035, gz + 0.012), (gx, gy + 0.066, gz - 0.008), 0.0085, steel, gun, verts=10)

    # Vintage 1983 PU/PSO-style optical hunting scope mounted atop receiver!
    scope_y = gy + 0.092
    # Dual blued-steel scope mount rings & side rail
    for rz in (gz + 0.075, gz + 0.175):
        base.make_box(f"Scope_Mount_{rz:.2f}", (gx, gy + 0.064, rz), (0.024, 0.042, 0.020), steel, gun, bevel=0.003)
        base.make_cyl(f"Scope_Ring_{rz:.2f}", (gx, scope_y, rz - 0.012), (gx, scope_y, rz + 0.012), 0.020, steel, gun, verts=14)
    # Main optical scope tube, flared front objective bell & rubber eyepiece cup
    base.make_cyl("Scope_Tube", (gx, scope_y, gz + 0.015), (gx, scope_y, gz + 0.250), 0.0155, steel, gun, r2=0.0165, verts=16)
    base.make_cyl("Scope_Objective", (gx, scope_y, gz + 0.245), (gx, scope_y, gz + 0.320), 0.0165, steel, gun, r2=0.0235, verts=16)
    base.make_cyl("Scope_Eyepiece", (gx, scope_y, gz - 0.042), (gx, scope_y, gz + 0.020), 0.0195, steel, gun, r2=0.0160, verts=16)
    # Tinted optical glass front & rear lenses (glossy dark cyan-green lens sheen)
    lens_mat = base.make_plain_mat("ScopeGlass", (0.05, 0.14, 0.12), rough=0.05, metal=0.25, spec=0.95)
    base.make_cyl("Scope_LensFront", (gx, scope_y, gz + 0.312), (gx, scope_y, gz + 0.318), 0.0205, lens_mat, gun, verts=14)
    base.make_cyl("Scope_LensRear",  (gx, scope_y, gz - 0.040), (gx, scope_y, gz - 0.035), 0.0165, lens_mat, gun, verts=14)
    # Brass elevation & windage adjustment turrets
    base.make_cyl("Scope_TurretTop",  (gx, scope_y + 0.014, gz + 0.125), (gx, scope_y + 0.032, gz + 0.125), 0.0085, brass, gun, verts=10)
    base.make_cyl("Scope_TurretSide", (gx - 0.014, scope_y, gz + 0.125), (gx - 0.030, scope_y, gz + 0.125), 0.0080, brass, gun, verts=10)
    tg_pts = [(gx, gy - 0.020, gz + 0.002), (gx, gy - 0.052, gz + 0.026), (gx, gy - 0.054, gz + 0.074), (gx, gy - 0.020, gz + 0.096)]
    base.make_tube("Gun_TriggerGuard", tg_pts, [0.005] * 4, steel, gun, n=8)
    base.make_cyl("Gun_Trigger", (gx, gy - 0.016, gz + 0.058), (gx, gy - 0.044, gz + 0.046), 0.004, steel, gun, verts=8)

    base.make_box("Gun_Forend", (gx, gy - 0.002, gz + 0.355), (0.046, 0.050, 0.330), wood, gun, bevel=0.012, smooth=True)
    for bz in (gz + 0.25, gz + 0.48):
        base.make_cyl(f"Gun_Band_{bz:.2f}", (gx, gy + 0.024, bz - 0.010), (gx, gy + 0.024, bz + 0.010), 0.027, steel, gun, verts=14)

    barrel_main = base.make_empty("Barrel_Main", (gx, gy + 0.034, gz + 0.19), gun)
    base.make_cyl("Barrel_Tube", (gx, gy + 0.034, gz + 0.17), (gx, gy + 0.034, gz + 0.90), 0.018, steel, barrel_main, r2=0.015, verts=16)
    base.make_cyl("Under_Tube", (gx, gy + 0.006, gz + 0.46), (gx, gy + 0.006, gz + 0.77), 0.011, steel, barrel_main, r2=0.010, verts=12)
    base.make_box("Front_Sight", (gx, gy + 0.055, gz + 0.875), (0.010, 0.026, 0.020), steel, barrel_main, bevel=0.002)
    base.make_sphere("Sight_Bead", (gx, gy + 0.070, gz + 0.875), (0.005, 0.005, 0.005), brass, barrel_main, 8, 6)

    barrel_second = base.make_empty("Barrel_Second", (gx - 0.035, gy + 0.034, gz + 0.19), gun)
    base.make_cyl("Barrel_Tube_2", (gx - 0.035, gy + 0.034, gz + 0.17), (gx - 0.035, gy + 0.034, gz + 0.90), 0.0175, steel, barrel_second, r2=0.0145, verts=16)

    mag56 = base.make_empty("Gun_Mag56", (gx, gy - 0.068, gz + 0.19), gun)
    base.make_box("Mag_Body", (gx, gy - 0.102, gz + 0.22), (0.038, 0.165, 0.080), steel, mag56, bevel=0.006, rot_game=(0.24, 0, 0))
    base.make_cyl("Gas_Tube", (gx, gy + 0.060, gz + 0.21), (gx, gy + 0.060, gz + 0.59), 0.0125, steel, mag56, verts=12)
    base.make_cyl("Bayonet_Folded", (gx, gy + 0.002, gz + 0.53), (gx, gy + 0.002, gz + 0.88), 0.0095, bright, mag56, r2=0.003, verts=8)

    sling_pts = [
        (gx, gy - 0.072, gz - 0.275),
        (gx - 0.010, gy - 0.155, gz - 0.105),
        (gx - 0.014, gy - 0.190, gz + 0.155),
        (gx - 0.008, gy - 0.145, gz + 0.430),
        (gx, gy - 0.016, gz + 0.605),
    ]
    base.make_tube("Gun_LeatherSling", sling_pts, [0.0085, 0.0095, 0.0095, 0.0095, 0.0085], sling, gun, n=8, uv_v_scale=4.0)
    base.make_cyl("Sling_Swivel_R", (gx, gy - 0.062, gz - 0.275), (gx, gy - 0.082, gz - 0.275), 0.0065, brass, gun, verts=8)
    base.make_cyl("Sling_Swivel_F", (gx, gy - 0.004, gz + 0.605), (gx, gy - 0.024, gz + 0.605), 0.0065, brass, gun, verts=8)

    base.make_empty("MuzzlePoint", (gx, gy + 0.034, gz + 0.93), gun)
    return gun


# ---------------------------------------------------------------------------
# Deterministic Smooth Anatomical Vertex Skinning (Zero Joint Gaps!)
# ---------------------------------------------------------------------------

def assign_smooth_skin_weights(obj, part_tag, arm_obj):
    """Assign exact normalized smooth vertex weights to all 23 bones for a given body part."""
    # Ensure vertex groups exist for every bone
    vgs = {}
    for bname in BONE_JOINTS.keys():
        vg = obj.vertex_groups.get(bname)
        if vg is None:
            vg = obj.vertex_groups.new(name=bname)
        vgs[bname] = vg

    mw = obj.matrix_world
    # Arm bone vectors in game coordinates for arm projection
    arm_data = {}
    for s_tag, sign in (("arm_L", 1.0), ("arm_R", -1.0)):
        sh = Vector((sign * 0.212, 1.455, -0.005))
        el = Vector((sign * 0.305, 1.205,  0.004))
        wr = Vector((sign * 0.365, 0.975,  0.025))
        arm_data[s_tag] = (sh, el, wr, (el - sh).length, (wr - el).length)

    for v in obj.data.vertices:
        # Convert Blender world co (bx, by, bz) back to game coords (gx=bx, gy=bz, gz=-by)
        wco = mw @ v.co
        gx, gy, gz = wco.x, wco.z, -wco.y
        weights = {}

        if part_tag == "head":
            weights["Head"] = 1.0
        elif part_tag == "head_neck":
            # Smoothly blend Chest -> Neck -> Head along neck!
            t_head = smoothstep(1.575, 1.635, gy)
            t_neck = smoothstep(1.510, 1.565, gy)
            weights["Head"] = t_head
            weights["Neck"] = max(0.0, t_neck - t_head)
            weights["Chest"] = max(0.0, 1.0 - t_neck)
        elif part_tag == "scarf":
            t_neck = smoothstep(1.515, 1.585, gy) * 0.35
            weights["Neck"] = t_neck
            weights["Chest"] = 1.0 - t_neck
        elif part_tag == "belt":
            # Solidly locked to waist (75% Hips, 25% Spine) so shells & pouch stay crisp
            weights["Hips"] = 0.72
            weights["Spine"] = 0.28
        elif part_tag == "pelvis":
            # Blend center Hips + Left/Right Thighs smoothly!
            t_l = smoothstep(0.02, 0.14, gx) * smoothstep(0.95, 0.80, gy) * 0.55
            t_r = smoothstep(-0.02, -0.14, gx) * smoothstep(0.95, 0.80, gy) * 0.55
            weights["Thigh_L"] = t_l
            weights["Thigh_R"] = t_r
            weights["Hips"] = max(0.15, 1.0 - t_l - t_r)
        elif part_tag == "torso":
            # Smooth spine gradient from jacket hem (0.835) -> Hips -> Spine -> Spine1 -> Chest!
            w_spine = smoothstep(0.96, 1.10, gy)
            w_sp1   = smoothstep(1.14, 1.27, gy)
            w_chest = smoothstep(1.29, 1.41, gy)
            weights["Hips"]   = max(0.0, 1.0 - w_spine)
            weights["Spine"]  = max(0.0, w_spine - w_sp1)
            weights["Spine1"] = max(0.0, w_sp1 - w_chest)
            weights["Chest"]  = w_chest
            # Subtle upper-arm pull right at outer shoulder edges (smooth sleeve join!)
            if gy > 1.32 and abs(gx) > 0.17:
                sh_w = smoothstep(0.17, 0.245, abs(gx)) * smoothstep(1.32, 1.44, gy) * 0.42
                b_sh = "Shoulder_L" if gx > 0 else "Shoulder_R"
                for k in list(weights.keys()):
                    weights[k] *= (1.0 - sh_w)
                weights[b_sh] = sh_w
        elif part_tag in ("arm_L", "arm_R"):
            suf = "_L" if part_tag == "arm_L" else "_R"
            sh, el, wr, len_u, len_f = arm_data[part_tag]
            p_g = Vector((gx, gy, gz))
            # Project onto UpperArm & ForeArm piecewise centerline
            u_dir = (el - sh).normalized()
            f_dir = (wr - el).normalized()
            s_u = (p_g - sh).dot(u_dir)
            s_f = (p_g - el).dot(f_dir)
            if s_u < 0.0:
                # Inner shoulder cap blending smoothly into Chest/Shoulder!
                t_in = smoothstep(-0.075, 0.015, s_u)
                weights[f"UpperArm{suf}"] = t_in * 0.72
                weights[f"Shoulder{suf}"] = 0.28 + (1.0 - t_in) * 0.32
                weights["Chest"] = (1.0 - t_in) * 0.40
            elif s_u < len_u + 0.04 and s_f < 0.04:
                # UpperArm -> smooth Elbow blend into ForeArm!
                t_sh = smoothstep(0.0, 0.055, s_u)
                t_el = smoothstep(len_u - 0.055, len_u + 0.045, s_u)
                weights[f"Shoulder{suf}"] = (1.0 - t_sh) * 0.35
                weights[f"UpperArm{suf}"] = max(0.0, 1.0 - (1.0 - t_sh) * 0.35 - t_el)
                weights[f"ForeArm{suf}"]  = t_el
            else:
                # ForeArm -> smooth Wrist blend into Hand!
                t_el_in = smoothstep(-0.045, 0.055, s_f)
                t_wr = smoothstep(len_f - 0.032, len_f + 0.022, s_f)
                weights[f"UpperArm{suf}"] = (1.0 - t_el_in) * 0.45
                weights[f"ForeArm{suf}"]  = max(0.0, 1.0 - (1.0 - t_el_in) * 0.45 - t_wr)
                weights[f"Hand{suf}"]     = t_wr
        elif part_tag in ("leg_L", "leg_R"):
            suf = "_L" if part_tag == "leg_L" else "_R"
            # Hip cap (y>0.88) -> Thigh -> Knee (y=0.505) -> Shin -> Ankle (y=0.105) -> Foot -> Toe (z>0.118)
            w_hip   = smoothstep(0.87, 0.96, gy) * 0.45
            w_knee  = smoothstep(0.565, 0.445, gy)  # 0 above knee -> 1 below knee
            w_ankle = smoothstep(0.145, 0.070, gy)  # 0 above ankle -> 1 in foot
            w_toe   = smoothstep(0.098, 0.142, gz) * w_ankle  # toe flex zone

            w_foot  = max(0.0, w_ankle - w_toe)
            w_shin  = max(0.0, w_knee - w_ankle)
            w_thigh = max(0.0, (1.0 - w_knee) * (1.0 - w_hip))
            weights["Hips"]          = w_hip * (1.0 - w_knee)
            weights[f"Thigh{suf}"]   = w_thigh
            weights[f"Shin{suf}"]    = w_shin
            weights[f"Foot{suf}"]    = w_foot
            weights[f"Toe{suf}"]     = w_toe

        # Normalize & assign (max 4 influences per vertex for WebGL GPU skinning!)
        items = [(k, val) for k, val in weights.items() if val > 1e-4]
        items.sort(key=lambda kv: kv[1], reverse=True)
        items = items[:4]
        tot = sum(val for _, val in items) or 1.0
        for bname, val in items:
            vgs[bname].add([v.index], val / tot, "REPLACE")

    # Add Armature modifier & parent to armature
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    obj.parent = arm_obj


def join_and_skin_character(parts, arm_obj):
    """Assign exact anatomical skin weights per part, then join into ONE clean skinned mesh!"""
    for obj in parts:
        assign_smooth_skin_weights(obj, obj.get("skin_part", "torso"), arm_obj)

    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    hero_mesh = bpy.context.object
    hero_mesh.name = "Hunter_Body_Skinned"

    # Keep only ONE clean Armature modifier after joining
    for m in list(hero_mesh.modifiers):
        hero_mesh.modifiers.remove(m)
    mod = hero_mesh.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    hero_mesh.parent = arm_obj
    return hero_mesh


# ---------------------------------------------------------------------------
# 6 GTA-Style Skeletal Animation Clips (Keyframed & Pushed to NLA Tracks!)
# ---------------------------------------------------------------------------

def deg(d):
    return math.radians(d)


def set_pose(arm_obj, frame, poses, hips_loc=(0.0, 0.0, 0.0)):
    """Apply pose dict {bone_name: (rx_deg, ry_deg, rz_deg)} + Hips translation in game coords (dx, dy, dz) and insert keyframes."""
    bpy.context.scene.frame_set(frame)
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)

    # Hips local axes: +X = game +X, +Y = game +Y (up!), +Z = game +Z (forward!)
    hips = arm_obj.pose.bones["Hips"]
    hips.location = Vector((hips_loc[0], hips_loc[1], hips_loc[2]))
    hips.keyframe_insert(data_path="location", frame=frame)

    for bname, rot_d in poses.items():
        pb = arm_obj.pose.bones.get(bname)
        if pb:
            pb.rotation_euler = (deg(rot_d[0]), deg(rot_d[1]), deg(rot_d[2]))

    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)


def build_action(arm_obj, name, total_frames, frame_fn):
    """Create a looping Blender Action, bake smooth periodic keyframes, and push to an NLA track."""
    action = bpy.data.actions.new(name=name)
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    arm_obj.animation_data.action = action

    # Sample every 2 frames (+ exact end frame == frame 0 for 100% seamless loop!)
    frames = list(range(0, total_frames, 2))
    if frames[-1] != total_frames:
        frames.append(total_frames)
    for f in frames:
        phase = (f / total_frames) * math.tau
        poses, hips_loc = frame_fn(phase)
        set_pose(arm_obj, f, poses, hips_loc)

    # Make all fcurves smooth Bezier
    try:
        for fc in action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"
    except Exception:
        pass

    # Push to NLA track so glTF exports ALL 6 named AnimationClips cleanly!
    track = arm_obj.animation_data.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, 0, action)
    strip.action_frame_start = 0
    strip.action_frame_end = total_frames
    arm_obj.animation_data.action = None
    return action


def build_all_gta_animations(arm_obj):
    """Choreograph all 6 authentic GTA-style animations: Idle, Walk, Run, AimIdle, AimWalk, SitDrive."""
    bpy.context.scene.render.fps = 30

    # NOTE on bone rotation signs (verified from align_roll above!):
    #   Spine/Chest/Neck/Head/Hips: +X = lean FORWARD, +Y = twist LEFT (+X side back), +Z = lean RIGHT
    #   Thigh/Shin/UpperArm/ForeArm/Hand (pointing down):
    #       -X = swing FORWARD (raise thigh / raise arm / BEND ELBOW FORWARD!)
    #       +X = swing BACKWARD (extend thigh / BEND KNEE BACKWARD!)
    #       +Z = adduct/abduct (for Left arm +X side: -Z lowers arm toward ribs; for Right arm -X side: +Z lowers arm toward ribs!)
    #   Foot/Toe: +X = toe UP (dorsiflex), -X = toe DOWN (plantarflex)
    #   GunSocket: points +Z forward from Hand_R -> adjust pitch/yaw so rifle sits naturally in hand!

    # 1. IDLE — Relaxed athletic GTA stance (arms naturally lowered to sides, subtle swagger, shotgun low-ready!)
    def anim_idle(ph):
        br = math.sin(ph)
        sw = math.sin(ph * 0.5)
        poses = {
            "Hips":       (0.0,  -5.0,  1.2 + sw * 0.8),
            "Spine":      (2.0 + br * 1.0,  2.5, -0.8),
            "Spine1":     (1.5 + br * 0.8,  2.0, -0.4),
            "Chest":      (-1.5 - br * 1.2, 2.0,  0.0),
            "Neck":       (-1.0, -1.5,  0.0),
            "Head":       (0.0,  -1.0 + math.sin(ph) * 4.0, 0.0),

            # Natural athletic GTA stance (left foot slightly forward, knees soft!)
            "Thigh_L":    (-5.0,  4.0,  2.0),
            "Shin_L":     ( 7.0,  0.0,  0.0),
            "Foot_L":     (-2.0,  5.0,  0.0),

            "Thigh_R":    ( 3.0, -4.0, -2.0),
            "Shin_R":     ( 4.0,  0.0,  0.0),
            "Foot_R":     (-7.0, -5.0,  0.0),

            # Left arm (+X side): +Z brings arm INWARD smoothly from A-pose to relaxed hip hang!
            "Shoulder_L": (0.0, 0.0,  2.0),
            "UpperArm_L": (-4.0 + br * 1.2,  4.0,  14.5),
            "ForeArm_L":  (-16.0 - br * 1.8, 0.0,  -3.0),
            "Hand_L":     (0.0, 0.0, -4.0),

            # Right arm (-X side): -Z brings arm INWARD smoothly, carrying shotgun at natural low-ready!
            "Shoulder_R": (0.0, 0.0, -2.0),
            "UpperArm_R": (-6.0 + br * 1.0, -4.0, -13.5),
            "ForeArm_R":  (-22.0 - br * 1.2, 0.0,   3.0),
            "Hand_R":     ( 4.0, 0.0,  3.0),
            # GunSocket +X_local is -X_world: negative X pitches gun barrel DOWN toward low-ready!
            "GunSocket":  (-42.0, 6.0, 0.0),
        }
        hips_loc = (0.008 * sw, -0.014 + 0.005 * br, 0.0)
        return poses, hips_loc

    # 2. WALK — True weighted GTA swagger walk (knee bend, heel strike, toe push-off, pelvis bob/sway, spine counter-twist!)
    def anim_walk(ph):
        s = math.sin(ph)
        c = math.cos(ph)
        c2 = math.cos(ph * 2.0)

        def leg_pose(p):
            sp, cp = math.sin(p), math.cos(p)
            thigh_x = -26.0 * cp - 4.0 * sp - 2.0
            swing_lift = max(0.0, -sp) ** 1.15
            absorb = max(0.0, math.sin(p + 0.6)) * 12.0
            shin_x = 8.0 + absorb + 48.0 * swing_lift
            foot_x = 14.0 * cp - 10.0 * max(0.0, -cp) - 8.0 * swing_lift
            toe_x = 18.0 * max(0.0, -cp)
            return thigh_x, shin_x, foot_x, toe_x

        tl_x, sl_x, fl_x, toel_x = leg_pose(ph + math.pi)
        tr_x, sr_x, fr_x, toer_x = leg_pose(ph)

        poses = {
            "Hips":       (3.5 + 1.5 * c2,  -7.5 * c,   3.5 * s),
            "Spine":      (2.5,              4.5 * c,  -2.2 * s),
            "Spine1":     (2.0,              4.5 * c,  -1.5 * s),
            "Chest":      (1.0,              4.0 * c,  -1.0 * s),
            "Neck":       (-2.5,            -3.0 * c,   0.5 * s),
            "Head":       (-3.0,            -3.0 * c,   0.5 * s),

            "Thigh_L":    (tl_x,  2.5,  1.5),
            "Shin_L":     (sl_x,  0.0,  0.0),
            "Foot_L":     (fl_x,  4.0,  0.0),
            "Toe_L":      (toel_x, 0.0, 0.0),

            "Thigh_R":    (tr_x, -2.5, -1.5),
            "Shin_R":     (sr_x,  0.0,  0.0),
            "Foot_R":     (fr_x, -4.0,  0.0),
            "Toe_R":      (toer_x, 0.0, 0.0),

            # Left arm: natural opposite-phase GTA arm swing tucked close to body (+Z inward!)
            "Shoulder_L": (0.0,  3.5 * c,  2.0),
            "UpperArm_L": (-24.0 * c - 2.0,  4.0,  14.5),
            "ForeArm_L":  (-24.0 - 16.0 * max(0.0, c), 0.0, -3.0),
            "Hand_L":     (0.0, 0.0, -3.0),

            # Right arm: steady purposeful carry of hunting shotgun with damped swing & level-down barrel!
            "Shoulder_R": (0.0,  3.0 * c, -2.0),
            "UpperArm_R": (-8.0 + 10.0 * c, -4.0, -13.5),
            "ForeArm_R":  (-28.0 + 8.0 * c,  0.0,   3.0),
            "Hand_R":     ( 4.0, 0.0, 3.0),
            "GunSocket":  (-48.0 + 16.0 * c, 6.0, 0.0),
        }
        hips_loc = (-0.024 * s, -0.028 - 0.020 * c2, 0.0)
        return poses, hips_loc

    # 3. RUN — Athletic GTA sprint! (18 deg forward lean, high knees, 95 deg kickback, vigorous 90-deg bent-elbow pump!)
    def anim_run(ph):
        s = math.sin(ph)
        c = math.cos(ph)
        c2 = math.cos(ph * 2.0)

        def run_leg(p):
            sp, cp = math.sin(p), math.cos(p)
            thigh_x = -46.0 * cp - 10.0 * sp - 8.0
            kick = max(0.0, -sp) ** 0.95
            land = max(0.0, math.sin(p + 0.5))
            shin_x = 14.0 + 24.0 * land + 78.0 * kick
            foot_x = 12.0 * cp - 24.0 * max(0.0, -cp) - 10.0 * kick
            toe_x = 26.0 * max(0.0, -cp)
            return thigh_x, shin_x, foot_x, toe_x

        tl_x, sl_x, fl_x, toel_x = run_leg(ph + math.pi)
        tr_x, sr_x, fr_x, toer_x = run_leg(ph)

        poses = {
            "Hips":       (9.0 + 3.0 * c2, -13.0 * c,   4.5 * s),
            "Spine":      (6.5,              8.0 * c,  -2.5 * s),
            "Spine1":     (5.5,              7.5 * c,  -2.0 * s),
            "Chest":      (3.0,              6.5 * c,  -1.5 * s),
            "Neck":       (-8.0,            -5.0 * c,   0.8 * s),
            "Head":       (-11.0,           -5.0 * c,   0.8 * s),

            "Thigh_L":    (tl_x,  2.0,  1.5),
            "Shin_L":     (sl_x,  0.0,  0.0),
            "Foot_L":     (fl_x,  3.0,  0.0),
            "Toe_L":      (toel_x, 0.0, 0.0),

            "Thigh_R":    (tr_x, -2.0, -1.5),
            "Shin_R":     (sr_x,  0.0,  0.0),
            "Foot_R":     (fr_x, -3.0,  0.0),
            "Toe_R":      (toer_x, 0.0, 0.0),

            # Left arm: explosive 90-deg bent-elbow GTA sprint pump tucked close to ribs!
            "Shoulder_L": (0.0,  6.0 * c,  3.0),
            "UpperArm_L": (-42.0 * c - 4.0,  6.0,  14.0),
            "ForeArm_L":  (-82.0 - 18.0 * max(0.0, c), 0.0, -4.0),
            "Hand_L":     (0.0, 0.0, -4.0),

            # Right arm: dynamic sprint carry with shotgun barrel kept steady forward-level!
            "Shoulder_R": (0.0,  5.0 * c, -3.0),
            "UpperArm_R": (-16.0 + 20.0 * c, -6.0, -13.0),
            "ForeArm_R":  (-54.0 + 10.0 * c,  0.0,   4.0),
            "Hand_R":     ( 8.0, 0.0, 3.0),
            "GunSocket":  (-74.0 + 28.0 * c, 12.0, 0.0),
        }
        hips_loc = (-0.022 * s, -0.055 - 0.036 * c2, 0.025)
        return poses, hips_loc

    # 4. AIM_IDLE — Authentic GTA over-the-shoulder firing stance!
    #    Bladed rifleman stance, buttstock tucked into right shoulder, barrel dead-level +Z, LEFT HAND supporting forend!
    def anim_aim_idle(ph):
        br = math.sin(ph)
        poses = {
            "Hips":       (3.0,  -16.0,  0.0),
            "Spine":      (3.5 + br * 0.5, -4.0, 0.0),
            "Spine1":     (2.5,  -3.0,   0.0),
            "Chest":      (2.0 - br * 0.7, -2.0, 0.0),
            "Neck":       (-3.0,  12.0,  0.0),
            "Head":       (-4.0,  13.0,  0.0),

            "Thigh_L":    (-16.0,  12.0,  3.0),
            "Shin_L":     ( 20.0,   0.0,  0.0),
            "Foot_L":     ( -4.0,   4.0,  0.0),

            "Thigh_R":    ( 10.0,  14.0, -3.0),
            "Shin_R":     ( 16.0,   0.0,  0.0),
            "Foot_R":     (-26.0,   0.0,  0.0),

            # Right arm: raised to cheek-weld shoulder aiming DEAD HORIZONTAL +Z!
            "Shoulder_R": (-4.0,   6.0,  -4.0),
            "UpperArm_R": (-66.0,  10.0,  -8.0),
            "ForeArm_R":  (-48.0, -14.0,   4.0),
            "Hand_R":     ( 12.0,   0.0,   4.0),
            # Exact dead-horizontal +Z aim!
            "GunSocket":  (-92.0,   0.0,  12.0),

            # Left arm: reaches smoothly inward across chest to support the wooden shotgun forend!
            "Shoulder_L": (-10.0,  18.0,   8.0),
            "UpperArm_L": (-56.0,  34.0,  34.0),
            "ForeArm_L":  (-44.0, -10.0,  18.0),
            "Hand_L":     ( 10.0,   0.0,   0.0),
        }
        hips_loc = (0.0, -0.048 + 0.004 * br, 0.0)
        return poses, hips_loc

    # 5. AIM_WALK — Tactical GTA combat walk (crouched lower-body stride, rock-steady aimed rifle!)
    def anim_aim_walk(ph):
        s = math.sin(ph)
        c = math.cos(ph)
        c2 = math.cos(ph * 2.0)

        def tac_leg(p):
            sp, cp = math.sin(p), math.cos(p)
            thigh_x = -24.0 * cp - 4.0 * sp - 8.0
            shin_x = 18.0 + 36.0 * max(0.0, -sp) + 8.0 * max(0.0, sp)
            foot_x = 10.0 * cp - 14.0 * max(0.0, -cp)
            return thigh_x, shin_x, foot_x

        tl_x, sl_x, fl_x = tac_leg(ph + math.pi)
        tr_x, sr_x, fr_x = tac_leg(ph)

        poses = {
            "Hips":       (4.0,  -14.0 - 5.0 * c,  2.5 * s),
            "Spine":      (3.5,   -4.0 + 3.0 * c, -1.5 * s),
            "Spine1":     (2.5,   -3.0 + 2.0 * c, -1.0 * s),
            "Chest":      (2.0,   -2.0,            0.0),
            "Neck":       (-3.0,  11.0,            0.0),
            "Head":       (-4.0,  12.0,            0.0),

            "Thigh_L":    (tl_x,  10.0,  2.5),
            "Shin_L":     (sl_x,   0.0,  0.0),
            "Foot_L":     (fl_x,   4.0,  0.0),

            "Thigh_R":    (tr_x,  12.0, -2.5),
            "Shin_R":     (sr_x,   0.0,  0.0),
            "Foot_R":     (fr_x,   0.0,  0.0),

            "Shoulder_R": (-4.0,   6.0,  -4.0),
            "UpperArm_R": (-66.0,  10.0,  -8.0),
            "ForeArm_R":  (-48.0, -14.0,   4.0),
            "Hand_R":     ( 12.0,   0.0,   4.0),
            "GunSocket":  (-92.0,   0.0,  12.0),

            "Shoulder_L": (-10.0,  18.0,   8.0),
            "UpperArm_L": (-56.0,  34.0,  34.0),
            "ForeArm_L":  (-44.0, -10.0,  18.0),
            "Hand_L":     ( 10.0,   0.0,   0.0),
        }
        hips_loc = (-0.016 * s, -0.058 - 0.016 * c2, 0.0)
        return poses, hips_loc

    # 6. SIT_DRIVE — Natural seated posture gripping tractor levers / bicycle handlebars!
    def anim_sit(ph):
        vib = math.sin(ph * 2.0)
        poses = {
            "Hips":       (4.0, 0.0, 0.0),
            "Spine":      (6.0 + vib * 0.8, 0.0, 0.0),
            "Spine1":     (5.0, 0.0, 0.0),
            "Chest":      (3.0, 0.0, 0.0),
            "Neck":       (-6.0, 0.0, 0.0),
            "Head":       (-8.0, math.sin(ph) * 3.0, 0.0),

            "Thigh_L":    (-82.0,  4.0,  5.0),
            "Shin_L":     ( 84.0,  0.0,  0.0),
            "Foot_L":     ( -6.0,  0.0,  0.0),

            "Thigh_R":    (-82.0, -4.0, -5.0),
            "Shin_R":     ( 84.0,  0.0,  0.0),
            "Foot_R":     ( -6.0,  0.0,  0.0),

            "Shoulder_L": (-4.0,  4.0,   4.0),
            "UpperArm_L": (-52.0, 6.0,  12.0),
            "ForeArm_L":  (-34.0, 0.0,  -4.0),
            "Hand_L":     ( 12.0, 0.0,   0.0),

            "Shoulder_R": (-4.0, -4.0,  -4.0),
            "UpperArm_R": (-52.0, -6.0, -12.0),
            "ForeArm_R":  (-34.0, 0.0,    4.0),
            "Hand_R":     ( 12.0, 0.0,    0.0),
            "GunSocket":  (-115.0, 18.0,  0.0),
        }
        hips_loc = (0.0, -0.22 + 0.006 * vib, 0.0)
        return poses, hips_loc

    # 7. JUMP — Athletic GTA midair jump arc (anticipation -> explosive launch -> tucked-knee airtime -> soft landing!)
    def anim_jump(ph):
        # t in [0, 1] across jump cycle:
        #   0.00..0.18: brief explosive launch crouch -> takeoff
        #   0.18..0.82: athletic midair pose (right knee driven high, left leg trailing bent, left arm up for balance!)
        #   0.82..1.00: landing preparation knees extending slightly then cushioning
        t = ph / math.tau
        air = math.sin(min(1.0, max(0.0, (t - 0.08) / 0.84)) * math.pi) ** 0.72
        # Slight pre-dip at takeoff (t < 0.12) & landing cushion (t > 0.86)
        dip = math.exp(-((t - 0.06) / 0.06) ** 2) * 0.55 + math.exp(-((t - 0.94) / 0.07) ** 2) * 0.85

        poses = {
            "Hips":       (6.0 * air + 10.0 * dip, -8.0 * air, 2.0 * air),
            "Spine":      (5.0 * air + 8.0 * dip,   4.0 * air, 0.0),
            "Spine1":     (4.0 * air + 5.0 * dip,   3.0 * air, 0.0),
            "Chest":      (2.0 * air,               3.0 * air, 0.0),
            "Neck":       (-5.0 * air,             -3.0 * air, 0.0),
            "Head":       (-6.0 * air,             -3.0 * air, 0.0),

            # Right leg drives forward-up athletically; left leg tucks behind like GTA sprint jump!
            "Thigh_R":    (-54.0 * air - 26.0 * dip, -4.0, -2.0),
            "Shin_R":     ( 74.0 * air + 46.0 * dip,  0.0,  0.0),
            "Foot_R":     (-18.0 * air - 14.0 * dip,  0.0,  0.0),

            "Thigh_L":    ( 16.0 * air - 26.0 * dip,  4.0,  2.0),
            "Shin_L":     ( 68.0 * air + 46.0 * dip,  0.0,  0.0),
            "Foot_L":     (-24.0 * air - 14.0 * dip,  0.0,  0.0),

            # Left arm lifts forward-up for dynamic midair balance!
            "Shoulder_L": (-6.0 * air,  4.0 * air,  2.0),
            "UpperArm_L": (-56.0 * air - 14.0 * dip, 8.0, 12.0),
            "ForeArm_L":  (-58.0 * air - 22.0 * dip, 0.0, -4.0),
            "Hand_L":     (0.0, 0.0, -4.0),

            # Right arm holds hunting shotgun steadily tucked at right side!
            "Shoulder_R": (-4.0 * air, -4.0 * air, -2.0),
            "UpperArm_R": (-24.0 * air - 10.0 * dip, -6.0, -13.0),
            "ForeArm_R":  (-48.0 * air - 24.0 * dip,  0.0,   4.0),
            "Hand_R":     ( 8.0, 0.0, 3.0),
            "GunSocket":  (-64.0 * air - 44.0 * (1.0 - air), 10.0, 0.0),
        }
        hips_loc = (0.0, 0.06 * air - 0.14 * dip, 0.02 * air)
        return poses, hips_loc

    # 8. CROUCH_IDLE — Authentic compact GTA hunter crouch (deep knee bend, low center of gravity, calm breathing!)
    def anim_crouch_idle(ph):
        br = math.sin(ph)
        poses = {
            "Hips":       (14.0, -8.0,  0.0),
            "Spine":      ( 9.0 + br * 1.2,  4.0, 0.0),
            "Spine1":     ( 7.0 + br * 1.0,  3.0, 0.0),
            "Chest":      ( 4.0 - br * 1.4,  2.0, 0.0),
            "Neck":       (-14.0, -3.0, 0.0),
            "Head":       (-16.0, -2.0 + math.sin(ph) * 4.0, 0.0),

            # Deep tactical hunter crouch: left foot planted forward, right knee dropped low!
            "Thigh_L":    (-64.0,  8.0,  6.0),
            "Shin_L":     ( 96.0,  0.0,  0.0),
            "Foot_L":     (-30.0,  6.0,  0.0),

            "Thigh_R":    (-46.0, -10.0, -6.0),
            "Shin_R":     (108.0,   0.0,  0.0),
            "Foot_R":     (-56.0,  -6.0,  0.0),
            "Toe_R":      ( 34.0,   0.0,  0.0),

            # Left arm braced relaxed near left knee
            "Shoulder_L": (-4.0,  4.0,   3.0),
            "UpperArm_L": (-34.0 + br * 1.2,  8.0,  15.0),
            "ForeArm_L":  (-42.0 - br * 1.5,  0.0,  -4.0),
            "Hand_L":     (  6.0, 0.0, -4.0),

            # Right arm holding shotgun compact & low-ready!
            "Shoulder_R": (-4.0, -4.0,  -3.0),
            "UpperArm_R": (-28.0 + br * 1.0, -6.0, -14.0),
            "ForeArm_R":  (-44.0 - br * 1.2,  0.0,   4.0),
            "Hand_R":     (  8.0, 0.0,  3.0),
            "GunSocket":  (-62.0, 8.0,  0.0),
        }
        hips_loc = (0.0, -0.34 + 0.008 * br, 0.03)
        return poses, hips_loc

    # 9. CROUCH_WALK — Authentic GTA stealth crouch-walk (low creeping steps, deep knees, quiet balanced rifle carry!)
    def anim_crouch_walk(ph):
        s = math.sin(ph)
        c = math.cos(ph)
        c2 = math.cos(ph * 2.0)

        def crouch_leg(p):
            sp, cp = math.sin(p), math.cos(p)
            # Creeping bent-knee stride staying low throughout!
            thigh_x = -56.0 - 22.0 * cp - 6.0 * sp
            shin_x = 88.0 + 26.0 * max(0.0, -sp) + 12.0 * max(0.0, sp)
            foot_x = -26.0 + 14.0 * cp - 16.0 * max(0.0, -cp)
            toe_x = 22.0 * max(0.0, -cp)
            return thigh_x, shin_x, foot_x, toe_x

        tl_x, sl_x, fl_x, toel_x = crouch_leg(ph + math.pi)
        tr_x, sr_x, fr_x, toer_x = crouch_leg(ph)

        poses = {
            "Hips":       (16.0 + 2.0 * c2, -9.0 * c,  4.0 * s),
            "Spine":      ( 9.0,             5.0 * c, -2.5 * s),
            "Spine1":     ( 7.0,             4.5 * c, -2.0 * s),
            "Chest":      ( 4.0,             4.0 * c, -1.0 * s),
            "Neck":       (-14.0,           -3.5 * c,  0.5 * s),
            "Head":       (-16.0,           -3.5 * c,  0.5 * s),

            "Thigh_L":    (tl_x,  6.0,  5.0),
            "Shin_L":     (sl_x,  0.0,  0.0),
            "Foot_L":     (fl_x,  5.0,  0.0),
            "Toe_L":      (toel_x, 0.0, 0.0),

            "Thigh_R":    (tr_x, -6.0, -5.0),
            "Shin_R":     (sr_x,  0.0,  0.0),
            "Foot_R":     (fr_x, -5.0,  0.0),
            "Toe_R":      (toer_x, 0.0, 0.0),

            # Left arm quiet stealth counterbalance
            "Shoulder_L": (-4.0,  4.0 * c,  3.0),
            "UpperArm_L": (-28.0 - 16.0 * c, 6.0, 15.0),
            "ForeArm_L":  (-48.0 - 12.0 * max(0.0, c), 0.0, -4.0),
            "Hand_L":     (  6.0, 0.0, -4.0),

            # Right arm keeping shotgun steady & quiet low-ready
            "Shoulder_R": (-4.0,  3.0 * c, -3.0),
            "UpperArm_R": (-26.0 + 10.0 * c, -6.0, -14.0),
            "ForeArm_R":  (-46.0 +  6.0 * c,  0.0,   4.0),
            "Hand_R":     (  8.0, 0.0, 3.0),
            "GunSocket":  (-64.0 + 14.0 * c, 8.0, 0.0),
        }
        hips_loc = (-0.026 * s, -0.35 - 0.022 * c2, 0.04)
        return poses, hips_loc

    # 10. CROUCH_AIM — Ultra-steady crouched sniper/hunter aim stance!
    def anim_crouch_aim(ph):
        br = math.sin(ph)
        poses = {
            "Hips":       (12.0, -18.0,  0.0),
            "Spine":      ( 6.0 + br * 0.4, -3.0, 0.0),
            "Spine1":     ( 4.0, -2.0, 0.0),
            "Chest":      ( 2.0 - br * 0.5, -2.0, 0.0),
            "Neck":       (-10.0, 12.0, 0.0),
            "Head":       (-11.0, 13.0, 0.0),

            "Thigh_L":    (-64.0, 12.0,  6.0),
            "Shin_L":     ( 94.0,  0.0,  0.0),
            "Foot_L":     (-28.0,  6.0,  0.0),

            "Thigh_R":    (-44.0, 14.0, -6.0),
            "Shin_R":     (108.0,  0.0,  0.0),
            "Foot_R":     (-58.0,  0.0,  0.0),
            "Toe_R":      ( 36.0,  0.0,  0.0),

            # Rock-steady dead-horizontal +Z cheek-weld rifle aim!
            "Shoulder_R": (-4.0,   6.0,  -4.0),
            "UpperArm_R": (-72.0,  10.0,  -8.0),
            "ForeArm_R":  (-48.0, -14.0,   4.0),
            "Hand_R":     ( 12.0,   0.0,   4.0),
            "GunSocket":  (-88.0,   0.0,  12.0),

            "Shoulder_L": (-10.0,  18.0,   8.0),
            "UpperArm_L": (-62.0,  34.0,  34.0),
            "ForeArm_L":  (-44.0, -10.0,  18.0),
            "Hand_L":     ( 10.0,   0.0,   0.0),
        }
        hips_loc = (0.0, -0.35 + 0.003 * br, 0.02)
        return poses, hips_loc

    clips = [
        ("Idle",       60, anim_idle),
        ("Walk",       32, anim_walk),
        ("Run",        22, anim_run),
        ("Jump",       30, anim_jump),
        ("CrouchIdle", 48, anim_crouch_idle),
        ("CrouchWalk", 34, anim_crouch_walk),
        ("CrouchAim",  48, anim_crouch_aim),
        ("AimIdle",    48, anim_aim_idle),
        ("AimWalk",    30, anim_aim_walk),
        ("SitDrive",   32, anim_sit),
    ]
    actions = {}
    for cname, frames, fn in clips:
        actions[cname] = build_action(arm_obj, cname, frames, fn)
    return actions


def merge_children_meshes(parent_empty):
    """Merge direct child meshes of an empty (e.g. Basket, GunGroup, Barrel_Main) for low draw calls."""
    empties = [parent_empty] + [o for o in parent_empty.children_recursive if o.type == "EMPTY"]
    for piv in empties:
        meshes = [o for o in piv.children if o.type == "MESH"]
        if len(meshes) <= 1:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        for m in meshes:
            m.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
        bpy.context.object.name = f"{piv.name}_Mesh"


def build_hunter_gta(do_export=True, preview_clip="Walk"):
    base.clear_scene()
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    for arm in list(bpy.data.armatures):
        bpy.data.armatures.remove(arm)
    base.init_materials()

    # 1. Build 23-bone GTA humanoid armature
    arm_obj = build_armature()

    # 2. Build all sculpted character body parts in clean A-pose
    parts = []
    build_gta_torso_and_jacket(parts)
    build_gta_belt_and_gear(parts)
    build_gta_scarf(parts)
    build_gta_head_and_hat(parts)
    build_gta_arm_apose( 1.0, parts)  # Left arm (+X)
    build_gta_arm_apose(-1.0, parts)  # Right arm (-X)
    build_gta_leg( 1.0, parts)        # Left leg (+X)
    build_gta_leg(-1.0, parts)        # Right leg (-X)

    # 3. Build bone-parented Basket (Chest) & Hunting Shotgun (GunSocket)
    basket = build_gta_basket_and_straps(arm_obj, parts)
    gun = build_gta_gun(arm_obj)
    merge_children_meshes(basket)
    merge_children_meshes(gun)

    # 4. Assign exact smooth anatomical vertex weights & join into ONE SkinnedMesh!
    hero_mesh = join_and_skin_character(parts, arm_obj)

    # 5. Choreograph & bake all 6 GTA animation clips into NLA tracks!
    actions = build_all_gta_animations(arm_obj)

    bpy.context.view_layer.update()

    # Save editable .blend file
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT), compress=True)

    # 6. Export animated GLB with ALL 6 NLA animation clips!
    glb_bytes = 0
    if do_export:
        bpy.ops.object.select_all(action="DESELECT")
        all_objs = [arm_obj] + list(arm_obj.children_recursive)
        for o in all_objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj

        glb_path = MODELS_DIR / "hunter.glb"
        bpy.ops.export_scene.gltf(
            filepath=str(glb_path),
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_apply=False,  # MUST be False to preserve Armature Skinning!
            export_materials="EXPORT",
            export_skins=True,
            export_animations=True,
            export_animation_mode="NLA_TRACKS",
            export_nla_strips=True,
            export_bake_animation=True,
            export_image_format="WEBP",
            export_image_quality=84,
        )
        glb_bytes = glb_path.stat().st_size

    # Set active preview clip on timeline for Blender viewport & look(mode="frames") inspection!
    if preview_clip in actions:
        arm_obj.animation_data.action = actions[preview_clip]
        bpy.context.scene.frame_start = 0
        bpy.context.scene.frame_end = int(actions[preview_clip].frame_range[1])
        bpy.context.scene.frame_set(0)

    hero_mesh.data.calc_loop_triangles()
    info = {
        "asset": "hunter_gta",
        "bones": len(arm_obj.data.bones),
        "clips": list(actions.keys()),
        "body_triangles": len(hero_mesh.data.loop_triangles),
        "glb_bytes": glb_bytes,
    }
    print("HUNTER_GTA_COMPLETE:", json.dumps(info, ensure_ascii=False))
    return info


if __name__ == "__main__":
    build_hunter_gta(do_export=True, preview_clip="Walk")
