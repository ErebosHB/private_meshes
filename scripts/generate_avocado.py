"""Generate a randomised avocado: skin halves, flesh halves and a loose pit.

Run with Blender (4.2 or newer):

    blender -b --python scripts/generate_avocado.py -- --seed 0 --out objects/produce/avocado

Every seed yields a different but reproducible fruit. The pit varies most: its
width, length, egg shape, cross-section, lumpiness, position along the fruit,
sideways offset and tilt are all sampled, and the flesh cavity is carved from the
same pit mesh, so pit and flesh always fit. The fruit's size, neck and skin
pebbling vary within a realistic Hass-type range.

Outputs into --out: model.urdf and assets/*.glb (rigid parts), model.xml,
mujoco_peel.json, produce_peeling.py and assets/mujoco/ (MuJoCo, with a peelable
skin, flesh in slices that can be cut apart and a pit that collides with the
flesh: collision *.stl, textured flesh *.obj and avocado_flesh.png, and one *.skn
skin per strip and slice), model.blend, metadata.json and, unless --no-render is
given, renders/rest.webp and renders/open.webp.
"""
import argparse
import json
import math
import random
import shutil
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

NAME = "avocado"
PARTS = ("skin_left", "skin_right", "flesh_left", "flesh_right", "pit")
# Densities in kg/m^3 (approximate; avocado flesh is light because of its fat content).
DENSITY = {"skin": 1050.0, "flesh": 960.0, "pit": 1150.0}
MIN_FLESH = 0.007  # thinnest flesh allowed between pit and skin, metres


# ---------------------------------------------------------------- parameters

def sample_parameters(seed: int) -> dict:
    rng = random.Random(seed)
    u = rng.uniform
    fruit = {
        "length": u(0.09, 0.115),
        "width": u(0.058, 0.07),
        "peak_shift": u(0.5, 0.7),     # <1 puts the widest point below the middle
        "neck": u(0.15, 0.32),           # extra narrowing toward the stem
        "skin_thickness": u(0.0012, 0.002),
        "irregularity": u(0.01, 0.03),   # low-frequency deviation of the outline
        "pebble_size": u(0.0022, 0.0032),
        "pebble_depth": u(0.0004, 0.0007),
        "noise_offset": [u(-100, 100) for _ in range(3)],
    }
    for _ in range(1000):
        width = u(0.03, 0.044)
        pit = {
            "width": width,
            "length": width * u(1.0, 1.3),
            "peak_shift": u(0.75, 1.0),
            "flatten": u(0.9, 1.0),          # cross-section y/x ratio
            "lumpiness": u(0.0, 0.035),
            "centre_fraction": u(0.3, 0.45),  # pit centre height / fruit length
            "offset": [u(-0.003, 0.003), u(-0.003, 0.003)],
            "tilt_deg": [u(-8, 8), u(-8, 8)],
            "spin_deg": u(0, 360),
            "noise_offset": [u(-100, 100) for _ in range(3)],
        }
        if pit_fits(fruit, pit):
            return {"seed": seed, "fruit": fruit, "pit": pit}
    raise RuntimeError(f"No pit fits inside the fruit for seed {seed}")


# ------------------------------------------------------------------- profiles

def profile(t, peak_shift, neck):
    """Unit-width radius of an avocado/egg outline at height fraction t in [0, 1]."""
    t = np.clip(t, 0.0, 1.0)
    tp = t ** peak_shift
    r = 2.0 * np.sqrt(np.clip(tp * (1.0 - tp), 0.0, None))
    s = np.clip((t - 0.45) / 0.55, 0.0, 1.0)
    return r * (1.0 - neck * s * s * (3 - 2 * s))


def profile_scale(peak_shift, neck):
    t = np.linspace(0, 1, 4001)
    return 0.5 / profile(t, peak_shift, neck).max()  # radius per unit width


def inner_radius_at(fruit, z):
    """Radius of the skin's inner surface at height z (without irregularity)."""
    th = fruit["skin_thickness"]
    length = fruit["length"] - 2 * th
    width = fruit["width"] - 2 * th
    t = (np.asarray(z) - th) / length
    inside = (t >= 0) & (t <= 1)
    r = width * profile_scale(fruit["peak_shift"], fruit["neck"]) * profile(
        t, fruit["peak_shift"], fruit["neck"])
    return np.where(inside, r, 0.0)


# -------------------------------------------------------------- mesh building

def revolve(length, width, peak_shift, neck, segments, rings, displace=None):
    """Closed surface of revolution around Z from z=0 to z=length.

    displace(points, normals_xy, t) returns a radial offset per vertex in metres.
    """
    scale = width * profile_scale(peak_shift, neck)
    s = np.arange(1, rings) / rings
    t = (1 - np.cos(np.pi * s)) / 2  # denser near the poles
    theta = (np.arange(segments) + 0.5) * 2 * np.pi / segments  # no vertex on x=0
    tt, th = np.meshgrid(t, theta, indexing="ij")
    r = scale * profile(tt, peak_shift, neck)
    dirs = np.stack([np.cos(th), np.sin(th)], axis=-1)
    z = tt * length
    pts = np.concatenate([dirs * r[..., None], z[..., None]], axis=-1).reshape(-1, 3)
    if displace is not None:
        dr = displace(pts, dirs.reshape(-1, 2), tt.reshape(-1)).reshape(-1, 1)
        pts[:, :2] += dirs.reshape(-1, 2) * dr
    verts = np.vstack([[0, 0, 0], pts, [0, 0, length]])
    bottom, top = 0, len(verts) - 1

    def vid(i, j):
        return 1 + i * segments + (j % segments)

    faces = [(bottom, vid(0, j + 1), vid(0, j)) for j in range(segments)]
    for i in range(rings - 2):
        for j in range(segments):
            faces.append((vid(i, j), vid(i, j + 1), vid(i + 1, j + 1), vid(i + 1, j)))
    last = rings - 2
    faces += [(top, vid(last, j), vid(last, j + 1)) for j in range(segments)]
    return verts, faces


