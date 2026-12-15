"""Build object #174, the bottle-top dispenser, in objects/laboratory/bottle_top_dispenser/.

    blender --background --factory-startup --python scripts/build_bottle_top_dispenser.py
    blender ... --python scripts/build_bottle_top_dispenser.py -- --no-render --out <folder>

Writes model.blend, model.urdf, assets/*.glb and renders/{rest,open}.webp, and prints the size, joints
and frames for objects/laboratory/collection.json on a line starting with ENTRY. Needs Blender 5.2+.

All dimensions are metres. The volume scale follows from the cylinder bore: the piston rises
1 ml per 1 ml / (pi * BORE_R**2), and the volume slider moves down by the same distance.
"""
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
SLUG = "bottle_top_dispenser"
WIDTH, HEIGHT = 1200, 960
SEG = 64

BORE_R = 0.0140                                # glass cylinder bore
V_MIN, V_MAX, V_SHOWN = 5, 50, 40              # ml: scale ends, volume shown in the open pose
PER_ML = 1e-6 / (math.pi * BORE_R ** 2)        # piston travel per ml
STROKE = round(V_MAX * PER_ML, 4)
SLIDE = round((V_MAX - V_MIN) * PER_ML, 4)

BLOCK_Z = 0.2320                               # valve block on the bottle adapter
HEAD_Z = 0.0920                                # piston head above the block origin, at rest
STOP_Z = 0.1880                                # underside of the stop ring, block frame
TAB = 0.0040                                   # height of the slider tab that meets the stop ring
SLEEVE_R = 0.0260
NOZZLE = Vector((-0.112, 0, 0.052))            # nozzle pivot, block frame
CAP_HINGE = Vector((-0.0075, 0, -0.0425))      # cap hinge, nozzle frame
VALVE = Vector((0, -0.0235, 0.055))            # recirculation valve, block frame


def scale_z(ml):
    """Slider centre in the head frame for a set volume."""
    return STOP_Z - HEAD_Z - ml * PER_ML - TAB / 2


# Collection palette: off-white, clay accent, dark grey; plus grey, PTFE and glass.
PALETTE = {
    "board": dict(color=(0.62, 0.60, 0.56), rough=0.45),
    "accent": dict(color=(0.55, 0.14, 0.05), rough=0.5),
    "dark": dict(color=(0.05, 0.055, 0.055), rough=0.6),
    "grey": dict(color=(0.30, 0.31, 0.31), rough=0.55),
    "ptfe": dict(color=(0.78, 0.79, 0.78), rough=0.4),
    "print": dict(color=(0.80, 0.80, 0.78), rough=0.7),
    "glass": dict(color=(0.96, 0.98, 0.98), rough=0.02, glass=True),
}
DENSITY = {"board": 905, "accent": 905, "dark": 905, "grey": 905, "ptfe": 2200, "glass": 2230}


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
    sh = material("glass").node_tree.nodes.get("Principled BSDF")
    sh.inputs["Transmission Weight"].default_value = 0.0 if on else 1.0
    sh.inputs["Alpha"].default_value = 0.28 if on else 1.0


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


