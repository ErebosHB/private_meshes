"""Generate a randomised avocado: skin halves, flesh halves and a loose pit.

Run with Blender (4.2 or newer):

    blender -b --python scripts/generate_avocado.py -- --seed 0 --out objects/produce/avocado

Every seed yields a different but reproducible fruit. The pit varies most: its
width, length, egg shape, cross-section, lumpiness, position along the fruit,
sideways offset and tilt are all sampled, and the flesh cavity is carved from the
same pit mesh, so pit and flesh always fit. The fruit's size, neck and skin
pebbling vary within a realistic Hass-type range.

Outputs into --out: model.urdf and assets/*.glb (rigid parts), model.xml,
mujoco_peel.json, produce_peeling.py and assets/mujoco/ (MuJoCo: skin tiles that
peel off anywhere, flesh chunks that a knife plane can cut apart anywhere and a pit
that collides with the flesh; one *.obj per tile and chunk, the flesh texture
avocado_flesh.png and the pit's *.stl), model.blend, metadata.json and, unless
--no-render is given, renders/rest.webp and renders/open.webp.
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
            if pebbles == "mean":
                d += 0.5 * fruit["pebble_depth"]
            elif pebbles:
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
    return mesh_mass(co, tris, density)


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
    for helper in (outer, inner, shell):
        bpy.data.objects.remove(helper)
    flesh_solid.name = "flesh_full"  # kept for cutting the MuJoCo flesh chunks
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
    return parts, flesh_solid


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
# In MuJoCo every part is a free body and welds hold them together:
#
# - The flesh is cut into chunks: FLESH_SLABS slabs across the long axis, each split
#   into FLESH_SECTORS wedges around it. Neighbouring chunks are welded together.
# - The skin is cut into tiles: rows from stem to base, each split into columns around
#   the fruit. Each tile is welded to the flesh chunk under it, so the skin is as firm
#   as the flesh. Neighbouring tiles are linked by welds that are switched on once one
#   of the two has been peeled.
#
# produce_peeling.py switches the welds: it peels tiles that are pulled off, tears the
# links between tiles that are stretched, and releases every weld a knife plane passes
# between. Every body's frame is parallel to the fruit's frame and sits at the body's
# centre of mass, so at rest any two bodies differ by a translation only. Tiles are
# built straight from the skin's surfaces. The flesh collides as convex hulls of a fine
# grid of points inside each chunk.

SKIN_ROWS = 32
SKIN_COLUMNS = 24
SKIN_COLUMNS_NARROW = 12      # near the stem and the base, where the fruit is narrow
NARROW_RADIUS = 0.011         # rows whose middle radius (m) is below this use fewer columns
FLESH_SECTORS = 12            # multiple of 2, dividing SKIN_COLUMNS_NARROW: tiles nest in chunks
FLESH_SLABS = 14
VISUAL_STEP = 0.0009          # vertex spacing (m) of the skin tiles' visual meshes
# The flesh collides as a copy shrunk by this much (m) under the skin, so a peeled tile
# lies on it where it came off.
FLESH_COLLISION_INSET = 0.0005
# The flesh's collision pieces keep this far (m) from the pit, which collides with the
# flesh at all times: convex pieces bridge the curved cavity with flat faces.
PIT_CLEARANCE = 0.0015
INTRUSION_TOLERANCE = 0.0002  # how far a collision piece may still reach into the pit (m)
CHUNK_GAP = 0.0003            # gap (m) between the collision pieces of neighbouring chunks
COLLISION_GRID = 0.0006       # spacing (m) of the points the collision hulls are taken from
HULL_POINTS = 32              # points kept per flesh collision hull
# Peeled skin tears easily between columns and hardly along a column, so a peel runs
# from stem to base. The runtime multiplies its tear strength by these.
TOUGHNESS = {"across": 1.0, "along": 4.0}
# contype / conaffinity bits. World and robots use bit 1 (MuJoCo's default). Each piece of
# flesh gets a bit of its own once the fruit is cut, so pieces collide with each other but
# not with themselves; before any cut, the whole fruit is one piece.
BIT_WORLD, BIT_SKIN, BIT_PIT = 1, 2, 4
BIT_PIECES = [8 << k for k in range(24)]
BIT_FLESH_ALL = sum(BIT_PIECES)


def fruit_surface(fruit, theta, z, inset=0.0, pebbles=False):
    """Points at azimuth theta and height z (broadcast arrays) on the fruit's outline shrunk
    by inset metres: 0 is the outside of the skin, the skin thickness its inside, which is
    also the outside of the flesh. pebbles is True, False or "mean" (smooth, raised by half
    the pebble depth)."""
    theta, z = np.broadcast_arrays(np.asarray(theta, float), np.asarray(z, float))
    shape = theta.shape
    theta, z = theta.ravel(), z.ravel()
    length, width = fruit["length"] - 2 * inset, fruit["width"] - 2 * inset
    t = np.clip((z - inset) / length, 0.0, 1.0)
    r = width * profile_scale(fruit["peak_shift"], fruit["neck"]) * profile(
        t, fruit["peak_shift"], fruit["neck"])
    dirs = np.stack([np.cos(theta), np.sin(theta)], axis=-1)
    pts = np.concatenate([dirs * r[:, None], (inset + t * length)[:, None]], axis=-1)
    pts[:, :2] += dirs * fruit_displacement(fruit, pebbles)(pts, dirs, t)[:, None]
    return pts.reshape(*shape, 3)


def surface_radius(fruit, theta, z, inset=0.0):
    """Distance from the long axis of fruit_surface at one azimuth and height."""
    p = fruit_surface(fruit, theta, z, inset)
    return float(math.hypot(p[0], p[1]))


def surface_normals(fruit, theta, z, inset=0.0, pebbles=False):
    """Outward unit normals of fruit_surface, by central differences."""
    e = 2e-5
    d_theta = (fruit_surface(fruit, theta + e, z, inset, pebbles)
               - fruit_surface(fruit, theta - e, z, inset, pebbles))
    d_z = fruit_surface(fruit, theta, z + e, inset, pebbles) - fruit_surface(fruit, theta, z - e, inset, pebbles)
    n = np.cross(d_theta, d_z)
    length = np.linalg.norm(n, axis=-1, keepdims=True)
    pole = np.zeros_like(n)
    pole[..., 2] = np.where(np.asarray(z) > fruit["length"] / 2, 1.0, -1.0)
    return np.where(length > 1e-14, n / np.maximum(length, 1e-30), pole)


def meridian(fruit):
    """Heights and arc length from the base along the outline of the skin."""
    t = np.linspace(0, 1, 4001)
    z = t * fruit["length"]
    r = fruit["width"] * profile_scale(fruit["peak_shift"], fruit["neck"]) * profile(
        t, fruit["peak_shift"], fruit["neck"])
    return z, np.concatenate([[0], np.cumsum(np.hypot(np.diff(z), np.diff(r)))])


def slab_bounds(fruit, n):
    """n+1 heights splitting the skin into n bands of equal surface arc length."""
    z, s = meridian(fruit)
    return np.interp(np.linspace(0, s[-1], n + 1), s, z)


def mesh_mass(verts, tris, density):
    a, b, c = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]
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


def skin_rows(fruit):
    """Rows of skin tiles from stem to base: (z_lo, z_hi, column count) each."""
    bounds = slab_bounds(fruit, SKIN_ROWS)[::-1]
    rows = []
    for z_hi, z_lo in zip(bounds[:-1], bounds[1:]):
        narrow = surface_radius(fruit, 0.0, (z_lo + z_hi) / 2) < NARROW_RADIUS
        rows.append((float(z_lo), float(z_hi), SKIN_COLUMNS_NARROW if narrow else SKIN_COLUMNS))
    return rows


def column_angles(n):
    """n+1 azimuths of the column edges; x = 0 (the halving plane) is always an edge."""
    return -math.pi / 2 + 2 * math.pi * np.arange(n + 1) / n


def flesh_slab_bounds(row_edges):
    """Heights (stem first) where the flesh is cut into slabs: the row edges closest to
    FLESH_SLABS equal steps, so every skin tile lies on one slab."""
    targets = np.linspace(row_edges[0], row_edges[-1], FLESH_SLABS + 1)[1:-1]
    picks = {int(np.argmin(np.abs(row_edges - t))) for t in targets} - {0, len(row_edges) - 1}
    return row_edges[[0, *sorted(picks), len(row_edges) - 1]]


def sector_of(theta):
    width = 2 * math.pi / FLESH_SECTORS
    return np.floor(np.mod(np.asarray(theta) + math.pi / 2, 2 * math.pi) / width).astype(int) % FLESH_SECTORS


def tile_mesh(fruit, theta0, theta1, z0, z1, outline):
    """Closed triangle mesh of the skin between azimuths theta0 < theta1 and heights
    z0 < z1: pebbled outside, smooth inside and flat cut sides. Neighbouring tiles share
    their edge vertices and normals, so together they look like one surface.
    Returns vertices, normals and triangles."""
    th = fruit["skin_thickness"]
    mz, ms = outline
    s0, s1 = np.interp([z0, z1], mz, ms)
    zs_probe = np.interp(np.linspace(s0, s1, 5), ms, mz)
    radius = np.hypot(*fruit_surface(fruit, 0.0, zs_probe)[:, :2].T).max()
    nu = max(2, math.ceil(radius * (theta1 - theta0) / VISUAL_STEP))
    nv = max(2, math.ceil((s1 - s0) / VISUAL_STEP))
    T, Z = np.meshgrid(np.linspace(theta0, theta1, nu + 1),
                       np.interp(np.linspace(s0, s1, nv + 1), ms, mz), indexing="ij")
    outer = fruit_surface(fruit, T, Z, 0.0, True)
    inner = fruit_surface(fruit, T, Z, th)
    n_outer = surface_normals(fruit, T, Z, 0.0, True)
    n_inner = -surface_normals(fruit, T, Z, th)
    grids = [(outer, n_outer), (inner, n_inner)]
    walls = ((outer[0], inner[0], (math.sin(theta0), -math.cos(theta0), 0.0)),
             (outer[-1], inner[-1], (-math.sin(theta1), math.cos(theta1), 0.0)),
             (outer[:, 0], inner[:, 0], (0.0, 0.0, -1.0)),
             (outer[:, -1], inner[:, -1], (0.0, 0.0, 1.0)))
    for a, b, direction in walls:
        grid = np.stack([a, b], axis=1)
        grids.append((grid, np.broadcast_to(np.asarray(direction), grid.shape)))
    verts, normals, tris, base = [], [], [], 0
    for grid, normal in grids:
        rows, cols = grid.shape[:2]
        idx = np.arange(rows * cols).reshape(rows, cols) + base
        quads = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], axis=-1).reshape(-1, 4)
        tris.append(np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]))
        verts.append(grid.reshape(-1, 3))
        normals.append(np.asarray(normal, float).reshape(-1, 3))
        base += rows * cols
    verts, normals, tris = np.vstack(verts), np.vstack(normals), np.vstack(tris)
    corners = verts[tris]
    face = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    tris = tris[np.linalg.norm(face, axis=1) > 1e-12]  # the edges that collapse at the poles
    face = face[np.linalg.norm(face, axis=1) > 1e-12]
    flip = np.einsum("ij,ij->i", face, normals[tris].sum(axis=1)) < 0
    tris[flip] = tris[flip][:, ::-1]
    used, tris = np.unique(tris, return_inverse=True)
    return verts[used], normals[used], tris.reshape(-1, 3)


def write_obj_arrays(path, verts, normals, tris, uv=None, title=""):
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# {title}, generated by scripts/generate_avocado.py\n")
        f.writelines(f"v {x:.6f} {y:.6f} {z:.6f}\n" for x, y, z in verts)
        if uv is not None:
            f.writelines(f"vt {u:.4f} 0.5\n" for u in uv)
        f.writelines(f"vn {x:.4f} {y:.4f} {z:.4f}\n" for x, y, z in normals)
        if uv is None:
            f.writelines(f"f {a}//{a} {b}//{b} {c}//{c}\n" for a, b, c in tris + 1)
        else:
            f.writelines(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}\n" for a, b, c in tris + 1)


def write_obj(obj, path, shade, planes, offset):
    """Write a textured Wavefront OBJ of obj for MuJoCo, shifted by -offset.

    shade gives each vertex its texture coordinate along the flesh colour ramp. Faces on
    one of the cut planes, given as (normal, distance), get their own vertices and flat
    normals; the curved surfaces are smoothed, so no shading bleeds across a cut edge.
    """
    mesh = obj.data
    mesh.calc_loop_triangles()
    co = np.array([v.co for v in mesh.vertices])
    faces = np.array([t.vertices for t in mesh.loop_triangles])
    group = np.zeros(len(faces), dtype=int)
    for g, (normal, distance) in enumerate(planes, start=1):
        on_plane = np.all(np.abs(co[faces] @ np.asarray(normal) - distance) < 1e-6, axis=1)
        group[on_plane & (group == 0)] = g
    used, index = np.unique(faces + (group * len(co))[:, None], return_inverse=True)
    faces = index.reshape(-1, 3)
    verts = co[used % len(co)]
    corners = verts[faces]
    face_normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    normals = np.zeros_like(verts)
    for k in range(3):
        np.add.at(normals, faces[:, k], face_normals)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
    write_obj_arrays(path, verts - np.asarray(offset), normals, faces, shade(verts), obj.name)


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


def intersect_copy(source, cutter, name):
    """source cut down to what lies inside cutter, or None if nothing does."""
    cutter_co = np.array([cutter.matrix_world @ v.co for v in cutter.data.vertices])
    lo, hi = cutter_co.min(axis=0) - 1e-5, cutter_co.max(axis=0) + 1e-5

    def inside(obj):
        co = np.array([v.co for v in obj.data.vertices])
        return len(obj.data.polygons) >= 4 and bool(np.all((co >= lo) & (co <= hi)))

    # EXACT occasionally drops a valid piece, or keeps more than it should; then try
    # the other solver.
    empty = False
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


def grid_wedge(name, phi0, phi1, z_lo, z_hi, far=0.06, spacing=0.0015):
    """A prism over the wedge between azimuths phi0 < phi1 around the Z axis, from z_lo to
    z_hi. Its two flat sides are fine grids of quads, so the faces it cuts get interior
    vertices (see grid_box)."""
    radii = np.linspace(0, far, math.ceil(far / spacing) + 1)
    zs = np.linspace(z_lo, z_hi, max(1, math.ceil((z_hi - z_lo) / spacing)) + 1)
    bm = bmesh.new()
    verts = {}

    def vert(phi, r, z):
        key = tuple(round(float(x), 9) for x in (r * math.cos(phi), r * math.sin(phi), z))
        if key not in verts:
            verts[key] = bm.verts.new(key)
        return verts[key]

    for phi in (phi0, phi1):
        for i in range(len(radii) - 1):
            for j in range(len(zs) - 1):
                bm.faces.new([vert(phi, radii[i], zs[j]), vert(phi, radii[i + 1], zs[j]),
                              vert(phi, radii[i + 1], zs[j + 1]), vert(phi, radii[i], zs[j + 1])])
    for j in range(len(zs) - 1):
        bm.faces.new([vert(phi0, far, zs[j]), vert(phi1, far, zs[j]),
                      vert(phi1, far, zs[j + 1]), vert(phi0, far, zs[j + 1])])
    for z in (z_lo, z_hi):
        bm.faces.new([vert(phi0, r, z) for r in radii] + [vert(phi1, r, z) for r in radii[:0:-1]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def convex_hull(points):
    """Vertices and outward face planes (normals, offsets) of the convex hull of points."""
    bm = bmesh.new()
    for p in points:
        bm.verts.new(tuple(p))
    hull = bmesh.ops.convex_hull(bm, input=bm.verts)
    loose = {g for g in hull["geom_interior"] + hull["geom_unused"] if isinstance(g, bmesh.types.BMVert)}
    bmesh.ops.delete(bm, geom=list(loose), context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    verts = np.array([v.co for v in bm.verts])
    normals = np.array([f.normal for f in bm.faces])
    offsets = np.array([f.normal.dot(f.verts[0].co) for f in bm.faces])
    bm.free()
    return verts, normals, offsets


def farthest_points(points, k):
    """k of the points, spread out: each the farthest from those already picked."""
    if len(points) <= k:
        return points
    picked = [int(np.argmax(np.linalg.norm(points - points.mean(axis=0), axis=1)))]
    dist = np.linalg.norm(points - points[picked[0]], axis=1)
    for _ in range(k - 1):
        picked.append(int(np.argmax(dist)))
        dist = np.minimum(dist, np.linalg.norm(points - points[picked[-1]], axis=1))
    return points[picked]


def bilinear(table, xs, ys, x, y):
    """Interpolate table[i, j] given at the regular grids xs, ys."""
    fx = np.clip((x - xs[0]) / (xs[1] - xs[0]), 0, len(xs) - 1 - 1e-9)
    fy = np.clip((y - ys[0]) / (ys[1] - ys[0]), 0, len(ys) - 1 - 1e-9)
    i, j = fx.astype(int), fy.astype(int)
    u, v = fx - i, fy - j
    return ((1 - u) * (1 - v) * table[i, j] + u * (1 - v) * table[i + 1, j]
            + (1 - u) * v * table[i, j + 1] + u * v * table[i + 1, j + 1])


def pit_radius(pit_obj):
    """The pit's centre and a function giving its radius from there along unit directions
    (the pit is star-shaped around its centre)."""
    from mathutils.bvhtree import BVHTree
    co = [v.co.copy() for v in pit_obj.data.vertices]
    bvh = BVHTree.FromPolygons(co, [tuple(p.vertices) for p in pit_obj.data.polygons])
    centre = np.mean(np.array(co), axis=0)
    alphas, betas = np.linspace(0, math.pi, 181), np.linspace(-math.pi, math.pi, 361)
    table = np.zeros((len(alphas), len(betas)))
    for i, a in enumerate(alphas):
        for j, b in enumerate(betas):
            d = Vector((math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a)))
            hit = bvh.ray_cast(Vector(centre.tolist()), d)
            if hit[3] is None:
                raise RuntimeError("The pit is not star-shaped around its centre")
            table[i, j] = hit[3]

    def radius(dirs):
        return bilinear(table, alphas, betas, np.arccos(np.clip(dirs[:, 2], -1, 1)),
                        np.arctan2(dirs[:, 1], dirs[:, 0]))

    return centre, radius


def flesh_collision_points(fruit, slabs, centre, radius_of_pit):
    """Points on a fine grid inside the flesh, inset under the skin and clear of the pit,
    per chunk: {(slab, sector): points}."""
    inset = fruit["skin_thickness"] + FLESH_COLLISION_INSET
    thetas = np.linspace(-math.pi, math.pi, 361)
    heights = np.linspace(0, fruit["length"], 601)
    T, Z = np.meshgrid(thetas, heights, indexing="ij")
    outline = np.hypot(*np.moveaxis(fruit_surface(fruit, T, Z, inset)[..., :2], -1, 0))
    reach = outline.max()
    width = 2 * math.pi / FLESH_SECTORS
    h = COLLISION_GRID
    axis = np.arange(-reach, reach + h, h)
    cells = {}
    for k, (z_hi, z_lo) in enumerate(zip(slabs[:-1], slabs[1:])):
        X, Y, Zs = np.meshgrid(axis, axis, np.arange(z_lo + h / 2, z_hi, h), indexing="ij")
        p = np.stack([X.ravel(), Y.ravel(), Zs.ravel()], axis=1)
        r, theta = np.hypot(p[:, 0], p[:, 1]), np.arctan2(p[:, 1], p[:, 0])
        keep = r < bilinear(outline, thetas, heights, theta, p[:, 2])
        p, r, theta = p[keep], r[keep], theta[keep]
        d = p - centre
        rho = np.linalg.norm(d, axis=1)
        keep = rho > radius_of_pit(d / rho[:, None]) + PIT_CLEARANCE
        keep &= (p[:, 2] - z_lo > CHUNK_GAP / 2) & (z_hi - p[:, 2] > CHUNK_GAP / 2)
        sector = sector_of(theta)
        offset = np.mod(theta + math.pi / 2, width)
        keep &= r * np.sin(np.minimum(offset, width - offset)) > CHUNK_GAP / 2
        for q in range(FLESH_SECTORS):
            cells[k, q] = p[keep & (sector == q)]
    return cells


def hull_pieces(points, centre, pit_points, depth=0):
    """Convex hulls covering points, none reaching into the pit: a cell whose hull would is
    split into cones around the pit centre, by polar angle, then by azimuth."""
    if len(points) < 12 or np.linalg.svd(points - points.mean(axis=0), compute_uv=False)[-1] \
            < COLLISION_GRID * math.sqrt(len(points)) / 4:
        return []  # a sliver, nearly flat
    verts, normals, offsets = convex_hull(points)
    near = pit_points[np.all((pit_points >= verts.min(axis=0)) & (pit_points <= verts.max(axis=0)), axis=1)]
    depth_inside = (offsets[None] - near @ normals.T).min(axis=1) if len(near) else np.zeros(0)
    if not len(near) or depth_inside.max() <= INTRUSION_TOLERANCE:
        return [verts]
    if depth == 2:
        raise RuntimeError(f"A flesh collision piece reaches {depth_inside.max() * 1000:.2f} mm into the pit")
    d = points - centre
    if depth == 0:
        key = np.floor(np.degrees(np.arccos(np.clip(d[:, 2] / np.linalg.norm(d, axis=1), -1, 1))) / 15)
    else:
        key = np.floor(np.degrees(np.arctan2(d[:, 1], d[:, 0])) / 30)
    pieces = []
    for value in np.unique(key):
        pieces += hull_pieces(points[key == value], centre, pit_points, depth + 1)
    return pieces


def export_mujoco(parts, flesh_solid, params, props, out):
    fruit, pit = params["fruit"], params["pit"]
    th = fruit["skin_thickness"]
    mesh_dir = out / "assets" / "mujoco"
    mesh_dir.mkdir(parents=True, exist_ok=True)
    for old in [*mesh_dir.glob("*.stl"), *mesh_dir.glob("*.skn"), *mesh_dir.glob("*.obj"), *mesh_dir.glob("*.png")]:
        old.unlink()
    rng = np.random.default_rng(params["seed"])
    outline = meridian(fruit)
    rows = skin_rows(fruit)
    row_edges = np.array([rows[0][1]] + [r[0] for r in rows])  # stem first
    slabs = flesh_slab_bounds(row_edges)
    sector_edges = column_angles(FLESH_SECTORS)

    def slab_of(z):
        return int(np.clip(np.searchsorted(-slabs, -z) - 1, 0, len(slabs) - 2))

    def mid_skin(theta, z):
        return (fruit_surface(fruit, theta, z) + fruit_surface(fruit, theta, z, th)) / 2

    def fmt(v):
        return " ".join(f"{x:.6g}" for x in v)

    def inertial(p):
        i = np.array(p["inertia"])
        # Thin skin tiles are nearly flat plates, where A + B = C exactly; numerical
        # error can tip that below C, which MuJoCo rejects. Lift the smallest moment.
        values, axes = np.linalg.eigh(i)
        values[0] = max(values[0], values[2] - values[1] + 0.005 * values[2])
        i = axes @ np.diag(values) @ axes.T
        values = [i[0, 0], i[1, 1], i[2, 2], i[0, 1], i[0, 2], i[1, 2]]
        return (f'<inertial pos="0 0 0" mass="{p["mass"]:.6g}" fullinertia="'
                f'{" ".join(f"{x:.9g}" for x in values)}" />')

    def hull_mesh(name, points, origin):
        pts = np.round(np.asarray(points) - origin, 7)
        return f'    <mesh name="{name}" class="{NAME}" vertex="{fmt(pts.ravel())}" />'

    assets, bodies, equality = [], [], []
    peel = {"format": 2, "bits": {"world": BIT_WORLD, "skin": BIT_SKIN, "pit": BIT_PIT, "flesh": BIT_PIECES},
            "slabBounds": slabs.tolist(), "sectorAngles": sector_edges.tolist(),
            "flesh": [], "fleshWelds": [], "tiles": [], "links": []}

    # ----- flesh chunks: visual meshes cut with booleans, collision from a point grid
    ramp = flesh_ramp(np.linspace(0, 1, 256))
    write_png(mesh_dir / f"{NAME}_flesh.png", np.repeat(ramp[None] * 255 + 0.5, 4, axis=0))

    def shade(verts):
        return flesh_shade(verts, fruit, parts["pit"])

    centre, radius_of_pit = pit_radius(parts["pit"])
    pit_points = np.array([v.co for v in parts["pit"].data.vertices])
    cells = flesh_collision_points(fruit, slabs, centre, radius_of_pit)
    planes = [((0.0, 0.0, 1.0), float(z)) for z in slabs[1:-1]]
    planes += [((-math.sin(a), math.cos(a), 0.0), 0.0) for a in sector_edges[:-1]]
    chunks = {}
    n_pieces = 0
    reach = fruit["width"] * 0.75
    for k, (z_hi, z_lo) in enumerate(zip(slabs[:-1], slabs[1:])):
        box_lo = z_lo - (0.01 if k == len(slabs) - 2 else 0)
        box_hi = z_hi + (0.01 if k == 0 else 0)
        cutter = grid_box("slab", (-reach, -reach, box_lo), (reach, reach, box_hi))
        slab = intersect_copy(flesh_solid, cutter, f"slab_{k}")
        bpy.data.objects.remove(cutter)
        for q in range(FLESH_SECTORS):
            name = f"{NAME}_flesh_{k:02d}_{q:02d}"
            wedge = grid_wedge("wedge", sector_edges[q], sector_edges[q + 1], box_lo - 0.002, box_hi + 0.002)
            visual = intersect_copy(slab, wedge, name)
            bpy.data.objects.remove(wedge)
            if visual is None:
                raise RuntimeError(f"Empty flesh chunk {name}")
            p = mass_properties(visual, DENSITY["flesh"])
            origin = np.array(p["com"])
            write_obj(visual, mesh_dir / f"{name}.obj", shade, planes, origin)
            bpy.data.objects.remove(visual)
            assets.append(f'    <mesh name="{name}" class="{NAME}" file="{name}.obj" />')
            body = [f'    <body name="{name}" pos="{fmt(origin)}">', f'      <freejoint name="{name}_free" />',
                    f"      {inertial(p)}", f'      <geom name="{name}_visual" class="flesh_visual" mesh="{name}" />']
            geoms = []
            for verts in hull_pieces(cells[k, q], centre, pit_points):
                geoms.append(f"{name}_c{len(geoms)}")
                assets.append(hull_mesh(geoms[-1], farthest_points(verts, HULL_POINTS), origin))
                body.append(f'      <geom name="{geoms[-1]}" class="flesh_collision" mesh="{geoms[-1]}" />')
            n_pieces += len(geoms)
            chunks[k, q] = {"name": name, "origin": origin, "lines": body}
            peel["flesh"].append({"body": name, "slab": k, "sector": q,
                                  "side": "right" if q < FLESH_SECTORS // 2 else "left",
                                  "position": origin.tolist(), "geoms": geoms, "massKg": p["mass"]})
        bpy.data.objects.remove(slab)

    def weld(cls, name, body1, body2, anchor, active=True):
        a = np.asarray(anchor) - chunk_or_tile_origin[body2]
        state = "" if active else ' active="false"'
        equality.append(f'    <weld class="{cls}" name="{name}" body1="{body1}" body2="{body2}" '
                        f'anchor="{fmt(a)}"{state} />')

    chunk_or_tile_origin = {c["name"]: c["origin"] for c in chunks.values()}
    n_slabs = len(slabs) - 1
    for k in range(n_slabs):
        for q in range(FLESH_SECTORS):
            a = chunks[k, q]["name"]
            z_mid = (slabs[k] + slabs[k + 1]) / 2
            phi = sector_edges[q + 1]
            r = 0.5 * surface_radius(fruit, phi, z_mid, th)
            neighbours = [(chunks[k, (q + 1) % FLESH_SECTORS]["name"], (r * math.cos(phi), r * math.sin(phi), z_mid))]
            if k + 1 < n_slabs:
                phi = (sector_edges[q] + sector_edges[q + 1]) / 2
                r = 0.5 * surface_radius(fruit, phi, slabs[k + 1], th)
                neighbours.append((chunks[k + 1, q]["name"], (r * math.cos(phi), r * math.sin(phi), slabs[k + 1])))
            for b, anchor in neighbours:
                name = f"{NAME}_flesh_weld_{len(peel['fleshWelds'])}"
                weld(f"{NAME}_flesh", name, a, b, anchor)
                peel["fleshWelds"].append({"equality": name, "bodies": [a, b]})

    # ----- the pit, welded into the chunk around its centre (after the chunks, which are
    # closed with the shells of their skin tiles below)
    name = f"{NAME}_pit"
    pit_com = np.array(props["pit"]["com"])
    write_stl(parts["pit"], mesh_dir / f"{name}.stl", pit_com, 0.3)
    assets.append(f'    <mesh name="{name}" class="{NAME}" file="{name}.stl" maxhullvert="64" />')
    bodies += [f'    <body name="{name}" pos="{fmt(pit_com)}">', f'      <freejoint name="{name}_free" />',
               f'      {inertial(props["pit"])}',
               f'      <geom name="{name}" class="pit" mesh="{name}" />', "    </body>"]
    pit_centre = pit_matrix(fruit, pit) @ Vector((0, 0, pit["length"] / 2))
    pit_side = "left" if pit_centre.x < 0 else "right"
    seat_angle = math.atan2(pit_centre.y, pit_centre.x) if math.hypot(pit_centre.x, pit_centre.y) > 1e-4 \
        else (math.pi if pit_side == "left" else 0.0)
    seat = chunks[slab_of(pit_centre.z), int(sector_of(seat_angle))]["name"]
    chunk_or_tile_origin[name] = pit_com
    weld(NAME, f"{NAME}_pit_seat", name, seat, pit_com)
    peel["pit"] = {"equality": f"{NAME}_pit_seat", "body": name, "flesh": seat, "side": pit_side,
                   "position": pit_com.tolist(), "geoms": [name]}

    # ----- skin tiles, built from the skin's surfaces
    grid, tile_bodies = {}, []
    tile_mass = 0.0
    for i, (z_lo, z_hi, n) in enumerate(rows):
        edges = column_angles(n)
        z_mid = float(np.interp(np.interp([z_lo, z_hi], *outline).mean(), outline[1], outline[0]))
        for j in range(n):
            t0, t1 = float(edges[j]), float(edges[j + 1])
            name = f"{NAME}_skin_{i:02d}_{j:02d}"
            verts, normals, tris = tile_mesh(fruit, t0, t1, z_lo, z_hi, outline)
            p = mesh_mass(verts, tris, DENSITY["skin"])
            if p["volume"] <= 0:
                raise RuntimeError(f"{name} is turned inside out")
            tile_mass += p["mass"]
            origin = np.array(p["com"])
            write_obj_arrays(mesh_dir / f"{name}.obj", verts - origin, normals, tris, title=name)
            T, Z = np.meshgrid([t0, (t0 + t1) / 2, t1], [z_lo, z_mid, z_hi], indexing="ij")
            hull = np.vstack([fruit_surface(fruit, T, Z, 0.0, "mean").reshape(-1, 3),
                              fruit_surface(fruit, T, Z, th).reshape(-1, 3)])
            hull = np.unique(np.round(hull, 7), axis=0)
            assets.append(f'    <mesh name="{name}" class="{NAME}" file="{name}.obj" />')
            assets.append(hull_mesh(f"{name}_collision", hull, origin))
            theta_mid = (t0 + t1) / 2
            seat = chunks[slab_of(z_mid), int(sector_of(theta_mid))]
            flesh = seat["name"]
            # While the tile is on, the fruit collides through this copy of it on the flesh: the
            # flesh chunk is much heavier than the tile, so contacts stay firm.
            seat["lines"].append(f'      <geom name="{name}_shell" class="skin" mesh="{name}_collision" '
                                 f'pos="{fmt(origin - seat["origin"])}" />')
            tile_bodies += [f'    <body name="{name}" pos="{fmt(origin)}">', f'      <freejoint name="{name}_free" />',
                            f"      {inertial(p)}",
                            f'      <geom name="{name}_visual" class="skin_visual" mesh="{name}" />',
                            f'      <geom name="{name}" class="skin_peeled" mesh="{name}_collision" />', "    </body>"]
            chunk_or_tile_origin[name] = origin
            weld(f"{NAME}_attach", f"{name}_attach", name, flesh, origin)
            probes = mid_skin(np.array([theta_mid, theta_mid, t0, t1]), np.array([z_lo, z_hi, z_mid, z_mid]))
            normal = surface_normals(fruit, theta_mid, z_mid)
            grid[i, j] = (name, t0, t1)
            peel["tiles"].append({"body": name, "geom": name, "shell": f"{name}_shell", "visual": f"{name}_visual",
                                  "equality": f"{name}_attach", "flesh": flesh, "row": i, "column": j,
                                  "position": origin.tolist(), "probes": probes.round(7).tolist(),
                                  "normal": normal.round(6).tolist(), "massKg": p["mass"]})

    # ----- links between neighbouring tiles, switched on once one of them is peeled: a
    # point connection at each end of their shared edge, which makes a hinge along it
    def link(kind, a, b, ends):
        ends = np.asarray(ends)
        name = f"{NAME}_link_{len(peel['links'])}"
        for end, point in enumerate(ends):
            anchor = point - chunk_or_tile_origin[a]  # connect anchors are in body1's frame
            equality.append(f'    <connect class="{NAME}_link" name="{name}_{end}" body1="{a}" body2="{b}" '
                            f'anchor="{fmt(anchor)}" active="false" />')
        peel["links"].append({"equalities": [f"{name}_0", f"{name}_1"], "tiles": [a, b], "kind": kind,
                              "toughness": round(float(TOUGHNESS[kind] * rng.uniform(0.75, 1.25)), 3),
                              "ends": ends.round(7).tolist()})

    for i, (z_lo, z_hi, n) in enumerate(rows):
        for j in range(n):
            a, t0, t1 = grid[i, j]
            b = grid[i, (j + 1) % n][0]
            link("across", a, b, mid_skin(np.array([t1, t1]), np.array([z_lo, z_hi])))
            if i + 1 < len(rows):
                below = rows[i + 1]
                for jj in range(below[2]):
                    c, u0, u1 = grid[i + 1, jj]
                    lo, hi = max(t0, u0), min(t1, u1)
                    if hi - lo > 1e-9:
                        link("along", a, c, mid_skin(np.array([lo, hi]), np.array([z_lo, z_lo])))

    # Chunks first, then the tiles: MuJoCo factorises from the last degree of freedom back,
    # and a tile, coupled to its chunk only, is cheap to eliminate first.
    chunk_bodies = [line for c in chunks.values() for line in c["lines"] + ["    </body>"]]
    bodies = chunk_bodies + bodies + tile_bodies
    skin_rgba, flesh_rgba, pit_rgba = "0.16 0.24 0.09 1", "0.78 0.82 0.36 1", "0.45 0.27 0.15 1"
    fruit_bits = BIT_PIECES[0]
    xml = f"""<mujoco model="{NAME}">
  <!-- Generated by scripts/generate_avocado.py (seed {params["seed"]}); edit the generator, not this file.
       Peeling, cutting and pitting are driven by produce_peeling.py in this folder. -->
  <compiler angle="radian" meshdir="assets/mujoco" texturedir="assets/mujoco" inertiafromgeom="false" />
  <!-- Elliptic friction cones with a high impedance ratio keep a held fruit from creeping out of
       a gripper. A scene the fruit is attached to keeps its own options: set them there too. -->
  <option timestep="0.002" integrator="implicitfast" cone="elliptic" impratio="10" />
  <default>
    <default class="{NAME}">
      <mesh maxhullvert="{HULL_POINTS}" />
      <!-- Stiff welds and contacts (impedance close to 1): the parts are light, and MuJoCo's
           soft constraints give way in proportion to the force over the mass. A high solmix
           makes the fruit's contact parameters win over the defaults of whatever it touches. -->
      <equality solref="0.004 1" solimp="0.99 0.999 0.001" />
      <default class="{NAME}_attach">
        <equality solref="0.004 1" solimp="0.99 0.999 0.001" />
      </default>
      <default class="{NAME}_flesh">
        <equality solref="0.004 1" solimp="0.99 0.999 0.001" />
      </default>
      <default class="{NAME}_link">
        <equality solref="0.004 1" solimp="0.99 0.999 0.001" />
      </default>
      <default class="skin">
        <!-- A tile's collision shape on the flesh, while the tile is on. -->
        <geom type="mesh" contype="{BIT_SKIN}" conaffinity="{BIT_WORLD | BIT_FLESH_ALL & ~fruit_bits}" group="3"
              solref="0.004 1" solimp="0.99 0.999 0.0005" solmix="1000" friction="0.8 0.01 0.001" rgba="{skin_rgba}" />
        <default class="skin_peeled">
          <!-- The tile's own collision shape, switched on when it comes off. Soft: a 0.05 g
               flake caught between stiff contacts would make the simulation unstable. -->
          <geom contype="0" conaffinity="0" solref="0.01 1" solimp="0.9 0.95 0.001" solmix="1000000" />
        </default>
      </default>
      <default class="skin_visual">
        <geom type="mesh" contype="0" conaffinity="0" group="2" material="{NAME}_skin" />
      </default>
      <default class="flesh_visual">
        <geom type="mesh" contype="0" conaffinity="0" group="2" material="{NAME}_flesh" />
      </default>
      <default class="flesh_collision">
        <geom type="mesh" contype="{fruit_bits}" conaffinity="{BIT_WORLD | BIT_PIT | BIT_FLESH_ALL & ~fruit_bits}" group="3"
              solref="0.004 1" solimp="0.99 0.999 0.0005" solmix="1000" friction="0.4 0.01 0.001" rgba="{flesh_rgba[:-1]}0.4" />
      </default>
      <default class="pit">
        <!-- The pit collides with the flesh even in its seat: the flesh's collision pieces
             leave it {PIT_CLEARANCE * 1000:g} mm of room. -->
        <geom type="mesh" contype="{BIT_PIT}" conaffinity="{BIT_WORLD | BIT_FLESH_ALL}" group="2" friction="0.3 0.01 0.001"
              solref="0.004 1" solimp="0.99 0.999 0.0005" solmix="1000"
              rgba="{pit_rgba}" />
      </default>
    </default>
  </default>
  <asset>
    <texture name="{NAME}_flesh" type="2d" file="{NAME}_flesh.png" />
    <material name="{NAME}_flesh" texture="{NAME}_flesh" specular="0.25" shininess="0.35" />
    <material name="{NAME}_skin" rgba="{skin_rgba}" specular="0.3" shininess="0.5" />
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
</mujoco>
"""
    (out / "model.xml").write_text(xml, encoding="utf-8")
    (out / "mujoco_peel.json").write_text(json.dumps(peel, separators=(",", ":")) + "\n", encoding="utf-8")
    return len(peel["tiles"]), len(peel["links"]), len(chunks), n_pieces, tile_mass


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
    parts, flesh_solid = build(params)
    out = args.out.resolve()
    (out / "assets").mkdir(parents=True, exist_ok=True)

    props = {}
    for key, obj in parts.items():
        props[key] = mass_properties(obj, DENSITY[key.split("_")[0]])
        export_glb(obj, out / "assets" / f"{NAME}_{key}.glb")
    write_urdf(out / "model.urdf", props)
    n_tiles, n_links, n_chunks, n_pieces, skin_mass = export_mujoco(parts, flesh_solid, params, props, out)
    bpy.data.objects.remove(flesh_solid)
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
    print(f"MuJoCo: {n_tiles} skin tiles ({skin_mass * 1000:.1f} g), {n_links} links between them, "
          f"{n_chunks} flesh chunks with {n_pieces} collision pieces")
    print(f"avocado seed {args.seed}: {total * 1000:.0f} g, pit "
          f"{params['pit']['width'] * 1000:.1f} x {params['pit']['length'] * 1000:.1f} mm -> {out}")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