def make_object(name, verts, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    return obj


def transform_points(obj_verts, matrix):
    m = np.array(matrix)
    return obj_verts @ m[:3, :3].T + m[:3, 3]


def pit_matrix(fruit, pit):
    zc = pit["centre_fraction"] * fruit["length"]
    tilt_x, tilt_y = (math.radians(a) for a in pit["tilt_deg"])
    centre = Matrix.Translation((pit["offset"][0], pit["offset"][1], zc))
    rotation = (Matrix.Rotation(tilt_x, 4, "X") @ Matrix.Rotation(tilt_y, 4, "Y")
                @ Matrix.Rotation(math.radians(pit["spin_deg"]), 4, "Z"))
    to_centre = Matrix.Translation((0, 0, -pit["length"] / 2))
    return centre @ rotation @ to_centre


def pit_geometry(pit, segments=96, rings=64):
    off = Vector(pit["noise_offset"])
    freq = 2.5 / pit["width"]

    def displace(pts, dirs, t):
        lumps = np.array([noise.noise(Vector(p) * freq + off) for p in pts])
        radius = np.linalg.norm(pts[:, :2], axis=1)
        return radius * pit["lumpiness"] * lumps

    verts, faces = revolve(pit["length"], pit["width"], pit["peak_shift"], 0.0,
                           segments, rings, displace)
    verts[:, 1] *= pit["flatten"]
    return verts, faces


def pit_fits(fruit, pit):
    verts, _ = pit_geometry(pit, 32, 24)
    world = transform_points(verts, pit_matrix(fruit, pit))
    radial = np.linalg.norm(world[:, :2], axis=1)
    limit = inner_radius_at(fruit, world[:, 2]) * (1 - fruit["irregularity"])
    return bool(np.all(radial < limit - MIN_FLESH))


def fruit_displacement(fruit, pebbles):
    off = Vector(fruit["noise_offset"])
    low_freq = 18.0
    pebble_freq = 1.0 / fruit["pebble_size"]

    def displace(pts, dirs, t):
        out = np.empty(len(pts))
        for k, p in enumerate(pts):
            v = Vector(p)
            radius = math.hypot(p[0], p[1])
            d = radius * fruit["irregularity"] * noise.noise(v * low_freq + off)
            if pebbles:
                dist, _ = noise.voronoi(v * pebble_freq + off, distance_metric="DISTANCE")
                d += fruit["pebble_depth"] * min(1.0, (dist[1] - dist[0]) * 1.6)
            out[k] = d
        # Fade every displacement out toward the poles to keep them closed and smooth.
        return out * np.clip(np.minimum(t, 1 - t) / 0.03, 0, 1)

    return displace


# ----------------------------------------------------------------- operations

def boolean(target, cutter, operation, solver="EXACT"):
    mod = target.modifiers.new("bool", "BOOLEAN")
    mod.operation = operation
    mod.object = cutter
    mod.solver = solver
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)


def grid_box(name, lo, hi, spacing=0.0015):
    """A box whose faces are fine grids of quads.

    Cutting with it gives the cut faces interior vertices, so colours painted per vertex
    (and the MuJoCo texture coordinates) vary smoothly across them instead of streaking
    along a few long triangles.
    """
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    counts = np.maximum(np.ceil((hi - lo) / spacing).astype(int), 1)
    ticks = [np.linspace(lo[i], hi[i], counts[i] + 1) for i in range(3)]
    bm = bmesh.new()
    verts = {}

    def vert(p):
        key = tuple(round(float(x), 9) for x in p)
        if key not in verts:
            verts[key] = bm.verts.new(key)
        return verts[key]

    for axis in range(3):
        a, b = (i for i in range(3) if i != axis)
        for value in (lo[axis], hi[axis]):
            for i in range(counts[a]):
                for j in range(counts[b]):
                    corners = []
                    for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        p = np.empty(3)
                        p[axis], p[a], p[b] = value, ticks[a][i + di], ticks[b][j + dj]
                        corners.append(vert(p))
                    bm.faces.new(corners)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def half_space(name, side, fruit):
    """The half of space on one side of the cut plane x = 0, around the fruit."""
    reach = fruit["width"] * 0.75
    lo = (min(0.0, side * reach), -reach, -0.01)
    hi = (max(0.0, side * reach), reach, fruit["length"] + 0.01)
    return grid_box(name, lo, hi)


def duplicate(obj, name):
    copy = obj.copy()
    copy.data = obj.data.copy()
    copy.name = copy.data.name = name
    bpy.context.scene.collection.objects.link(copy)
    return copy