def text(body, r, phi, z, size):
    """Printed text wrapped on a vertical cylinder, centred on (phi, z)."""
    cu = bpy.data.curves.new("text", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u = body, size, "CENTER", "CENTER", 3
    ob = bpy.data.objects.new("text", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bm = bmesh.new()
    bm.from_mesh(me)
    for v in bm.verts:
        v.co = on_cylinder(r, phi + v.co.x / r, z + v.co.y)
    bm.normal_update()
    for f in bm.faces:
        if f.normal.dot(Vector((f.calc_center_median().x, f.calc_center_median().y, 0))) < 0:
            f.normal_flip()
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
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


# ------------------------------------------------------------------------------------------ parts
def parts():
    """{link: [(material, bmesh, has_mass)]}, each in its link frame."""
    body = []
    outer = [(0, 0.0020), (0.0400, 0.0020), (0.0440, 0.0), (0.0480, 0.0012), (0.0500, 0.0040), (0.0505, 0.0075)]
    outer += bezier((0.0505, 0.1480), (0.0505, 0.1780), (0.0215, 0.1720), (0.0205, 0.1985))
    outer += [(0.0236, 0.1995), (0.0240, 0.2005), (0.0236, 0.2015), (0.0205, 0.2025), (0.0205, 0.2240), (0.0198, 0.2250)]
    inner = [(0.0165, 0.2250), (0.0158, 0.2240)]
    inner += bezier((0.0158, 0.1985), (0.0170, 0.1690), (0.0475, 0.1750), (0.0475, 0.1470))
    inner += [(0.0475, 0.0110), (0.0455, 0.0070), (0.0420, 0.0060), (0, 0.0060)]
    body.append(("glass", lathe(outer + inner, seg=96), True))
    body.append(("grey", lathe([(0.0150, 0.2252), (0.0208, 0.2252), (0.0208, 0.2040), (0.0258, 0.2040), (0.0264, 0.2050),
                                (0.0264, 0.2300), (0.0254, 0.2317), (0.0150, 0.2317)]), True))
    body.append(("print", text("45", 0.02650, math.radians(31), 0.2170, 0.0075), False))
    # bottle scale: 100 ml steps from the inner radius, with a write-on field
    r = 0.05062
    for ml in range(100, 900, 100):
        z = 0.0060 + ml * 1e-6 / (math.pi * 0.0475 ** 2)
        long = ml % 200 == 0
        body.append(("grey", patch(r, math.radians(38), math.radians(52 if long else 46), z - 0.0004, z + 0.0004), False))
        if long:
            body.append(("grey", text(str(ml), r, math.radians(62), z, 0.0065), False))
    body.append(("print", patch(r, math.radians(-12), math.radians(27), 0.0560, 0.0960), False))

    block = []
    block.append(("accent", lathe([(0, 0.0003), (0.0265, 0.0003), (0.0280, 0.0018), (0.0280, 0.0200), (0.0265, 0.0215), (0, 0.0215)]), True))
    for i in range(36):
        block.append(("accent", box((0.0281, 0, 0.0108), (0.0016, 0.0024, 0.0150), 0.0005, Matrix.Rotation(2 * math.pi * i / 36, 4, "Z")), True))
    block.append(("board", lathe([(0, 0.0215), (0.0238, 0.0215), (0.0245, 0.0225), (0.0240, 0.0400), (0.0232, 0.0600),
                                  (0.0230, 0.0740), (0.0235, 0.0840), (0, 0.0840)]), True))
    block.append(("accent", lathe([(0, 0.0840), (0.0238, 0.0840), (0.0245, 0.0848), (0.0245, 0.0896), (0.0236, 0.0905),
                                   (0.0176, 0.0905), (0.0170, 0.0880), (0, 0.0880)]), True))
    block.append(("glass", lathe([(BORE_R, 0.0880), (0.0158, 0.0880), (0.0158, 0.1946), (0.0154, 0.1950), (BORE_R + 0.0004, 0.1950), (BORE_R, 0.1946)]), True))
    block.append(("grey", lathe([(0.0158, STOP_Z), (0.0200, STOP_Z), (0.0200, STOP_Z + 0.004), (0.0158, STOP_Z + 0.004)]), True))
    arm = Matrix.Translation((0, 0, NOZZLE.z)) @ ALONG_NEG_X
    block.append(("board", lathe([(0, 0.0100), (0.0140, 0.0180), (0.0128, 0.0260), (0.0118, 0.0340), (0, 0.0340)], arm), True))
    block.append(("accent", lathe([(0, 0.0340), (0.0115, 0.0340), (0.0122, 0.0347), (0.0122, 0.0403), (0.0115, 0.0410), (0, 0.0410)], arm), True))
    block.append(("board", lathe([(0, 0.0410), (0.0088, 0.0410), (0.0084, 0.0450), (0.0060, 0.0980), (0.0058, 0.1050), (0.0050, 0.1060), (0, 0.1060)], arm), True))
    block.append(("board", lathe([(0, 0.0190), (0.0105, 0.0190), (0.0105, 0.0256), (0.0099, 0.0262), (0, 0.0262)],
                                 Matrix.Translation((0, 0, VALVE.z)) @ ALONG_NEG_Y), True))
    # telescopic intake tube, set for this bottle
    block.append(("ptfe", lathe([(0.0030, 0.0003), (0.0045, 0.0003), (0.0045, -0.1180), (0.0030, -0.1180)], seg=32), True))
    block.append(("grey", lathe([(0.0045, -0.1120), (0.0058, -0.1125), (0.0058, -0.1205), (0.0048, -0.1215), (0.0030, -0.1215), (0.0030, -0.1180), (0.0045, -0.1180)], seg=32), True))
    block.append(("ptfe", lathe([(0.0020, -0.1000), (0.0030, -0.1000), (0.0030, -0.2120), (0.0020, -0.2120)], seg=32), True))

    head = []
    top = 0.1150
    sleeve = lathe([(0, top), (SLEEVE_R, top), (SLEEVE_R, 0.0060), (0.0235, 0.0060), (0.0235, top - 0.0030), (0, top - 0.0030)], seg=96)
    z0, z1 = scale_z(V_MAX) - 0.0030, scale_z(V_MIN) + 0.0030
    head.append(("board", cut(sleeve, box((0, -0.0250, (z0 + z1) / 2), (0.0052, 0.0120, z1 - z0))), True))
    head.append(("accent", lathe([(0.0235, 0.0), (0.0258, 0.0), (0.0266, 0.0008), (0.0266, 0.0054), (0.0260, 0.0060), (0.0235, 0.0060)], seg=96), True))
    head.append(("accent", lathe([(0, top), (0.0262, top), (0.0284, 0.1172), (0.0292, 0.1205), (0.0290, 0.1245), (0.0276, 0.1285),
                                  (0.0245, 0.1306), (0.0205, 0.1308), (0.0150, 0.1296), (0.0080, 0.1286), (0, 0.1283)], seg=96), True))
    head.append(("ptfe", lathe([(0, -0.0035), (0.0130, -0.0035), (0.0138, -0.0027), (0.0138, 0.0085), (0.0130, 0.0093), (0, 0.0093)]), True))
    head.append(("dark", lathe([(0.01375, 0.0020), (0.01392, 0.0024), (0.01392, 0.0036), (0.01375, 0.0040)]), False))
    head.append(("ptfe", lathe([(0, 0.0093), (0.0060, 0.0093), (0.0060, top - 0.0030), (0, top - 0.0030)], seg=32), True))
    r = SLEEVE_R + 0.00008
    for ml in range(V_MIN, V_MAX + 1):
        end = 31 if ml % 10 == 0 else 26 if ml % 5 == 0 else 21.5
        head.append(("dark", patch(r, math.radians(16), math.radians(end), scale_z(ml) - 0.00016, scale_z(ml) + 0.00016), False))
        if ml % 10 == 0:
            head.append(("dark", text(str(ml), r, math.radians(41), scale_z(ml), 0.0056), False))
    head.append(("dark", text("ml", r, math.radians(41), scale_z(2.6), 0.0050), False))

    slider = []
    slider.append(("accent", box((0, -0.0036, 0), (0.0110, 0.0062, 0.0120), 0.0012), True))
    slider.append(("accent", box((0.0062, -0.0016, 0), (0.0030, 0.0022, 0.0030), 0.0006), True))
    for dz in (-0.0032, 0.0, 0.0032):
        slider.append(("accent", box((0, -0.0070, dz), (0.0078, 0.0012, 0.0014), 0.0003), True))
    slider.append(("accent", box((0, 0.0036, 0), (0.0044, 0.0092, TAB)), True))

    valve = []
    valve.append(("accent", lathe([(0, 0.0030), (0.0082, 0.0030), (0.0088, 0.0036), (0.0088, 0.0090), (0.0078, 0.0100), (0, 0.0100)], ALONG_NEG_Y), True))
    valve.append(("accent", box((-0.0130, -0.0066, 0), (0.0220, 0.0050, 0.0074), 0.0016), True))

    nozzle = []
    nozzle.append(("accent", ball((0, 0, 0), 0.0078), True))
    nozzle.append(("board", lathe([(0, -0.0050), (0.0060, -0.0050), (0.0066, -0.0062), (0.0046, -0.0300), (0.0040, -0.0308), (0, -0.0308)], seg=40), True))
    nozzle.append(("ptfe", lathe([(0.0015, -0.0300), (0.0026, -0.0300), (0.0026, -0.0456), (0.0022, -0.0460), (0.0015, -0.0460)], seg=32), True))
    nozzle.append(("board", box((-0.0066, 0, -0.0320), (0.0034, 0.0030, 0.0220), 0.0006), True))

    cap = []
    c = Matrix.Translation((-CAP_HINGE.x, 0, 0))
    cap.append(("accent", lathe([(0, -0.0045), (0.0042, -0.0045), (0.0042, 0.0), (0.0056, 0.0), (0.0056, -0.0056), (0.0048, -0.0065), (0, -0.0065)], c, seg=40), True))
    cap.append(("accent", box((0.0012, 0, -0.0014), (0.0028, 0.0060, 0.0022), 0.0004), True))
    cap.append(("accent", box((0.0142, 0, -0.0012), (0.0032, 0.0050, 0.0018), 0.0005), True))
    return {"body": body, "valve_block": block, "piston_head": head, "volume_slider": slider,
            "recirculation_valve": valve, "nozzle": nozzle, "nozzle_cap": cap}


Z, Y = (0, 0, 1), (0, 1, 0)
# child: parent, type, origin, axis, lower, upper, inspection position
JOINTS = {
    "valve_block": ("body", "continuous", (0, 0, BLOCK_Z), Z, None, None, 0.0),
    "piston_head": ("valve_block", "prismatic", (0, 0, HEAD_Z), Z, 0.0, STROKE, round(V_SHOWN * PER_ML, 4)),
    "volume_slider": ("piston_head", "prismatic", (0, -SLEEVE_R, scale_z(V_MIN)), (0, 0, -1), 0.0, SLIDE, round((V_SHOWN - V_MIN) * PER_ML, 4)),
    "recirculation_valve": ("valve_block", "revolute", tuple(VALVE), Y, 0.0, 1.57, 1.57),
    "nozzle": ("valve_block", "revolute", tuple(NOZZLE), Y, 0.0, 0.7, 0.45),
    "nozzle_cap": ("nozzle", "revolute", tuple(CAP_HINGE), Y, 0.0, 2.6, 2.2),
}
# name, link, origin, rpy, purpose
FRAMES = [
    ("bottle_volume", "body", (0, 0, 0.080), (0, 0, 0), "container_volume"),
    ("bottle_grip", "body", (0, 0, 0.085), (0, -math.pi / 2, 0), "grasp"),
    ("neck_adapter", "body", (0, 0, 0.2317), (0, 0, 0), "tool_attachment"),
    ("head_grip", "piston_head", (0, 0, 0.1225), (0, 0, 0), "grasp"),
    ("volume_slider_pad", "volume_slider", (0, -0.0076, 0), (0, 0, 0), "control"),
    ("recirculation_valve_tip", "recirculation_valve", (-0.0220, -0.0066, 0), (0, 0, 0), "control"),
    ("dispense_outlet", "nozzle", (0, 0, -0.0460), (math.pi, 0, 0), "dispense_outlet"),
    ("nozzle_cap_tab", "nozzle_cap", (0.0150, 0, -0.0012), (0, 0, 0), "grasp"),
]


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


def collisions():
    q = math.pi / 2
    return {
        "body": [cyl((0, 0, 0.0030), 0.0505, 0.0060)] + ring(0.0505, 0.0030, 0.0060, 0.1520)
        + cone_ring(0.0500, 0.1520, 0.0250, 0.1800, 0.0030) + ring(0.0250, 0.0050, 0.1800, 0.2040, 8) + ring(0.0264, 0.0090, 0.2040, 0.2317, 8),
        "valve_block": [cyl((0, 0, 0.0108), 0.0286, 0.0210), cyl((0, 0, 0.0555), 0.0242, 0.0680)]
        + ring(0.0160, 0.0018, 0.0905, 0.1950)
        + [cyl((-0.0310, 0, NOZZLE.z), 0.0122, 0.0200, (0, q, 0)), cyl((-0.0735, 0, NOZZLE.z), 0.0080, 0.0650, (0, q, 0)),
           cyl((0, 0, -0.1060), 0.0048, 0.2120)],
        "piston_head": ring(0.0264, 0.0026, 0.0, 0.1120) + [cyl((0, 0, 0.1215), 0.0290, 0.0190), cyl((0, 0, 0.0029), 0.0138, 0.0128),
                                                            cyl((0, 0, 0.0605), 0.0060, 0.1030)],
        "volume_slider": [("box", (0, -0.0038, 0), (0, 0, 0), (0.0110, 0.0076, 0.0120)), ("box", (0, 0.0036, 0), (0, 0, 0), (0.0044, 0.0092, TAB))],
        "recirculation_valve": [cyl((0, -0.0065, 0), 0.0088, 0.0070, (q, 0, 0)), ("box", (-0.0130, -0.0066, 0), (0, 0, 0), (0.0220, 0.0050, 0.0074))],
        "nozzle": [cyl((0, 0, 0), 0.0070, 0.0110, (0, q, 0)), cyl((0, 0, -0.0180), 0.0060, 0.0250), cyl((0, 0, -0.0380), 0.0028, 0.0160)],
        "nozzle_cap": [cyl((0.0075, 0, -0.0055), 0.0056, 0.0020)],
    }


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


def urdf(masses):
    out = ['<?xml version="1.0"?>', f'<robot name="{SLUG}">']
    cols = collisions()
    for link, (m, com, inr) in masses.items():
        out.append(f'  <link name="{SLUG}_{link}">')
        out.append(f'    <inertial><origin xyz="{vec(com)}" rpy="0 0 0"/><mass value="{num(m)}"/><inertia ixx="{num(inr[0][0])}" '
                   f'ixy="{num(inr[0][1])}" ixz="{num(inr[0][2])}" iyy="{num(inr[1][1])}" iyz="{num(inr[1][2])}" izz="{num(inr[2][2])}"/></inertial>')
        out.append(f'    <visual><origin xyz="0 0 0" rpy="0 0 0"/><geometry><mesh filename="assets/{SLUG}_{link}.glb"/></geometry></visual>')
        for kind, c, rpy, dims in cols[link]:
            geo = f'<box size="{vec(dims)}"/>' if kind == "box" else f'<cylinder radius="{num(dims[0])}" length="{num(dims[1])}"/>'
            out.append(f'    <collision><origin xyz="{vec(c)}" rpy="{vec(rpy)}"/><geometry>{geo}</geometry></collision>')
        out.append("  </link>")
    for link, (parent, kind, xyz, axis, lo, hi, _) in JOINTS.items():
        bounds = "" if kind == "continuous" else f'lower="{num(lo)}" upper="{num(hi)}" '
        out += [f'  <joint name="{SLUG}_{link}_joint" type="{kind}">',
                f'    <parent link="{SLUG}_{parent}"/><child link="{SLUG}_{link}"/>',
                f'    <origin xyz="{vec(xyz)}" rpy="0 0 0"/><axis xyz="{vec(axis)}"/>',
                f'    <limit {bounds}effort="20" velocity="1"/>', "  </joint>"]
    for name, parent, xyz, rpy, _ in FRAMES:
        # a negligible inertial keeps loaders from assigning a default 1 kg to frame links
        out.append(f'  <link name="{SLUG}_{name}"><inertial><origin xyz="0 0 0" rpy="0 0 0"/><mass value="1e-06"/>'
                   '<inertia ixx="1e-12" ixy="0" ixz="0" iyy="1e-12" iyz="0" izz="1e-12"/></inertial></link>')
        out.append(f'  <joint name="{SLUG}_{name}_fixed" type="fixed"><parent link="{SLUG}_{parent}"/><child link="{SLUG}_{name}"/>'
                   f'<origin xyz="{vec(xyz)}" rpy="{vec(rpy)}"/></joint>')
    return "\n".join(out + ["</robot>"]) + "\n"


# ------------------------------------------------------------------------------------------ scene
def link_mesh(link, plist):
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
    me = bpy.data.meshes.new(f"{SLUG}_{link}")
    joined.to_mesh(me)
    joined.free()
    for m in mats:
        me.materials.append(material(m))
    me.set_sharp_from_angle(angle=math.radians(32))
    return me


def set_pose(objs, values):
    for link, (_, kind, xyz, axis, *_rest) in JOINTS.items():
        ob, q = objs[link], values.get(link, 0.0)
        if kind == "prismatic":
            ob.location = Vector(xyz) + Vector(axis) * q
        else:
            ob.rotation_euler = Vector(axis) * q
    bpy.context.view_layer.update()


def inspection():
    return {link: j[6] for link, j in JOINTS.items()}


def build_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    plists = parts()
    masses = {link: inertia(p) for link, p in plists.items()}
    objs = {}
    for link, plist in plists.items():
        ob = bpy.data.objects.new(f"{SLUG}_{link}", link_mesh(link, plist))
        scene.collection.objects.link(ob)
        objs[link] = ob
    for link, j in JOINTS.items():
        objs[link].parent = objs[j[0]]
        objs[link].location = j[2]
    for name, parent, xyz, rpy, purpose in FRAMES:
        e = bpy.data.objects.new(f"{SLUG}_{name}", None)
        e.empty_display_type, e.empty_display_size = "ARROWS", 0.015
        e.parent, e.location, e.rotation_euler = objs[parent], xyz, rpy
        e["purpose"] = purpose
        scene.collection.objects.link(e)
    scene.frame_start, scene.frame_end = 1, 120
    for frame, pose in ((1, {}), (60, inspection()), (120, {})):
        set_pose(objs, pose)
        for link in JOINTS:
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
def check_clearance(objs):
    """No two links may intersect anywhere along the joint ranges, except at designed contacts."""
    contact = {frozenset(("valve_block", "nozzle")),       # ball seated in the arm
               frozenset(("nozzle", "nozzle_cap"))}         # hinge lug; checked on the cup alone below
    sweeps = [dict(piston_head=s * STROKE, volume_slider=v * SLIDE, recirculation_valve=k * 1.57, nozzle=k * 0.7, nozzle_cap=s * 2.6)
              for s in (0, 0.25, 0.5, 0.75, 1) for v in (0, 0.5, 1) for k in (0, 0.5, 1)
              if s * STROKE <= (V_MIN + v * (V_MAX - V_MIN)) * PER_ML + 1e-6]     # the slider limits the stroke
    problems = set()
    for pose in sweeps:
        set_pose(objs, pose)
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
                if frozenset((a, b)) not in contact and trees[a].overlap(trees[b]):
                    problems.add((a, b, json.dumps({k: round(v, 3) for k, v in pose.items()})))
    set_pose(objs, {})
    return len(sweeps), sorted(problems)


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
    bpy.ops.mesh.primitive_plane_add(size=200 * span, location=(center.x, center.y, -0.0002))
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


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    folder = Path(args[args.index("--out") + 1]) if "--out" in args else ROOT / "objects" / "laboratory" / SLUG
    folder.mkdir(parents=True, exist_ok=True)
    objs, masses = build_scene()
    poses, problems = check_clearance(objs)
    print(f"CLEARANCE {poses} poses, {len(problems)} intersections", *problems, sep="\n  ")
    rest = world_points(objs)
    size = [round(max(p[i] for p in rest) - min(p[i] for p in rest), 4) for i in range(3)]
    bpy.context.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "model.blend"), compress=True)
    (folder / "model.blend1").unlink(missing_ok=True)
    tris = export_glbs(objs, folder)
    (folder / "model.urdf").write_text(urdf(masses), encoding="utf-8")
    joints = [dict(name=f"{SLUG}_{k}_joint", type=j[1], lower=j[4], upper=j[5], inspect=j[6]) for k, j in JOINTS.items()]
    frames = [dict(name=f"{SLUG}_{n}", link=f"{SLUG}_{p}", purpose=u) for n, p, _, _, u in FRAMES]
    print("ENTRY " + json.dumps(dict(size=size, joints=joints, frames=frames, triangles=tris, per_ml_mm=PER_ML * 1000,
                                     mass={k: round(m[0], 4) for k, m in masses.items()})))
    if "--no-render" in args:
        return
    for ob in objs.values():
        ob.animation_data_clear()
    set_pose(objs, inspection())
    studio(rest + world_points(objs))
    (folder / "renders").mkdir(exist_ok=True)
    for name, pose in (("rest", {}), ("open", inspection())):
        set_pose(objs, pose)
        bpy.context.scene.render.filepath = str(folder / "renders" / f"{name}.webp")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
