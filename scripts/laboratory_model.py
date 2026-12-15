"""Shared Blender code for the laboratory models built from a script (run inside Blender 5.2+).

A build script describes its object as a Model and calls run(model). That writes model.blend,
model.urdf, assets/*.glb and renders/{rest,open}.webp into objects/laboratory/<slug>/ and prints the
size, joints and frames for objects/laboratory/collection.json on a line starting with ENTRY.

    blender --background --factory-startup --python scripts/<build script>.py -- [--no-render] [--out <folder>]
"""
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 1200, 960
SEG = 64


@dataclass
class Model:
    """One articulated object. All lengths are metres."""
    slug: str
    parts: dict          # link: [(material, bmesh, has_mass)], each in its link frame, root link first
    joints: dict         # child link: (parent, type, origin, axis, lower, upper, inspection position)
    frames: list         # (name, link, origin, rpy, purpose)
    collisions: dict     # link: [(kind, centre, rpy, dimensions)]
    sweeps: list         # poses ({link: position}) in which no two links may intersect
    contacts: set = field(default_factory=set)     # frozenset link pairs that touch by design


# Collection palette: off-white, clay accent, dark grey; plus grey, PTFE and glass.
PALETTE = {
    "board": dict(color=(0.62, 0.60, 0.56), rough=0.45),
    "accent": dict(color=(0.55, 0.14, 0.05), rough=0.5),
    "dark": dict(color=(0.05, 0.055, 0.055), rough=0.6),
    "grey": dict(color=(0.30, 0.31, 0.31), rough=0.55),
    "ptfe": dict(color=(0.78, 0.79, 0.78), rough=0.4),
    "print": dict(color=(0.80, 0.80, 0.78), rough=0.7),
    "glass": dict(color=(0.96, 0.98, 0.98), rough=0.02, glass=True),
    "clear_pp": dict(color=(0.93, 0.95, 0.95), rough=0.30, glass=True, alpha=0.5),
}
DENSITY = {"board": 905, "accent": 905, "dark": 905, "grey": 905, "ptfe": 2200, "glass": 2230, "clear_pp": 905}


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    d = PALETTE[name]
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*d["color"], 0.3 if d.get("glass") else 1)
    m.use_nodes = True
    sh = m.node_tree.nodes.get("Principled BSDF")
    sh.inputs["Base Color"].default_value = (*d["color"], 1)
    sh.inputs["Roughness"].default_value = d["rough"]
    if d.get("glass"):
        sh.inputs["Transmission Weight"].default_value = 1.0
        sh.inputs["IOR"].default_value = 1.47
    return m


def glass_for_export(on):
    """GLBs carry glass as plain alpha blending, which every URDF viewer understands."""
    for name, d in PALETTE.items():
        if d.get("glass") and name in bpy.data.materials:
            sh = bpy.data.materials[name].node_tree.nodes.get("Principled BSDF")
            sh.inputs["Transmission Weight"].default_value = 0.0 if on else 1.0
            sh.inputs["Alpha"].default_value = d.get("alpha", 0.28) if on else 1.0


# ------------------------------------------------------------------------------------------ meshes
ALONG_NEG_X = Matrix.Rotation(-math.pi / 2, 4, "Y")        # local Z -> -X
ALONG_NEG_Y = Matrix.Rotation(math.pi / 2, 4, "X")         # local Z -> -Y