def material(name, color, roughness, use_vertex_color=False, subsurface=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    if subsurface:
        bsdf.inputs["Subsurface Weight"].default_value = subsurface
        bsdf.inputs["Subsurface Radius"].default_value = (0.004, 0.004, 0.002)
    if use_vertex_color:
        attr = mat.node_tree.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "Color"
        mat.node_tree.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


# Flesh colour from the pit (0) to the skin (1), sRGB: pale butter yellow at the pit,
# yellow-green through the flesh and a thin dark green layer under the skin.
FLESH_RAMP = ((0.0, (0.93, 0.91, 0.60)), (0.45, (0.88, 0.89, 0.45)), (0.72, (0.74, 0.83, 0.29)),
              (0.9, (0.49, 0.67, 0.14)), (1.0, (0.25, 0.43, 0.06)))


def flesh_ramp(w):
    """sRGB colours of the flesh at ramp positions w (0 at the pit, 1 under the skin)."""
    stops = np.array([s for s, _ in FLESH_RAMP])
    colours = np.array([c for _, c in FLESH_RAMP])
    return np.stack([np.interp(w, stops, colours[:, i]) for i in range(3)], axis=-1)


def flesh_shade(verts, fruit, pit_obj):
    """Ramp position of flesh points: 0 at the pit, 1 under the skin, with a faint mottle."""
    pit_pts = np.array([pit_obj.matrix_world @ v.co for v in pit_obj.data.vertices])
    centre = pit_pts.mean(axis=0)
    d_pit = np.linalg.norm(verts - centre, axis=1)
    pit_radius = np.linalg.norm(pit_pts - centre, axis=1).mean()
    radial = np.linalg.norm(verts[:, :2], axis=1)
    to_skin = np.maximum(inner_radius_at(fruit, verts[:, 2]) - radial, 0)
    tz = verts[:, 2] / fruit["length"]
    to_skin = np.minimum(to_skin, np.minimum(tz, 1 - tz) * fruit["length"])
    near_pit = np.clip(d_pit - pit_radius, 0, None)
    w = np.clip(near_pit / (near_pit + to_skin + 1e-9), 0, 1) ** 1.3
    off = Vector(fruit["noise_offset"])
    mottle = np.array([noise.noise(Vector(p) * 90.0 + off) for p in verts])
    return np.clip(w + 0.04 * mottle * (1 - w), 0, 1)


def paint_flesh(obj, fruit, pit_obj):
    """Vertex colours: buttery yellow at the pit, green under the skin."""
    mesh = obj.data
    verts = np.array([v.co for v in mesh.vertices])
    colours = flesh_ramp(flesh_shade(verts, fruit, pit_obj)) ** 2.2  # sRGB to linear
    layer = mesh.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    for i, c in enumerate(colours):
        layer.data[i].color = (*c, 1.0)


# ------------------------------------------------------------------- physics

def mass_properties(obj, density):
    mesh = obj.data
    mesh.calc_loop_triangles()
    co = np.array([v.co for v in mesh.vertices])
    tris = np.array([t.vertices for t in mesh.loop_triangles])
    a, b, c = co[tris[:, 0]], co[tris[:, 1]], co[tris[:, 2]]
    det = np.einsum("ij,ij->i", a, np.cross(b, c))
    volume = det.sum() / 6
    com = ((a + b + c) * det[:, None]).sum(axis=0) / (24 * volume)
    s = a + b + c
    cov = (det[:, None, None] / 120 * (
        np.einsum("ni,nj->nij", a, a) + np.einsum("ni,nj->nij", b, b)
        + np.einsum("ni,nj->nij", c, c) + np.einsum("ni,nj->nij", s, s))).sum(axis=0)
    cov = density * (cov - volume * np.outer(com, com))
    inertia = np.trace(cov) * np.eye(3) - cov
    return {"volume": float(volume), "mass": float(density * volume),
            "com": com.tolist(), "inertia": inertia.tolist()}


# ----------------------------------------------------------------- the model

def build(params):
    fruit, pit = params["fruit"], params["pit"]
    th = fruit["skin_thickness"]
    segs, rings = 192, 150

    outer = make_object("outer", *revolve(
        fruit["length"], fruit["width"], fruit["peak_shift"], fruit["neck"],
        segs, rings, fruit_displacement(fruit, pebbles=True)))
    inner_v, inner_f = revolve(
        fruit["length"] - 2 * th, fruit["width"] - 2 * th, fruit["peak_shift"],
        fruit["neck"], segs // 2, rings // 2, fruit_displacement(fruit, pebbles=False))
    inner_v[:, 2] += th
    inner = make_object("inner", inner_v, inner_f)
    pit_obj = make_object(f"{NAME}_pit", *pit_geometry(pit))
    pit_obj.data.transform(pit_matrix(fruit, pit))

    shell = duplicate(outer, "shell")
    boolean(shell, inner, "DIFFERENCE")
    flesh_solid = duplicate(inner, "flesh_solid")
    boolean(flesh_solid, pit_obj, "DIFFERENCE")
    parts = {}
    for side, sign in (("left", -1), ("right", 1)):
        box = half_space(f"half_{side}", sign, fruit)
        skin = duplicate(shell, f"{NAME}_skin_{side}")
        boolean(skin, box, "INTERSECT")
        flesh = duplicate(flesh_solid, f"{NAME}_flesh_{side}")
        boolean(flesh, box, "INTERSECT")
        bpy.data.objects.remove(box)
        parts[f"skin_{side}"], parts[f"flesh_{side}"] = skin, flesh
    for helper in (outer, inner, flesh_solid):
        bpy.data.objects.remove(helper)
    shell.name = "skin_full"  # kept for cutting MuJoCo skin tiles
    parts["pit"] = pit_obj

    skin_mat = material("avocado_skin", (0.018, 0.035, 0.008), 0.45)
    flesh_mat = material("avocado_flesh", (1, 1, 1), 0.5, use_vertex_color=True,
                         subsurface=0.15)
    pit_mat = material("avocado_pit", (0.16, 0.065, 0.022), 0.55)
    for key, obj in parts.items():
        obj.data.materials.clear()
        obj.data.materials.append(
            skin_mat if key.startswith("skin") else flesh_mat if key.startswith("flesh") else pit_mat)
        for poly in obj.data.polygons:
            poly.use_smooth = True
        if key.startswith("flesh"):
            paint_flesh(obj, fruit, pit_obj)
    return parts, shell


def export_glb(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
                              export_yup=True, export_apply=True, export_animations=False)


def write_urdf(path, props):
    def fmt(x):
        return f"{x:.6g}"

    lines = ['<?xml version="1.0"?>', f'<robot name="{NAME}">',
             f'  <!-- Generated by scripts/generate_avocado.py; edit the generator, not this file. -->',
             f'  <link name="{NAME}" />']
    for part in PARTS:
        p = props[part]
        i = p["inertia"]
        mesh = f"assets/{NAME}_{part}.glb"
        lines += [
            f'  <link name="{NAME}_{part}">',
            "    <inertial>",
            f'      <origin xyz="{" ".join(fmt(c) for c in p["com"])}" rpy="0 0 0" />',
            f'      <mass value="{fmt(p["mass"])}" />',
            f'      <inertia ixx="{fmt(i[0][0])}" ixy="{fmt(i[0][1])}" ixz="{fmt(i[0][2])}" '
            f'iyy="{fmt(i[1][1])}" iyz="{fmt(i[1][2])}" izz="{fmt(i[2][2])}" />',
            "    </inertial>",
        ]
        for tag in ("visual", "collision"):
            lines += [f"    <{tag}>", '      <origin xyz="0 0 0" rpy="1.5707963 0 0" />',
                      f'      <geometry>\n        <mesh filename="{mesh}" />\n      </geometry>',
                      f"    </{tag}>"]
        lines += ["  </link>",
                  f'  <joint name="{NAME}_{part}_joint" type="fixed">',
                  f'    <parent link="{NAME}" />',
                  f'    <child link="{NAME}_{part}" />',
                  '    <origin xyz="0 0 0" rpy="0 0 0" />',
                  "  </joint>"]
    lines.append("</robot>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ------------------------------------------------------------ MuJoCo export
#
# The skin is cut into strips running from stem to base, each strip into tiles.
# Tiles of a strip are chained by springy hinges, so a strip curls like real peel.
# Every tile is held to its flesh half by an equality constraint; the runtime
# helper (produce_peeling.py) releases a tile once it is pulled off hard enough.
# MuJoCo collides meshes by their convex hull, so each flesh half is split into
# nearly convex pieces around the pit cavity.

STRIPS_PER_HALF = 8
TILES_PER_STRIP = 20
# The flesh collides as a copy shrunk by this much (m), so attached skin tiles, whose
# convex hulls dip slightly below the skin, rest clear of it but cannot sink into it.
FLESH_COLLISION_INSET = 0.0012
# The flesh's collision cavity is cut from the pit grown by this much (m): the convex
# collision pieces bridge the curved cavity wall with flat faces, which would otherwise
# reach into the pit, which collides with the flesh at all times.
PIT_CLEARANCE = 0.0015
# Each flesh half is cut across its length into this many slices, each a body of its
# own welded to its neighbours, so the flesh can be split into smaller pieces.
SLICES_PER_HALF = 4
TILES_PER_SLICE = TILES_PER_STRIP // SLICES_PER_HALF
# Gap (m) left between the collision pieces of neighbouring slices, and of the two halves,
# so welded pieces do not push on each other (and the solver has fewer contacts).
SLICE_COLLISION_GAP = 0.0003
# contype / conaffinity bits: world and robots use bit 1 (MuJoCo's default). Flesh
# slices take turns between two bits per half, so neighbouring slices collide.
BIT_WORLD, BIT_SKIN, BIT_PIT = 1, 2, 8
BIT_FLESH = {("left", 0): 4, ("left", 1): 16, ("right", 0): 32, ("right", 1): 64}
BIT_FLESH_ALL = sum(BIT_FLESH.values())


def convex_object(name, points):
    bm = bmesh.new()
    for p in points:
        bm.verts.new(tuple(p))
    hull = bmesh.ops.convex_hull(bm, input=bm.verts)
    loose = {g for g in hull["geom_interior"] + hull["geom_unused"] if isinstance(g, bmesh.types.BMVert)}
    bmesh.ops.delete(bm, geom=list(loose), context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def intersect_copy(source, cutter, name):
    """source cut down to what lies inside cutter, or None if nothing does."""
    cutter_co = np.array([cutter.matrix_world @ v.co for v in cutter.data.vertices])
    lo, hi = cutter_co.min(axis=0) - 1e-5, cutter_co.max(axis=0) + 1e-5

    def inside(obj):
        co = np.array([v.co for v in obj.data.vertices])
        return len(obj.data.polygons) >= 4 and bool(np.all((co >= lo) & (co <= hi)))

    # EXACT occasionally drops a valid piece, or keeps more than it should; then try
    # the other solver.
    for solver in ("EXACT", "MANIFOLD"):
        obj = duplicate(source, name)
        boolean(obj, cutter, "INTERSECT", solver=solver)
        if inside(obj):
            return obj
        empty = len(obj.data.polygons) < 4
        bpy.data.objects.remove(obj)
    if empty:
        return None
    raise RuntimeError(f"Cutting {name} out of {source.name} failed with both solvers")


def slab_bounds(fruit, n):
    """n+1 heights splitting the skin into n bands of equal surface arc length."""
    t = np.linspace(0, 1, 4001)
    z = t * fruit["length"]
    r = fruit["width"] * profile_scale(fruit["peak_shift"], fruit["neck"]) * profile(
        t, fruit["peak_shift"], fruit["neck"])
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(z), np.diff(r)))])
    return np.interp(np.linspace(0, s[-1], n + 1), s, z)


