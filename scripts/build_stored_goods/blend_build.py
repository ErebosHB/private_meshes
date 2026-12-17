"""Build model.blend, assets/*.glb and the two renders for a stored-goods carton (run with the bpy module).

  python blend_build.py <id> [--no-render]
Needs out/<id>/contents.json (settled poses) and out/<id>/pour.json (mid-pour snapshot).
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy  # noqa: F401  (bmesh is only importable after bpy)
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from specs import BY_ID, PIECES, build_carton  # noqa: E402

WIDTH, HEIGHT = 1200, 960

# shared palette: off-white board, muted salmon accent, dark grey, plus food tones for contents
PALETTE = {
    "board": dict(color=(0.62, 0.60, 0.56), rough=0.75),
    "accent": dict(color=(0.74, 0.37, 0.26), rough=0.6),
    "dark": dict(color=(0.13, 0.14, 0.14), rough=0.6),
    "film": dict(color=(0.95, 0.95, 0.95), rough=0.04, transmission=1.0, ior=1.45),
    "cereal": dict(color=(0.58, 0.33, 0.11), rough=0.7),
    "pasta": dict(color=(0.80, 0.58, 0.24), rough=0.55),
    "sugar": dict(color=(0.74, 0.74, 0.72), rough=0.9),
}


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    d = PALETTE[name]
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*d["color"], 1)
    m.use_nodes = True
    sh = m.node_tree.nodes.get("Principled BSDF")
    sh.inputs["Base Color"].default_value = (*d["color"], 1)
    sh.inputs["Roughness"].default_value = d["rough"]
    if d.get("transmission"):
        sh.inputs["Transmission Weight"].default_value = d["transmission"]
        sh.inputs["IOR"].default_value = d["ior"]
    return m


def boxes_mesh(name, boxes, mats):
    bm = bmesh.new()
    for c, s, mat in boxes:
        r = bmesh.ops.create_cube(bm, size=1.0)
        for v in r["verts"]:
            v.co = Vector((v.co.x * s[0] + c[0], v.co.y * s[1] + c[1], v.co.z * s[2] + c[2]))
        idx = mats.index(mat)
        for fc in {f for v in r["verts"] for f in v.link_faces}:
            fc.material_index = idx
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(material(m))
    return me


# ------------------------------------------------------------------------------------------ pieces
def pillow_mesh(name, size):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=size[2] * 0.42, segments=3, affect="EDGES", profile=0.6)
    # pinch the two crimped ends slightly, like a filled pillow
    for v in bm.verts:
        k = abs(v.co.x) / (size[0] / 2)
        v.co.z *= 1.0 - 0.45 * k ** 3
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def penne_mesh(name, r, L):
    """Ridged tube with both ends cut on the bias (centred, axis Z)."""
    seg, ri = 24, r * 0.74
    cut = math.tan(math.radians(38))
    bm = bmesh.new()
    rings = []
    for end in (-1, 1):
        for rad, ridge in ((r, 0.05), (ri, 0.0)):
            ring = []
            for i in range(seg):
                a = 2 * math.pi * i / seg
                rr = rad * (1 + ridge * (1 if i % 2 else -1))
                x, y = rr * math.cos(a), rr * math.sin(a)
                z = end * (L / 2 - r * cut) + x * cut
                ring.append(bm.verts.new((x, y, z)))
            rings.append(ring)
    o0, i0, o1, i1 = rings
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((o0[i], o0[j], o1[j], o1[i]))           # outside
        bm.faces.new((i0[j], i0[i], i1[i], i1[j]))           # inside
        bm.faces.new((o0[j], o0[i], i0[i], i0[j]))           # bottom cut
        bm.faces.new((o1[i], o1[j], i1[j], i1[i]))           # top cut
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


def nest_mesh(name, r, h, seed=7):
    """Loose coil of round egg noodles filling a disc of radius r and height h."""
    rng = random.Random(seed)
    meshes = []
    for k in range(10):
        cu = bpy.data.curves.new(f"{name}_strand{k}", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = 0.0009
        cu.bevel_resolution = 1
        cu.resolution_u = 1
        sp = cu.splines.new("POLY")
        n = 78
        sp.points.add(n - 1)
        R0 = rng.uniform(0.35, 0.8) * r
        A = rng.uniform(0.12, 0.3) * r
        nf, mf = rng.choice([3, 4, 5, 7]), rng.choice([2, 3, 5])
        ph1, ph2, ph3 = (rng.uniform(0, 6.28) for _ in range(3))
        turns = rng.uniform(1.8, 2.6)
        z0 = rng.uniform(-0.25, 0.25) * h
        for i in range(n):
            u = i / (n - 1)
            phi = ph3 + 2 * math.pi * turns * u
            rad = min(R0 + A * math.sin(nf * phi + ph1), r - 0.0012)
            z = z0 + (0.5 * h - 0.0015 - abs(z0)) * math.sin(mf * phi + ph2)
            sp.points[i].co = (rad * math.cos(phi), rad * math.sin(phi), z, 1)
        ob = bpy.data.objects.new(cu.name, cu)
        bpy.context.scene.collection.objects.link(ob)
        meshes.append(ob)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in meshes:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    me = ob.data
    me.name = name
    bpy.data.objects.remove(ob)
    for p in me.polygons:
        p.use_smooth = True
    return me


def cube_mesh(name, size):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.0009, segments=2, affect="EDGES")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def piece_mesh(spec):
    p = PIECES[spec["piece"]]
    name = f'{spec["slug"]}_piece'
    kind, *dims = p["col"]
    if p["kind"] == "pillow":
        me = pillow_mesh(name, dims[0])
    elif p["kind"] == "penne":
        me = penne_mesh(name, dims[0], dims[1])
    elif p["kind"] == "nest":
        me = nest_mesh(name, dims[0], dims[1])
    else:
        me = cube_mesh(name, dims[0])
    me.materials.clear()
    me.materials.append(material(p["mat"]))
    return me


# ------------------------------------------------------------------------------------------ scene
def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"


def build(spec, contents):
    clear()
    scene = bpy.context.scene
    links, frames, _ = build_carton(spec)
    objs = {}
    joints = {}
    for link in links:
        mats = []
        for *_, m in link.vis:
            if m not in mats:
                mats.append(m)
        me = boxes_mesh(link.name, link.vis, mats)
        ob = bpy.data.objects.new(link.name, me)
        scene.collection.objects.link(ob)
        if link.parent:
            ob.parent = objs[link.parent]
            ob.location = link.joint["xyz"]
            ob.rotation_mode = "XYZ"
            joints[link.name] = (ob, link.joint)
        objs[link.name] = ob
    for name, parent, xyz, purpose in frames:
        e = bpy.data.objects.new(name, None)
        e.empty_display_type = "ARROWS"
        e.empty_display_size = 0.02
        e.parent = objs[parent]
        e.location = xyz
        e["purpose"] = purpose
        scene.collection.objects.link(e)
    # contents: one shared mesh, one object per loose piece
    pme = piece_mesh(spec)
    col = bpy.data.collections.new(f'{spec["slug"]}_contents')
    scene.collection.children.link(col)
    pieces = []
    for i, q in enumerate(contents["poses"]):
        ob = bpy.data.objects.new(f'{spec["slug"]}_piece_{i:03d}', pme)
        ob.rotation_mode = "QUATERNION"
        ob.location = q[:3]
        ob.rotation_quaternion = Quaternion((q[6], q[3], q[4], q[5]))
        col.objects.link(ob)
        pieces.append(ob)
    # timeline: closed at 1, inspection pose at 60, closed at 120
    scene.frame_start, scene.frame_end = 1, 120
    for ob, j in joints.values():
        ax = [abs(v) for v in j["axis"]].index(1)
        sgn = j["axis"][ax]
        for fr, q in ((1, 0.0), (60, j["inspect"]), (120, 0.0)):
            ob.rotation_euler[ax] = sgn * q
            ob.keyframe_insert("rotation_euler", index=ax, frame=fr)
        act = ob.animation_data.action
        for fc in getattr(act, "fcurves", []) or []:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
        try:
            for layer in act.layers:
                for strip in layer.strips:
                    for cb in strip.channelbags:
                        for fc in cb.fcurves:
                            for kp in fc.keyframe_points:
                                kp.interpolation = "LINEAR"
        except AttributeError:
            pass
    scene.frame_set(1)
    return objs, joints, pieces, pme


def export_glbs(spec, objs, pme, folder):
    assets = folder / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    items = [(name, ob.data) for name, ob in objs.items()] + [(pme.name, pme)]
    tris = {}
    for name, me in items:
        tmp = bpy.data.objects.new(name + "_export", me)
        scene.collection.objects.link(tmp)
        bpy.ops.object.select_all(action="DESELECT")
        tmp.select_set(True)
        bpy.context.view_layer.objects.active = tmp
        bpy.ops.export_scene.gltf(filepath=str(assets / f"{name}.glb"), export_format="GLB", use_selection=True,
                                  export_yup=False, export_apply=True, export_animations=False,
                                  export_extras=False, export_cameras=False, export_lights=False)
        tris[name] = sum(len(p.vertices) - 2 for p in me.polygons)
        bpy.data.objects.remove(tmp)
    return tris


# ------------------------------------------------------------------------------------------ render
def track_to(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def world_points(objs, pieces):
    pts = []
    for ob in list(objs.values()):
        pts += [ob.matrix_world @ v.co for v in ob.data.vertices]
    for ob in pieces:
        # piece bounding-box corners are enough for framing
        pts += [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return pts


def set_rest(spec, objs, joints, pieces, contents):
    objs[f'{spec["slug"]}_body'].matrix_world = Matrix.Identity(4)
    for ob, j in joints.values():
        ax = [abs(v) for v in j["axis"]].index(1)
        ob.rotation_euler = (0, 0, 0)
    for ob, q in zip(pieces, contents["poses"]):
        ob.location = q[:3]
        ob.rotation_quaternion = Quaternion((q[6], q[3], q[4], q[5]))
    bpy.context.view_layer.update()


def pour_turn(spec):
    """Forward pours are turned a quarter about Z for the render so the stream faces the camera."""
    _, _, pour = build_carton(spec)
    return Matrix.Rotation(math.pi / 2, 4, "Z") if tuple(pour["axis"]) == (1, 0, 0) else Matrix.Identity(4)


def set_pour(spec, objs, joints, pieces, snap):
    c = snap["carton"]
    turn = pour_turn(spec)
    body = objs[f'{spec["slug"]}_body']
    body.matrix_world = turn @ Matrix.Translation(c[:3]) @ Quaternion((c[6], c[3], c[4], c[5])).to_matrix().to_4x4()
    for name, (ob, j) in joints.items():
        ax = [abs(v) for v in j["axis"]].index(1)
        e = [0, 0, 0]
        e[ax] = j["axis"][ax] * snap["joints"][name + "_joint"]
        ob.rotation_euler = e
    for ob, q in zip(pieces, snap["pieces"]):
        ob.matrix_world = turn @ Matrix.Translation(q[:3]) @ Quaternion((q[6], q[3], q[4], q[5])).to_matrix().to_4x4()
    bpy.context.view_layer.update()


def studio(points):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            if any(d.type == kind for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == kind
                scene.cycles.device = "GPU"
                break
        except TypeError:
            continue
    scene.cycles.samples = 128
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.quality = 90
    scene.view_settings.view_transform = "AgX"
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.8, 0.8, 0.8, 1)
    bg.inputs["Strength"].default_value = 0.3

    lo = Vector([min(p[i] for p in points) for i in range(3)])
    hi = Vector([max(p[i] for p in points) for i in range(3)])
    center = (lo + hi) / 2
    span = max(hi - lo)
    bpy.ops.mesh.primitive_plane_add(size=200 * span, location=(center.x, center.y, -0.0002))
    ground = bpy.context.object
    ground.name = "Studio ground"
    gm = bpy.data.materials.new("Warm ivory background")
    gm.use_nodes = True
    gm.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.86, 0.85, 0.82, 1)
    gm.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value = 0.8
    ground.data.materials.append(gm)
    for name, off, energy, size in (("Large softbox", (-2.8, -3.7, 5), 400, 4), ("Fill softbox", (3, -0.5, 2.8), 160, 3),
                                    ("Top softbox", (0, 3, 4), 200, 3)):
        data = bpy.data.lights.new(name, "AREA")
        light = bpy.data.objects.new(name, data)
        scene.collection.objects.link(light)
        light.location = center + Vector(off) * span
        data.energy = 0.55 * energy * span * span
        data.shape = "DISK"
        data.size = size * span
        track_to(light, center)
    data = bpy.data.cameras.new("Catalogue camera")
    cam = bpy.data.objects.new("Catalogue camera", data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    data.type = "ORTHO"
    direction = Vector((1.25, -2.1, 1.25)).normalized()
    cam.location = center + direction * span * 5
    track_to(cam, center)
    rot = cam.rotation_euler.to_matrix()
    right, up = rot.col[0], rot.col[1]
    hz = [p.dot(right) for p in points]
    vt = [p.dot(up) for p in points]
    pc = center + right * ((min(hz) + max(hz)) / 2 - center.dot(right)) + up * ((min(vt) + max(vt)) / 2 - center.dot(up))
    cam.location = pc + direction * span * 5
    data.ortho_scale = max(max(hz) - min(hz), (max(vt) - min(vt)) * WIDTH / HEIGHT) * 1.18
    data.clip_start = span * 0.001
    data.clip_end = span * 300
    return [ground, cam]


def main():
    sid = sys.argv[1]
    render = "--no-render" not in sys.argv
    spec = BY_ID[sid]
    d = HERE / "out" / sid
    folder = d / f'{sid}-{spec["slug"]}'
    folder.mkdir(parents=True, exist_ok=True)
    contents = json.loads((d / "contents.json").read_text())
    pour = json.loads((d / "pour.json").read_text()) if (d / "pour.json").exists() else None
    objs, joints, pieces, pme = build(spec, contents)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "model.blend"), compress=True)
    (folder / "model.blend1").unlink(missing_ok=True)
    tris = export_glbs(spec, objs, pme, folder)
    print("TRIS", json.dumps(tris), "piece objects", len(pieces))
    if not render or not pour:
        return
    snap = pour["snapshot"]
    # framing: carton at rest + carton and pieces mid-pour (drop the 8% of pieces furthest from the heap)
    set_rest(spec, objs, joints, pieces, contents)
    pts = world_points(objs, [])
    set_pour(spec, objs, joints, pieces, snap)
    pts += world_points(objs, [])
    locs = [ob.matrix_world.translation.copy() for ob in pieces]
    mid = sum(locs, Vector()) / len(locs)
    keep = sorted(pieces, key=lambda ob: (ob.location - mid).length)[: max(1, int(len(pieces) * 0.92))]
    pts += world_points({}, keep)
    studio(pts)
    (folder / "renders").mkdir(exist_ok=True)
    set_rest(spec, objs, joints, pieces, contents)
    bpy.context.scene.render.filepath = str(folder / "renders" / "rest.webp")
    bpy.ops.render.render(write_still=True)
    set_pour(spec, objs, joints, pieces, snap)
    bpy.context.scene.render.filepath = str(folder / "renders" / "open.webp")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