def lathe(profile, m=None, seg=SEG):
    """Revolve (r, z) points about Z. Ends on the axis give a solid, otherwise the profile closes itself."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-7:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z))
                          for i in range(seg)])
    pairs = list(zip(rings, rings[1:]))
    if len(rings[0]) > 1 and len(rings[-1]) > 1:
        pairs.append((rings[-1], rings[0]))
    for a, b in pairs:
        for i in range(seg):
            j = (i + 1) % seg
            ring = [a[0]] if len(a) == 1 else [a[i], a[j]]
            ring += [b[0]] if len(b) == 1 else [b[j], b[i]]
            bm.faces.new(ring)
    return finish(bm, m)


def box(center, size, bevel=0.0, m=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector(v.co[i] * size[i] + center[i] for i in range(3))
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", profile=0.5)
    return finish(bm, m)


def thread(root, crest, z0, pitch, turns, width, per_turn=48):
    """Raised right-hand screw thread on a cylinder of radius root, fading out at both ends."""
    bm = bmesh.new()
    n = round(turns * per_turn)
    rows = []
    for i in range(n + 1):
        a = 2 * math.pi * i / per_turn
        fade = min(1.0, i / (per_turn / 8), (n - i) / (per_turn / 8))
        r, z = root - 0.0002, z0 + pitch * i / per_turn
        top = root + (crest - root) * fade
        rows.append([bm.verts.new((q * math.cos(a), q * math.sin(a), z + dz))
                     for q, dz in ((r, -width / 2), (top, -width / 5), (top, width / 5), (r, width / 2))])
    for a, b in zip(rows, rows[1:]):
        for k in range(4):
            bm.faces.new((a[k], b[k], b[(k + 1) % 4], a[(k + 1) % 4]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    return finish(bm)


def loft(sections, seg=SEG):
    """Solid through superellipse sections (centre, u axis, v axis, half width, half height, exponent)."""
    bm = bmesh.new()
    rings = []
    for c, u, v, a, b, n in sections:
        row = []
        for i in range(seg):
            t = 2 * math.pi * i / seg
            x, y = (math.copysign(abs(f) ** (2 / n), f) for f in (math.cos(t), math.sin(t)))
            row.append(bm.verts.new(Vector(c) + Vector(u) * a * x + Vector(v) * b * y))
        rings.append(row)
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    return finish(bm)


def ball(center, r):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=r)
    bmesh.ops.translate(bm, verts=bm.verts, vec=center)
    return finish(bm)


def finish(bm, m=None):
    if m is not None:
        bm.transform(m)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def on_cylinder(r, phi, z):
    """Point on a vertical cylinder; phi = 0 faces the front (-Y) and grows toward +X."""
    return Vector((r * math.sin(phi), -r * math.cos(phi), z))


def patch(r, phi0, phi1, z0, z1):
    """Printed mark: a thin open surface that follows a vertical cylinder."""
    bm = bmesh.new()
    n = max(1, math.ceil((phi1 - phi0) / math.radians(4)))
    cols = [[bm.verts.new(on_cylinder(r, phi0 + (phi1 - phi0) * i / n, z)) for z in (z0, z1)] for i in range(n + 1)]
    for a, b in zip(cols, cols[1:]):
        bm.faces.new((a[0], b[0], b[1], a[1]))
    return bm


def glyphs(body, size):
    """Flat text mesh in the XY plane, centred on the origin."""
    cu = bpy.data.curves.new("text", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u = body, size, "CENTER", "CENTER", 3
    ob = bpy.data.objects.new("text", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    return bm


def text(body, r, phi, z, size):
    """Printed text wrapped on a vertical cylinder, centred on (phi, z)."""
    bm = glyphs(body, size)
    for v in bm.verts:
        v.co = on_cylinder(r, phi + v.co.x / r, z + v.co.y)
    bm.normal_update()
    for f in bm.faces:
        if f.normal.dot(Vector((f.calc_center_median().x, f.calc_center_median().y, 0))) < 0:
            f.normal_flip()
    return bm


def front_text(body, center, size, depth=lambda x: 0.0):
    """Printed text facing the front (-Y); depth(x) lets it follow a curved face."""
    bm = glyphs(body, size)
    for v in bm.verts:
        v.co = Vector((center[0] + v.co.x, center[1] + depth(v.co.x), center[2] + v.co.y))
    bm.normal_update()
    for f in bm.faces:
        if f.normal.y > 0:
            f.normal_flip()
    return bm


def cut(bm, cutter):
    """Boolean difference of two closed parts."""
    obs = []
    for part in (bm, cutter):
        me = bpy.data.meshes.new("cut")
        part.to_mesh(me)
        part.free()
        ob = bpy.data.objects.new("cut", me)
        bpy.context.scene.collection.objects.link(ob)
        obs.append(ob)
    mod = obs[0].modifiers.new("cut", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "EXACT", obs[1]
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(obs[0].evaluated_get(bpy.context.evaluated_depsgraph_get()))
    out = bmesh.new()
    out.from_mesh(me)
    for ob in obs:
        bpy.data.objects.remove(ob)
    return out


def bezier(p0, p1, p2, p3, n=18):
    pts = []
    for i in range(n + 1):
        t = i / n
        w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
        pts.append(tuple(sum(w[k] * p[a] for k, p in enumerate((p0, p1, p2, p3))) for a in range(2)))
    return pts


# ------------------------------------------------------------------------------------------ shared parts
def bottle_profile():
    """Closed (r, z) profile of the one-litre glass bottle: 101 mm across, rim at 225 mm."""
    outer = [(0, 0.0020), (0.0400, 0.0020), (0.0440, 0.0), (0.0480, 0.0012), (0.0500, 0.0040), (0.0505, 0.0075)]
    outer += bezier((0.0505, 0.1480), (0.0505, 0.1780), (0.0215, 0.1720), (0.0205, 0.1985))
    outer += [(0.0236, 0.1995), (0.0240, 0.2005), (0.0236, 0.2015), (0.0205, 0.2025), (0.0205, 0.2240), (0.0198, 0.2250)]
    inner = [(0.0165, 0.2250), (0.0158, 0.2240)]
    inner += bezier((0.0158, 0.1985), (0.0170, 0.1690), (0.0475, 0.1750), (0.0475, 0.1470))
    inner += [(0.0475, 0.0110), (0.0455, 0.0070), (0.0420, 0.0060), (0, 0.0060)]
    return outer + inner


# ------------------------------------------------------------------------------------------ collision shapes
def ring(r, t, z0, z1, n=12):
    """Wall of a hollow cylinder (outer radius r, thickness t) as n boxes."""
    out = []
    w = 2 * r * math.tan(math.pi / n)
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        rm = r - t / 2
        out.append(("box", (rm * math.cos(a), rm * math.sin(a), (z0 + z1) / 2), (0, 0, a), (t, w * (rm / r), z1 - z0)))
    return out


def cone_ring(r0, z0, r1, z1, t, n=12):
    """Sloped shoulder between two radii as n tilted boxes."""
    out = []
    length = math.hypot(r1 - r0, z1 - z0)
    tilt = math.atan2(r1 - r0, z1 - z0)
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        rm = (r0 + r1) / 2 - t / 2
        out.append(("box", (rm * math.cos(a), rm * math.sin(a), (z0 + z1) / 2), (0, tilt, a),
                    (t, 2 * rm * math.tan(math.pi / n), length)))
    return out


def cyl(c, r, length, rpy=(0, 0, 0)):
    return ("cylinder", c, rpy, (r, length))

# ------------------------------------------------------------------------------------------ mass
def inertia(plist):
    """Mass, centre of mass and inertia about it, integrated over the closed parts."""
    mass, first, second = 0.0, Vector((0, 0, 0)), [[0.0] * 3 for _ in range(3)]
    for mat, bm, has_mass in plist:
        if not has_mass:
            continue
        rho = DENSITY[mat]
        v, f1, f2 = 0.0, Vector((0, 0, 0)), [[0.0] * 3 for _ in range(3)]
        for a, b, c in ((l.vert.co for l in tri) for tri in bm.calc_loop_triangles()):
            d = a.dot(b.cross(c))
            s = a + b + c
            v += d / 6
            f1 += d / 24 * s
            for i in range(3):
                for j in range(3):
                    f2[i][j] += d / 120 * (a[i] * a[j] + b[i] * b[j] + c[i] * c[j] + s[i] * s[j])
        sign = 1 if v > 0 else -1
        mass += sign * rho * v
        first += sign * rho * f1
        for i in range(3):
            for j in range(3):
                second[i][j] += sign * rho * f2[i][j]
    com = first / mass
    for i in range(3):
        for j in range(3):
            second[i][j] -= mass * com[i] * com[j]
    tr = sum(second[i][i] for i in range(3))
    return mass, com, [[(tr if i == j else 0) - second[i][j] for j in range(3)] for i in range(3)]


# ------------------------------------------------------------------------------------------ urdf
def num(v):
    return f"{0.0 if abs(v) < 1e-12 else v:.6g}"


def vec(v):
    return " ".join(num(x) for x in v)

def urdf(model, masses):
    out = ['<?xml version="1.0"?>', f'<robot name="{model.slug}">']
    for link, (m, com, inr) in masses.items():
        out.append(f'  <link name="{model.slug}_{link}">')
        out.append(f'    <inertial><origin xyz="{vec(com)}" rpy="0 0 0"/><mass value="{num(m)}"/><inertia ixx="{num(inr[0][0])}" '
                   f'ixy="{num(inr[0][1])}" ixz="{num(inr[0][2])}" iyy="{num(inr[1][1])}" iyz="{num(inr[1][2])}" izz="{num(inr[2][2])}"/></inertial>')
        out.append(f'    <visual><origin xyz="0 0 0" rpy="0 0 0"/><geometry><mesh filename="assets/{model.slug}_{link}.glb"/></geometry></visual>')
        for kind, c, rpy, dims in model.collisions[link]:
            geo = f'<box size="{vec(dims)}"/>' if kind == "box" else f'<cylinder radius="{num(dims[0])}" length="{num(dims[1])}"/>'
            out.append(f'    <collision><origin xyz="{vec(c)}" rpy="{vec(rpy)}"/><geometry>{geo}</geometry></collision>')
        out.append("  </link>")
    for link, (parent, kind, xyz, axis, lo, hi, _) in model.joints.items():
        bounds = "" if kind == "continuous" else f'lower="{num(lo)}" upper="{num(hi)}" '
        out += [f'  <joint name="{model.slug}_{link}_joint" type="{kind}">',
                f'    <parent link="{model.slug}_{parent}"/><child link="{model.slug}_{link}"/>',
                f'    <origin xyz="{vec(xyz)}" rpy="0 0 0"/><axis xyz="{vec(axis)}"/>',
                f'    <limit {bounds}effort="20" velocity="1"/>', "  </joint>"]
    for name, parent, xyz, rpy, _ in model.frames:
        # a negligible inertial keeps loaders from assigning a default 1 kg to frame links
        out.append(f'  <link name="{model.slug}_{name}"><inertial><origin xyz="0 0 0" rpy="0 0 0"/><mass value="1e-06"/>'
                   '<inertia ixx="1e-12" ixy="0" ixz="0" iyy="1e-12" iyz="0" izz="1e-12"/></inertial></link>')
        out.append(f'  <joint name="{model.slug}_{name}_fixed" type="fixed"><parent link="{model.slug}_{parent}"/><child link="{model.slug}_{name}"/>'
                   f'<origin xyz="{vec(xyz)}" rpy="{vec(rpy)}"/></joint>')
    return "\n".join(out + ["</robot>"]) + "\n"

# ------------------------------------------------------------------------------------------ scene
def link_mesh(name, plist):
    mats = []
    joined = bmesh.new()
    for mat, bm, _ in plist:
        if mat not in mats:
            mats.append(mat)
        for f in bm.faces:
            f.material_index = mats.index(mat)
            f.smooth = True
        tmp = bpy.data.meshes.new("tmp")
        bm.to_mesh(tmp)
        joined.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    me = bpy.data.meshes.new(name)
    joined.to_mesh(me)
    joined.free()
    for m in mats:
        me.materials.append(material(m))
    me.set_sharp_from_angle(angle=math.radians(32))
    return me


def set_pose(model, objs, values):
    for link, (_, kind, xyz, axis, *_rest) in model.joints.items():
        ob, q = objs[link], values.get(link, 0.0)
        if kind == "prismatic":
            ob.location = Vector(xyz) + Vector(axis) * q
        else:
            ob.rotation_euler = Vector(axis) * q
    bpy.context.view_layer.update()


def inspection(model):
    return {link: j[6] for link, j in model.joints.items()}


def build_scene(model):
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    masses = {link: inertia(p) for link, p in model.parts.items()}
    objs = {}
    for link, plist in model.parts.items():
        ob = bpy.data.objects.new(f"{model.slug}_{link}", link_mesh(f"{model.slug}_{link}", plist))
        scene.collection.objects.link(ob)
        objs[link] = ob
    for link, j in model.joints.items():
        objs[link].parent = objs[j[0]]
        objs[link].location = j[2]
    for name, parent, xyz, rpy, purpose in model.frames:
        e = bpy.data.objects.new(f"{model.slug}_{name}", None)
        e.empty_display_type, e.empty_display_size = "ARROWS", 0.015
        e.parent, e.location, e.rotation_euler = objs[parent], xyz, rpy
        e["purpose"] = purpose
        scene.collection.objects.link(e)
    scene.frame_start, scene.frame_end = 1, 120
    for frame, pose in ((1, {}), (60, inspection(model)), (120, {})):
        set_pose(model, objs, pose)
        for link in model.joints:
            objs[link].keyframe_insert("location", frame=frame)
            objs[link].keyframe_insert("rotation_euler", frame=frame)
    scene.frame_set(1)
    return objs, masses


def export_glbs(objs, folder):
    (folder / "assets").mkdir(parents=True, exist_ok=True)
    glass_for_export(True)
    tris = {}
    for link, ob in objs.items():
        tmp = bpy.data.objects.new("export", ob.data)
        bpy.context.scene.collection.objects.link(tmp)
        bpy.ops.object.select_all(action="DESELECT")
        tmp.select_set(True)
        bpy.context.view_layer.objects.active = tmp
        bpy.ops.export_scene.gltf(filepath=str(folder / "assets" / f"{ob.data.name}.glb"), export_format="GLB", use_selection=True,
                                  export_yup=False, export_apply=True, export_animations=False, export_extras=False)
        tris[link] = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        bpy.data.objects.remove(tmp)
    glass_for_export(False)
    return tris


# ------------------------------------------------------------------------------------------ checks
def check_clearance(model, objs):
    """No two links may intersect anywhere along the joint ranges, except at designed contacts."""
    problems = set()
    for pose in model.sweeps:
        set_pose(model, objs, pose)
        trees = {}
        for link, ob in objs.items():
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            bm.transform(ob.matrix_world)
            trees[link] = BVHTree.FromBMesh(bm)
            bm.free()
        names = list(trees)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if frozenset((a, b)) not in model.contacts and trees[a].overlap(trees[b]):
                    problems.add((a, b, json.dumps({k: round(v, 3) for k, v in pose.items()})))
    set_pose(model, objs, {})
    return len(model.sweeps), sorted(problems)


def world_points(objs):
    return [ob.matrix_world @ v.co for ob in objs.values() for v in ob.data.vertices]


# ------------------------------------------------------------------------------------------ render
def track_to(ob, target):
    ob.rotation_euler = (target - ob.location).to_track_quat("-Z", "Y").to_euler()


def studio(points):
    """Same studio as the other catalogue renders: three soft boxes, ivory ground, orthographic camera."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
        except TypeError:
            continue
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            break
    scene.cycles.samples = 256
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 24
    scene.cycles.transmission_bounces = 24
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.quality = 90
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.75                # ground renders close to the catalogue backdrop #e4e3e0
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.8, 0.8, 0.8, 1)
    bg.inputs["Strength"].default_value = 0.3
    lo = Vector([min(p[i] for p in points) for i in range(3)])
    hi = Vector([max(p[i] for p in points) for i in range(3)])
    center, span = (lo + hi) / 2, max(hi - lo)
    bpy.ops.mesh.primitive_plane_add(size=200 * span, location=(center.x, center.y, min(0.0, lo.z) - 0.0002))
    ground = bpy.context.object
    gm = bpy.data.materials.new("Warm ivory background")
    gm.use_nodes = True
    sh = gm.node_tree.nodes.get("Principled BSDF")
    sh.inputs["Base Color"].default_value = (0.86, 0.85, 0.82, 1)
    sh.inputs["Roughness"].default_value = 0.8
    ground.data.materials.append(gm)
    for off, energy, size in (((-2.8, -3.7, 5), 400, 4), ((3, -0.5, 2.8), 160, 3), ((0, 3, 4), 200, 3)):
        data = bpy.data.lights.new("Softbox", "AREA")
        light = bpy.data.objects.new("Softbox", data)
        scene.collection.objects.link(light)
        light.location = center + Vector(off) * span
        data.energy, data.shape, data.size = 0.55 * energy * span * span, "DISK", size * span
        track_to(light, center)
    data = bpy.data.cameras.new("Catalogue camera")
    cam = bpy.data.objects.new("Catalogue camera", data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    data.type = "ORTHO"
    direction = Vector((1.25, -2.1, 1.25)).normalized()
    cam.location = center + direction
    track_to(cam, center)
    rot = cam.rotation_euler.to_matrix()
    right, up = rot.col[0], rot.col[1]
    hz, vt = [p.dot(right) for p in points], [p.dot(up) for p in points]
    cam.location = (center + right * ((min(hz) + max(hz)) / 2 - center.dot(right))
                    + up * ((min(vt) + max(vt)) / 2 - center.dot(up)) + direction * span * 5)
    data.ortho_scale = max(max(hz) - min(hz), (max(vt) - min(vt)) * WIDTH / HEIGHT) * 1.14
    data.clip_start, data.clip_end = span * 0.001, span * 300

def run(model):
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    folder = Path(args[args.index("--out") + 1]) if "--out" in args else ROOT / "objects" / "laboratory" / model.slug
    folder.mkdir(parents=True, exist_ok=True)
    objs, masses = build_scene(model)
    poses, problems = check_clearance(model, objs)
    print(f"CLEARANCE {poses} poses, {len(problems)} intersections", *problems, sep="\n  ")
    rest = world_points(objs)
    size = [round(max(p[i] for p in rest) - min(p[i] for p in rest), 4) for i in range(3)]
    bpy.context.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "model.blend"), compress=True)
    (folder / "model.blend1").unlink(missing_ok=True)
    tris = export_glbs(objs, folder)
    (folder / "model.urdf").write_text(urdf(model, masses), encoding="utf-8")
    joints = [dict(name=f"{model.slug}_{k}_joint", type=j[1], lower=j[4], upper=j[5], inspect=j[6]) for k, j in model.joints.items()]
    frames = [dict(name=f"{model.slug}_{n}", link=f"{model.slug}_{p}", purpose=u) for n, p, _, _, u in model.frames]
    print("ENTRY " + json.dumps(dict(size=size, joints=joints, frames=frames, triangles=tris,
                                     mass={k: round(m[0], 4) for k, m in masses.items()})))
    if "--no-render" in args:
        return
    for ob in objs.values():
        ob.animation_data_clear()
    set_pose(model, objs, inspection(model))
    studio(rest + world_points(objs))
    (folder / "renders").mkdir(exist_ok=True)
    for name, pose in (("rest", {}), ("open", inspection(model))):
        set_pose(model, objs, pose)
        bpy.context.scene.render.filepath = str(folder / "renders" / f"{name}.webp")
        bpy.ops.render.render(write_still=True)