def outward_normal(obj):
    mesh = obj.data
    co = np.array([v.co for v in mesh.vertices])
    centre = co.mean(axis=0)
    total = np.zeros(3)
    for poly in mesh.polygons:
        n = np.array(poly.normal)
        radial = np.array(poly.center) - np.array([0, 0, centre[2]])
        if n @ radial > 0:
            total += n * poly.area
    return total / np.linalg.norm(total)


def decimated(obj, ratio):
    if ratio >= 1:
        return obj
    copy = duplicate(obj, obj.name + "_lod")
    mod = copy.modifiers.new("decimate", "DECIMATE")
    mod.ratio = ratio
    bpy.context.view_layer.objects.active = copy
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return copy


def write_stl(obj, path, offset=(0, 0, 0), ratio=1.0):
    lod = decimated(obj, ratio)
    mesh = lod.data
    mesh.calc_loop_triangles()
    co = np.array([v.co for v in mesh.vertices], dtype=np.float64) - np.asarray(offset)
    tris = np.array([t.vertices for t in mesh.loop_triangles])
    v = co[tris].astype(np.float32)
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    record = np.zeros(len(tris), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    record["n"], record["v"] = n, v
    with open(path, "wb") as f:
        f.write(b"avocado".ljust(80, b" "))
        f.write(np.uint32(len(tris)).tobytes())
        f.write(record.tobytes())
    if lod is not obj:
        bpy.data.objects.remove(lod)


def skin_tiles(fruit, shell):
    """Cut the skin into strips x tiles; returns tile records ordered stem to base."""
    bounds = slab_bounds(fruit, TILES_PER_STRIP)[::-1].copy()  # top (stem) first
    bounds[0] += 0.01
    bounds[-1] -= 0.01
    th = fruit["skin_thickness"]
    far = 0.3
    tiles = []
    for k in range(TILES_PER_STRIP):
        z_hi, z_lo = bounds[k], bounds[k + 1]
        slab_cut = convex_object("slab", [(x, y, z) for x in (-far, far) for y in (-far, far)
                                          for z in (z_lo, z_hi)])
        slab = intersect_copy(shell, slab_cut, f"slab_{k}")
        bpy.data.objects.remove(slab_cut)
        for side, start in (("right", -90.0), ("left", 90.0)):
            step = 180.0 / STRIPS_PER_HALF
            for s in range(STRIPS_PER_HALF):
                a0, a1 = (math.radians(start + step * i) for i in (s, s + 1))
                wedge = convex_object("wedge", [
                    (px, py, z) for z in (z_lo - 0.001, z_hi + 0.001)
                    for px, py in ((0, 0), (far * math.cos(a0), far * math.sin(a0)),
                                   (far * math.cos(a1), far * math.sin(a1)))])
                tile = intersect_copy(slab, wedge, f"{NAME}_skin_{side}_s{s}_t{k}")
                bpy.data.objects.remove(wedge)
                if tile is None:
                    raise RuntimeError(f"Empty skin tile {side} s{s} t{k}")
                phi = (a0 + a1) / 2
                z_hinge = min(max(z_hi, th), fruit["length"] - th)
                r = float(inner_radius_at(fruit, z_hinge)) + th / 2
                tiles.append({
                    "obj": tile, "side": side, "strip": s, "tile": k,
                    "hinge": [r * math.cos(phi), r * math.sin(phi), z_hinge],
                    "axis": [-math.sin(phi), math.cos(phi), 0.0],
                    "twist_axis": meridian_tangent(fruit, z_hinge, phi),
                    "normal": outward_normal(tile).tolist(),
                })
        bpy.data.objects.remove(slab)
    return tiles


def strip_surfaces(shell, cuts):
    """The skin of each strip, one continuous piece per flesh slice: cut from the whole
    skin with one convex wedge per piece, between the heights in cuts (stem first)."""
    far = 0.3
    pieces = {}
    for side, start in (("right", -90.0), ("left", 90.0)):
        step = 180.0 / STRIPS_PER_HALF
        for s in range(STRIPS_PER_HALF):
            a0, a1 = (math.radians(start + step * i) for i in (s, s + 1))
            for k in range(len(cuts) - 1):
                wedge = convex_object("wedge", [
                    (px, py, z) for z in (cuts[k + 1], cuts[k])
                    for px, py in ((0, 0), (far * math.cos(a0), far * math.sin(a0)),
                                   (far * math.cos(a1), far * math.sin(a1)))])
                piece = intersect_copy(shell, wedge, f"{NAME}_skin_{side}_s{s}_{k}")
                bpy.data.objects.remove(wedge)
                if piece is None:
                    raise RuntimeError(f"Empty skin piece {side} s{s} {k}")
                pieces[side, s, k] = piece
    return pieces


def write_skin(obj, path, bones, tile_coordinate, ratio):
    """Write a MuJoCo .skn file deforming obj with the strip's tile bodies.

    bones lists (body name, bind position) from stem to base; tile_coordinate maps a
    height to a position along the strip in tiles (tile k spans k..k+1). Each vertex
    follows the two tiles whose centres it lies between, blended linearly, so the strip
    bends as one smooth surface.
    """
    lod = decimated(obj, ratio)
    mesh = lod.data
    mesh.calc_loop_triangles()
    verts = np.array([v.co for v in mesh.vertices], dtype=np.float32)
    faces = np.array([t.vertices for t in mesh.loop_triangles], dtype=np.int32)
    # MuJoCo smooths a skin's normals over shared vertices. Give the outer surface, the
    # inner surface and the cut sides their own vertices, so the strip edges do not
    # darken the outer surface along the seams between strips.
    corners = verts[faces]
    normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    radial = corners.mean(axis=1)
    radial[:, 2] -= radial[:, 2].mean()
    facing = np.einsum("ij,ij->i", normals, radial) / (
        np.linalg.norm(normals, axis=1) * np.linalg.norm(radial, axis=1) + 1e-12)
    surface = np.where(facing > 0.5, 0, np.where(facing < -0.5, 1, 2))
    split = faces + (surface * len(verts))[:, None]
    used, faces = np.unique(split, return_inverse=True)
    faces = faces.reshape(-1, 3).astype(np.int32)
    verts = verts[used % len(verts)]
    centre = np.clip(tile_coordinate(verts[:, 2]) - 0.5, 0, len(bones) - 1)
    lower = np.minimum(np.floor(centre).astype(int), len(bones) - 2)
    share = centre - lower
    weights = np.zeros((len(verts), len(bones)), dtype=np.float32)
    rows = np.arange(len(verts))
    weights[rows, lower] = 1 - share
    weights[rows, lower + 1] += share
    with open(path, "wb") as f:
        f.write(np.array([len(verts), 0, len(faces), len(bones)], dtype=np.int32).tobytes())
        f.write(verts.tobytes())
        f.write(faces.tobytes())
        for k, (body, bind_position) in enumerate(bones):
            ids = np.flatnonzero(weights[:, k] > 0).astype(np.int32)
            if not len(ids):
                raise RuntimeError(f"{obj.name}: no skin vertex follows {body}")
            f.write(body.encode().ljust(40, b"\0"))
            f.write(np.array(bind_position, dtype=np.float32).tobytes())
            f.write(np.array([1, 0, 0, 0], dtype=np.float32).tobytes())
            f.write(np.int32(len(ids)).tobytes())
            f.write(ids.tobytes())
            f.write(weights[ids, k].tobytes())
    if lod is not obj:
        bpy.data.objects.remove(lod)


def meridian_tangent(fruit, z, phi):
    """Unit direction along the skin from stem to base at height z and azimuth phi."""
    dz = 1e-4
    dr = float(inner_radius_at(fruit, z + dz) - inner_radius_at(fruit, z - dz)) / (2 * dz)
    t = np.array([-dr * math.cos(phi), -dr * math.sin(phi), -1.0])
    return (t / np.linalg.norm(t)).tolist()


def grown(obj, distance, name):
    """A copy of the star-shaped obj scaled about its centre so that every vertex moves
    out by at least distance. (Moving vertices along their normals instead leaves a mesh
    the exact boolean solver cannot cut.)"""
    copy = duplicate(obj, name)
    co = np.array([v.co for v in copy.data.vertices])
    centre = Vector(co.mean(axis=0).tolist())
    nearest = np.linalg.norm(co - np.array(centre), axis=1).min()
    copy.data.transform(Matrix.Translation(centre) @ Matrix.Scale(1 + distance / nearest, 4)
                        @ Matrix.Translation(-centre))
    return copy


def box_object(name, lo, hi):
    return convex_object(name, [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1])
                                for z in (lo[2], hi[2])])


def flesh_collision_halves(fruit, pit_obj):
    """The flesh halves for building collision pieces: inset by FLESH_COLLISION_INSET
    under the skin, and with the cavity of the pit grown by PIT_CLEARANCE."""
    inset = fruit["skin_thickness"] + FLESH_COLLISION_INSET
    verts, faces = revolve(fruit["length"] - 2 * inset, fruit["width"] - 2 * inset,
                           fruit["peak_shift"], fruit["neck"], 96, 75,
                           fruit_displacement(fruit, pebbles=False))
    verts[:, 2] += inset
    solid = make_object("flesh_collision_solid", verts, faces)
    cavity = grown(pit_obj, PIT_CLEARANCE, "pit_clearance")
    boolean(solid, cavity, "DIFFERENCE")
    bpy.data.objects.remove(cavity)
    halves = {}
    for side, sign in (("left", -1), ("right", 1)):
        gap = sign * SLICE_COLLISION_GAP / 2  # the halves rest on each other through their welds
        box = box_object(f"half_{side}", (min(gap, sign * 0.2), -0.2, -0.1), (max(gap, sign * 0.2), 0.2, 0.3))
        half = duplicate(solid, f"{NAME}_flesh_{side}_collision")
        boolean(half, box, "INTERSECT")
        bpy.data.objects.remove(box)
        halves[side] = half
    bpy.data.objects.remove(solid)
    return halves


def slice_bounds(fruit):
    """SLICES_PER_HALF + 1 heights from stem to base where the flesh is sliced; they fall
    on boundaries between skin tiles, so every tile sits on one slice."""
    bounds = slab_bounds(fruit, TILES_PER_STRIP)[::-1][::TILES_PER_SLICE].copy()
    bounds[0] += 0.02
    bounds[-1] -= 0.02
    return bounds


def write_obj(obj, path, shade, planes):
    """Write a textured Wavefront OBJ of obj for MuJoCo.

    shade gives each vertex its texture coordinate along the flesh colour ramp. Faces on
    one of the cut planes, given as (axis, value), get their own vertices and flat
    normals; the curved surfaces are smoothed, so no shading bleeds across a cut edge.
    """
    mesh = obj.data
    mesh.calc_loop_triangles()
    co = np.array([v.co for v in mesh.vertices])
    faces = np.array([t.vertices for t in mesh.loop_triangles])
    group = np.zeros(len(faces), dtype=int)
    for g, (axis, value) in enumerate(planes, start=1):
        on_plane = np.all(np.abs(co[faces][:, :, axis] - value) < 1e-6, axis=1)
        group[on_plane] = g
    used, index = np.unique(faces + (group * len(co))[:, None], return_inverse=True)
    faces = index.reshape(-1, 3)
    verts = co[used % len(co)]
    corners = verts[faces]
    face_normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    normals = np.zeros_like(verts)
    for k in range(3):
        np.add.at(normals, faces[:, k], face_normals)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
    u = shade(verts)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# {obj.name}, generated by scripts/generate_avocado.py\n")
        f.writelines(f"v {x:.6f} {y:.6f} {z:.6f}\n" for x, y, z in verts)
        f.writelines(f"vt {x:.4f} 0.5\n" for x in u)
        f.writelines(f"vn {x:.4f} {y:.4f} {z:.4f}\n" for x, y, z in normals)
        f.writelines(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}\n" for a, b, c in faces + 1)


def write_png(path, rgb):
    """Write an 8-bit RGB array (rows, columns, 3) as a PNG file."""
    import struct
    import zlib

    rows = np.ascontiguousarray(rgb, dtype=np.uint8)
    raw = b"".join(b"\0" + row.tobytes() for row in rows)

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", rows.shape[1], rows.shape[0], 8, 2, 0, 0, 0)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def flesh_pieces(flesh, side, apex):
    """Split a flesh half into pyramids around the pit so each piece is nearly convex."""
    sx = -1.0 if side == "left" else 1.0
    bands = ((0, 30, 6), (30, 60, 12), (60, 95, 12))  # polar degrees from the half's axis
    far = 0.3

    def ray(theta, phi):
        t, p = math.radians(theta), math.radians(phi)
        return np.array(apex) + far * np.array(
            [sx * math.cos(t), math.sin(t) * math.cos(p), math.sin(t) * math.sin(p)])

    pieces = []
    for lo, hi, count in bands:
        for i in range(count):
            p0, p1 = 360.0 * i / count, 360.0 * (i + 1) / count
            pts = [apex, ray(hi, p0), ray(hi, p1)]
            pts += [ray(lo, p0)] if lo == 0 else [ray(lo, p0), ray(lo, p1)]
            cutter = convex_object("pyramid", pts)
            piece = intersect_copy(flesh, cutter, f"{flesh.name}_c{len(pieces)}")
            bpy.data.objects.remove(cutter)
            if piece is None:
                continue
            hull = convex_object(piece.name, [v.co for v in piece.data.vertices])
            bpy.data.objects.remove(piece)
            hull.name = hull.data.name = f"{flesh.name}_c{len(pieces)}"
            pieces.append(hull)
    return pieces


def export_mujoco(parts, shell, params, props, out):
    fruit, pit = params["fruit"], params["pit"]
    mesh_dir = out / "assets" / "mujoco"
    mesh_dir.mkdir(parents=True, exist_ok=True)
    for old in [*mesh_dir.glob("*.stl"), *mesh_dir.glob("*.skn")]:
        old.unlink()
    pit_centre = pit_matrix(fruit, pit) @ Vector((0, 0, pit["length"] / 2))
    pit_side = "left" if pit_centre.x < 0 else "right"
    apex = (0.0, pit_centre.y, pit_centre.z)

    tiles = skin_tiles(fruit, shell)
    bounds = slab_bounds(fruit, TILES_PER_STRIP)[::-1]  # stem first

    def tile_coordinate(z):
        return np.interp(-z, -bounds, np.arange(TILES_PER_STRIP + 1))

    skins = []
    collision_halves = flesh_collision_halves(fruit, parts["pit"])
    cuts = slice_bounds(fruit)
    strips = strip_surfaces(shell, cuts)
    flesh_names = {side: [f"{NAME}_flesh_{side}_{k}" for k in range(SLICES_PER_HALF)]
                   for side in ("left", "right")}
    pit_slice = int(np.searchsorted(-cuts, -pit_centre.z)) - 1
    pit_flesh = flesh_names[pit_side][pit_slice]
    for old in [*mesh_dir.glob("*.obj"), *mesh_dir.glob("*.png")]:
        old.unlink()
    ramp = flesh_ramp(np.linspace(0, 1, 256))
    write_png(mesh_dir / f"{NAME}_flesh.png", np.repeat(ramp[None] * 255 + 0.5, 4, axis=0))

    def shade(verts):
        return flesh_shade(verts, fruit, parts["pit"])

    def mesh_entry(name, obj, offset=(0, 0, 0), ratio=1.0, extra=""):
        # MuJoCo copies are decimated; masses come from the full-resolution meshes.
        write_stl(obj, mesh_dir / f"{name}.stl", offset, ratio)
        return f'    <mesh name="{name}" class="{NAME}" file="{name}.stl"{extra} />'

    assets, bodies, equality, peel = [], [], [], {"tiles": [], "constraints": {}, "skinJoins": []}

    def fmt(v):
        return " ".join(f"{x:.6g}" for x in v)

    def inertial(p, origin):
        i = np.array(p["inertia"])
        # Thin skin slivers are nearly flat plates, where A + B = C exactly; numerical
        # error can tip that below C, which MuJoCo rejects. Lift the smallest moment.
        values, axes = np.linalg.eigh(i)
        values[0] = max(values[0], values[2] - values[1] + 0.005 * values[2])
        i = axes @ np.diag(values) @ axes.T
        com = np.array(p["com"]) - np.asarray(origin)
        values = [i[0, 0], i[1, 1], i[2, 2], i[0, 1], i[0, 2], i[1, 2]]
        return (f'<inertial pos="{fmt(com)}" mass="{p["mass"]:.6g}" fullinertia="'
                f'{" ".join(f"{x:.9g}" for x in values)}" />')

    n_pieces = 0
    for side in ("left", "right"):
        planes = [(0, 0.0)] + [(2, float(z)) for z in cuts[1:-1]]
        for k, name in enumerate(flesh_names[side]):
            z_hi, z_lo = cuts[k], cuts[k + 1]
            reach = fruit["width"] * 0.75
            cutter = grid_box("slice", (-reach, -reach, z_lo), (reach, reach, z_hi))
            visual = intersect_copy(parts[f"flesh_{side}"], cutter, name)
            bpy.data.objects.remove(cutter)
            write_obj(visual, mesh_dir / f"{name}.obj", shade, planes)
            assets.append(f'    <mesh name="{name}" class="{NAME}" file="{name}.obj" />')
            body = [f'    <body name="{name}">', f'      <freejoint name="{name}_free" />',
                    f'      {inertial(mass_properties(visual, DENSITY["flesh"]), (0, 0, 0))}',
                    f'      <geom name="{name}_visual" class="flesh_visual" mesh="{name}" />']
            bpy.data.objects.remove(visual)
            cutter = box_object("slab", (-0.2, -0.2, z_lo + SLICE_COLLISION_GAP / 2),
                                (0.2, 0.2, z_hi - SLICE_COLLISION_GAP / 2))
            solid = intersect_copy(collision_halves[side], cutter, f"{name}_collision")
            bpy.data.objects.remove(cutter)
            bit = BIT_FLESH[side, k % 2]
            for piece in flesh_pieces(solid, side, apex):
                assets.append(mesh_entry(piece.name, piece))
                body.append(f'      <geom name="{piece.name}" class="flesh_collision" mesh="{piece.name}" '
                            f'contype="{bit}" conaffinity="{BIT_WORLD | BIT_FLESH_ALL & ~bit}" />')
                bpy.data.objects.remove(piece)
                n_pieces += 1
            bpy.data.objects.remove(solid)
            bodies += body + ["    </body>"]
    for half in collision_halves.values():
        bpy.data.objects.remove(half)

    name = f"{NAME}_pit"
    assets.append(mesh_entry(name, parts["pit"], ratio=0.3, extra=' maxhullvert="64"'))
    bodies += [f'    <body name="{name}">', f'      <freejoint name="{name}_free" />',
               f'      {inertial(props["pit"], (0, 0, 0))}',
               f'      <geom name="{name}" class="pit" mesh="{name}" />', "    </body>"]

    cut_welds, slice_welds = [], []
    for k in range(SLICES_PER_HALF):
        left, right = flesh_names["left"][k], flesh_names["right"][k]
        cut_welds.append(f"{NAME}_cut_{k}")
        equality.append(f'    <weld class="{NAME}" name="{cut_welds[-1]}" body1="{left}" body2="{right}" />')
    for side in ("left", "right"):
        for k in range(SLICES_PER_HALF - 1):
            pair = flesh_names[side][k:k + 2]
            slice_welds.append({"equality": f"{NAME}_slice_{side}_{k}", "side": side, "slice": k,
                                "bodies": pair})
            equality.append(f'    <weld class="{NAME}" name="{NAME}_slice_{side}_{k}" '
                            f'body1="{pair[0]}" body2="{pair[1]}" />')
    equality.append(f'    <weld class="{NAME}" name="{NAME}_pit_seat" body1="{NAME}_pit" body2="{pit_flesh}" />')
    peel["flesh"] = flesh_names
    peel["constraints"] = {
        "cut": {"equalities": cut_welds},
        "slices": slice_welds,
        "pit": {"equality": f"{NAME}_pit_seat", "body": f"{NAME}_pit", "flesh": pit_flesh,
                "side": pit_side},
    }

    for side in ("left", "right"):
        for s in range(STRIPS_PER_HALF):
            strip = [t for t in tiles if t["side"] == side and t["strip"] == s]
            depth, previous, bones = 0, None, []
            for t in strip:
                obj = t["obj"]
                p = mass_properties(obj, DENSITY["skin"])
                origin = np.array(t["hinge"]) if previous is not None else np.array(p["com"])
                # Tiles only collide (by their convex hull); the strip's skin is what is seen.
                hull = convex_object(obj.name + "_hull", [v.co for v in obj.data.vertices])
                assets.append(mesh_entry(obj.name, hull, origin))
                bpy.data.objects.remove(hull)
                bones.append((obj.name, origin))
                pos = np.array(origin) - (0 if previous is None else previous)
                indent = "    " + "  " * depth
                bodies.append(f'{indent}<body name="{obj.name}" pos="{fmt(pos)}">')
                if previous is None:
                    bodies.append(f'{indent}  <freejoint name="{obj.name}_free" />')
                else:
                    bodies.append(f'{indent}  <joint name="{obj.name}_bend" class="peel" '
                                  f'axis="{fmt(t["axis"])}" />')
                    bodies.append(f'{indent}  <joint name="{obj.name}_twist" class="peel_twist" '
                                  f'axis="{fmt(t["twist_axis"])}" />')
                    if t["tile"] % TILES_PER_SLICE == 0:
                        # The strip crosses into the next flesh slice here. Locked joints let
                        # this tile move freely from the last one once the slice is cut off.
                        roll = np.cross(t["axis"], t["twist_axis"])
                        for joint, kind, axis in (("x", "slide", (1, 0, 0)), ("y", "slide", (0, 1, 0)),
                                                  ("z", "slide", (0, 0, 1)), ("roll", "hinge", roll)):
                            joint_name = f"{obj.name}_cut_{joint}"
                            bodies.append(f'{indent}  <joint name="{joint_name}" class="skin_cut" '
                                          f'type="{kind}" axis="{fmt(axis)}" />')
                            equality.append(f'    <joint class="{NAME}" name="{joint_name}_lock" joint1="{joint_name}" />')
                            peel["skinJoins"].append({"equality": f"{joint_name}_lock", "side": side,
                                                      "slice": t["tile"] // TILES_PER_SLICE - 1})
                bodies.append(f'{indent}  {inertial(p, origin)}')
                # Attached, a tile meets only the flesh of its own half: at the stem and
                # base the tips of both halves meet, and the other half would catch them.
                own_flesh = BIT_FLESH[side, 0] | BIT_FLESH[side, 1]
                bodies.append(f'{indent}  <geom name="{obj.name}" class="skin" mesh="{obj.name}" '
                              f'conaffinity="{BIT_WORLD | own_flesh}" />')
                flesh = flesh_names[side][t["tile"] // TILES_PER_SLICE]
                anchor = np.array(p["com"]) - np.array(origin)
                # Every tile, the strip's free root at the stem too, is held at its centre of
                # mass: a weld on the root would have to take the twist of the whole strip.
                equality.append(f'    <connect class="{NAME}" name="{obj.name}_attach" body1="{obj.name}" '
                                f'body2="{flesh}" anchor="{fmt(anchor)}" />')
                peel["tiles"].append({"body": obj.name, "geom": obj.name, "equality": f"{obj.name}_attach",
                                      "flesh": flesh, "strip": f"{side}_s{s}", "index": t["tile"],
                                      "normal": t["normal"], "massKg": p["mass"]})
                previous = np.array(origin)
                depth += 1
            for d in range(depth - 1, -1, -1):
                bodies.append("    " + "  " * d + "</body>")
            # One skin per slice: a skin is one surface, which would stretch across the gap
            # when the slices are pulled apart.
            for k in range(SLICES_PER_HALF):
                segment = strips[side, s, k]
                first = k * TILES_PER_SLICE
                write_skin(segment, mesh_dir / f"{segment.name}.skn", bones[first:first + TILES_PER_SLICE],
                           lambda z, first=first: tile_coordinate(z) - first, 1.0)
                skins.append(f'    <skin name="{segment.name}" file="{segment.name}.skn" '
                             f'rgba="{{skin_rgba}}" group="2" />')

    skin_rgba, flesh_rgba, pit_rgba = "0.16 0.24 0.09 1", "0.78 0.82 0.36 1", "0.45 0.27 0.15 1"
    xml = f"""<mujoco model="{NAME}">
  <!-- Generated by scripts/generate_avocado.py (seed {params["seed"]}); edit the generator, not this file.
       Peeling, cutting and pitting are driven by produce_peeling.py in this folder. -->
  <compiler angle="radian" meshdir="assets/mujoco" texturedir="assets/mujoco" inertiafromgeom="false" />
  <option timestep="0.002" integrator="implicitfast" />
  <default>
    <default class="{NAME}">
      <mesh maxhullvert="16" />
      <default class="skin">
        <!-- Stiff contacts: light tiles otherwise get pressed into the flesh by their hinges. -->
        <geom type="mesh" solref="0.004 1" solimp="0.95 0.99 0.0005" contype="{BIT_SKIN}" conaffinity="{BIT_WORLD | BIT_FLESH_ALL}" group="3" friction="0.8 0.01 0.001"
              rgba="{skin_rgba}" />
      </default>
      <default class="peel">
        <joint type="hinge" stiffness="0.003" damping="0.00005" armature="0.00000002" />
      </default>
      <default class="skin_cut">
        <joint armature="0.00000002" />
      </default>
      <default class="peel_twist">
        <joint type="hinge" stiffness="0.012" damping="0.00005" armature="0.00000002" />
      </default>
      <equality solref="0.004 1" />
      <default class="flesh_visual">
        <geom type="mesh" contype="0" conaffinity="0" group="2" material="{NAME}_flesh" />
      </default>
      <default class="flesh_collision">
        <geom type="mesh" solref="0.004 1" solimp="0.95 0.99 0.0005" group="3" friction="0.4 0.01 0.001" rgba="{flesh_rgba[:-1]}0.4" />
      </default>
      <default class="pit">
        <!-- The pit collides with the flesh even in its seat: the flesh's collision cavity
             leaves it {PIT_CLEARANCE * 1000:g} mm of room. -->
        <geom type="mesh" contype="{BIT_PIT}" conaffinity="{BIT_WORLD | BIT_FLESH_ALL}" group="2" friction="0.3 0.01 0.001"
              rgba="{pit_rgba}" />
      </default>
    </default>
  </default>
  <asset>
    <texture name="{NAME}_flesh" type="2d" file="{NAME}_flesh.png" />
    <material name="{NAME}_flesh" texture="{NAME}_flesh" specular="0.25" shininess="0.35" />
{chr(10).join(assets)}
  </asset>
  <worldbody>
    <frame childclass="{NAME}">
{chr(10).join(bodies)}
    </frame>
  </worldbody>
  <equality>
{chr(10).join(equality)}
  </equality>
  <!-- What is seen of the skin: one surface per strip that bends with its tiles. -->
  <deformable>
{chr(10).join(skins).replace("{skin_rgba}", skin_rgba)}
  </deformable>
</mujoco>
"""
    (out / "model.xml").write_text(xml, encoding="utf-8")
    peel["releaseCollision"] = {"skin": BIT_WORLD | BIT_FLESH_ALL, "pit": BIT_WORLD | BIT_FLESH_ALL}
    (out / "mujoco_peel.json").write_text(json.dumps(peel, indent=1) + "\n", encoding="utf-8")
    for t in tiles:
        bpy.data.objects.remove(t["obj"])
    for strip in strips.values():
        bpy.data.objects.remove(strip)
    return len(tiles), n_pieces


# ------------------------------------------------------------ pose and render

def world_bbox(objs):
    pts = np.vstack([[o.matrix_world @ v.co for v in o.data.vertices] for o in objs])
    return pts.min(axis=0), pts.max(axis=0)


def open_pose(parts, params):
    """Halves lying cut face up, side by side; the pit stays in the half holding most of it."""
    pit_side = "left" if params["pit"]["offset"][0] < 0 else "right"
    poses = {}
    for side, angle, y in (("left", -90, -1), ("right", 90, 1)):
        group = [parts[f"skin_{side}"], parts[f"flesh_{side}"]]
        if side == pit_side:
            group.append(parts["pit"])
        rot = Matrix.Rotation(math.radians(angle), 4, "Y")
        for o in group:
            o.matrix_world = rot
        bpy.context.view_layer.update()
        lo, hi = world_bbox(group[:2])
        shift = Matrix.Translation((-(lo[0] + hi[0]) / 2, y * (hi[1] - lo[1]) * 0.62, -lo[2]))
        for o in group:
            poses[o.name] = shift @ rot
    return poses


def animate(parts, poses):
    for o in parts.values():
        o.animation_data_clear()
        for frame, matrix in ((1, Matrix()), (60, poses.get(o.name, Matrix())), (120, Matrix())):
            o.matrix_world = matrix
            o.keyframe_insert("location", frame=frame)
            o.keyframe_insert("rotation_euler", frame=frame)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 120


def setup_render(scene):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1200, 960
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.quality = 90
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.93, 0.93, 0.92, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35

    bpy.ops.mesh.primitive_plane_add(size=4)
    floor = bpy.context.active_object
    floor.name = "render_floor"
    floor.data.materials.append(material("floor", (0.55, 0.55, 0.53), 0.9))
    bpy.ops.object.light_add(type="AREA", location=(0.25, -0.3, 0.45))
    key = bpy.context.active_object
    key.data.energy, key.data.size = 12, 0.6
    key.rotation_euler = (math.radians(40), 0, math.radians(40))
    bpy.ops.object.light_add(type="AREA", location=(-0.35, -0.1, 0.3))
    fill = bpy.context.active_object
    fill.data.energy, fill.data.size = 5, 0.6
    fill.rotation_euler = (math.radians(55), 0, math.radians(-75))
    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    cam.data.lens = 60
    scene.camera = cam
    return cam, [floor, key, fill, cam]


def render(parts, poses, out):
    scene = bpy.context.scene
    cam, helpers = setup_render(scene)
    shots = {"rest": {}, "open": poses}
    for shot, pose in shots.items():
        for o in parts.values():
            o.matrix_world = pose.get(o.name, Matrix())
        bpy.context.view_layer.update()
        lo, hi = world_bbox(list(parts.values()))
        centre = Vector(((lo + hi) / 2).tolist())
        extent = float(np.linalg.norm(hi - lo))
        cam.location = centre + Vector((0.15, -1.0, 0.65)).normalized() * extent * 2.6
        cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(out / "renders" / f"{shot}.webp")
        bpy.ops.render.render(write_still=True)
    for o in parts.values():
        o.matrix_world = Matrix()
    for h in helpers:
        bpy.data.objects.remove(h)


# ----------------------------------------------------------------------- main

def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--no-render", action="store_true")
    args = parser.parse_args(argv)

    params = sample_parameters(args.seed)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts, shell = build(params)
    out = args.out.resolve()
    (out / "assets").mkdir(parents=True, exist_ok=True)

    props = {}
    for key, obj in parts.items():
        props[key] = mass_properties(obj, DENSITY[key.split("_")[0]])
        export_glb(obj, out / "assets" / f"{NAME}_{key}.glb")
    write_urdf(out / "model.urdf", props)
    n_tiles, n_pieces = export_mujoco(parts, shell, params, props, out)
    bpy.data.objects.remove(shell)
    shutil.copy(Path(__file__).with_name("produce_peeling.py"), out / "produce_peeling.py")

    poses = open_pose(parts, params)
    for o in parts.values():
        o.matrix_world = Matrix()
    if not args.no_render:
        (out / "renders").mkdir(exist_ok=True)
        render(parts, poses, out)
    animate(parts, poses)
    bpy.context.scene.frame_set(1)
    bpy.context.preferences.filepaths.save_version = 0  # no model.blend1 backups
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "model.blend"), compress=True)

    total = sum(p["mass"] for p in props.values())
    meta = {
        "object": NAME,
        "generator": "scripts/generate_avocado.py",
        "seed": args.seed,
        "rootLink": NAME,
        "units": "metres",
        "upAxis": "Z",
        "parameters": params,
        "parts": {k: {"link": f"{NAME}_{k}", "mesh": f"assets/{NAME}_{k}.glb",
                      "massKg": round(v["mass"], 5), "volumeM3": v["volume"]}
                  for k, v in props.items()},
        "totalMassKg": round(total, 5),
        "licenseFile": "LICENSE.txt",
        "noticeFile": "NOTICE.md",
    }
    (out / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"MuJoCo: {n_tiles} skin tiles, {n_pieces} flesh collision pieces")
    print(f"avocado seed {args.seed}: {total * 1000:.0f} g, pit "
          f"{params['pit']['width'] * 1000:.1f} x {params['pit']['length'] * 1000:.1f} mm -> {out}")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
