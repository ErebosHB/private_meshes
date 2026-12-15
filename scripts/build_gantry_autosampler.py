"""Build object #185, the gantry autosampler, in objects/laboratory/gantry_autosampler/.

    blender --background --factory-startup --python scripts/build_gantry_autosampler.py

See laboratory_model.py for the outputs and options. All dimensions are metres. Parts, collisions and frames are
written in the coordinates of the assembled object and moved into their link frames at the end (ORIGIN). The
syringe in the injection unit is the one of object #183. The coiled cable of the terminal is a lever on the table that
follows the lift of the terminal (mimic joint), all other cables do not move. vial.urdf is one sample vial with a removable cap.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_autosampler_syringe as syringe  # noqa: E402
from laboratory_model import (ALONG_NEG_Y, ROOT, Model, Pieces, box, build_scene, cut, cyl, export_glbs, finish, grid_bars, lathe, path_shapes,  # noqa: E402
                              ring, rounded_box, run, spline, thread, top_text, tube, urdf)

SLUG = "gantry_autosampler"
X, Z = (1, 0, 0), (0, 0, 1)
# gantry
BEAM_X, BEAM_Y, BEAM_Z = 0.4140, (0.0400, 0.1300), (0.2150, 0.3070)
X_RANGE, Y_TRAVEL, Z_TRAVEL = 0.3400, 0.2400, 0.1700
HEAD_Z, TOP = 0.1900, 0.6480
NEEDLE_Y, TIP = -0.0150, 0.1860                        # home position of the needle tip
GUIDE_Z, GUIDE_STROKE = 0.1840, 0.0430                 # underside of the needle guide
WINDOW = (0.2050, 0.4150)
LEGS = (-0.3600, 0.1160)
# drawer stack with two 54-position trays in the top drawer
STACK_X, STACK_W = -0.1500, 0.1900
DRAWERS = {"drawer_bottom": 0.0100, "drawer_middle": 0.0680, "drawer_top": 0.1260}     # underside of the front panel
PANEL_H, DRAWER_TRAVEL = 0.0550, 0.2400
PLATE_Y = {"front": 0.0928, "rear": 0.1813}            # plate centres with the drawer closed
PITCH, HOLE_R, TRAY_H, WELL_Z = 0.0140, 0.0062, 0.0260, 0.0020
TRAY_Z = DRAWERS["drawer_top"] + 0.0062
VIALS = (1, 2, 10, 11)
VALVE = (-0.2850, -0.0250, 0.1350)                     # axis of the injection port, height of the valve axis
WASH_X, WASH_Y, WASH_TOP = 0.1900, {"wash_port_1": -0.0600, "wash_port_2": -0.0900, "waste_port": -0.1200}, 0.1350
TERMINAL = (-0.1500, -0.3300)
T_TOP = 0.0300
WHEEL_Y = TERMINAL[1] - 0.0270

# coiled terminal cable: from the boot at the terminal straight to a pivot on the table, in the direction COIL_D
COIL_D, COIL_L, TERMINAL_LIFT = Vector((-0.6, 0.8, 0)), 0.2800, 0.1000
BOOT = Vector((-0.2210, -0.4250, 0.0150))              # start of the boot, 35 mm long
COIL_P = Vector((*(BOOT + COIL_D * (0.0350 + COIL_L)).xy, 0.0085))
COIL_TILT = math.atan2(BOOT.z - COIL_P.z, COIL_L)
COIL_FACTOR = round((math.atan2(BOOT.z - COIL_P.z + TERMINAL_LIFT, COIL_L) - COIL_TILT) / TERMINAL_LIFT, 3)

ORIGIN = {"terminal_cable": tuple(COIL_P), "base": (0, 0, 0), "x_carriage": (0, 0.0850, 0.3110), "y_arm": (0, 0.0350, 0.3460), "z_slide": (0, NEEDLE_Y, TIP), "needle_guide": (0, NEEDLE_Y, GUIDE_Z),
          "plunger_holder": (0, NEEDLE_Y, TIP + syringe.ZERO_Z), "cover": (0, -0.0356, WINDOW[0]), **{k: (STACK_X, 0.0460, z) for k, z in DRAWERS.items()},
          **{f"tray_{k}": (STACK_X, y, TRAY_Z) for k, y in PLATE_Y.items()}, "terminal": (*TERMINAL, 0), "jog_wheel": (TERMINAL[0], WHEEL_Y, T_TOP), "select_button": (TERMINAL[0], WHEEL_Y, T_TOP)}


# ------------------------------------------------------------------------------------------ mesh helpers
def extrude(outline, lo, hi, axis):
    """Outline extruded along X ((y, z) points) or Z ((x, y) points)."""
    place = (lambda p, c: (c, *p)) if axis == "X" else (lambda p, c: (*p, c))
    bm = bmesh.new()
    a, b = ([bm.verts.new(place(p, c)) for p in outline] for c in (lo, hi))
    bm.faces.new(a)
    bm.faces.new(b)
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        bm.faces.new((a[i], a[j], b[j], b[i]))
    return finish(bm)


def span(x, y, z, bevel=0.0):
    """Box from its limits along each axis."""
    return box(tuple((a + b) / 2 for a, b in (x, y, z)), tuple(b - a for a, b in (x, y, z)), bevel)


def slab(x, y, z):
    """Collision box from its limits along each axis."""
    return ("box", tuple((a + b) / 2 for a, b in (x, y, z)), (0, 0, 0), tuple(b - a for a, b in (x, y, z)))


def rod(x, y, r, z0, z1, edge=0.0003, seg=32):
    return lathe([(0, z0), (r - edge, z0), (r, z0 + edge), (r, z1 - edge), (r - edge, z1), (0, z1)], Matrix.Translation((x, y, 0)), seg=seg)


def along_y(x, z, r, y0, y1, edge=0.0003, seg=40):
    """Round part with its axis along Y, from y0 forward to y1 (y1 < y0)."""
    return lathe([(0, 0), (r - edge, 0), (r, edge), (r, y0 - y1 - edge), (r - edge, y0 - y1), (0, y0 - y1)], Matrix.Translation((x, y0, z)) @ ALONG_NEG_Y, seg=seg)


def sleeve(x, y, r0, r1, z0, z1, seg=40):
    return lathe([(r0, z0), (r1, z0), (r1, z1), (r0, z1)], Matrix.Translation((x, y, 0)), seg=seg)


def curve(p0, p1, p2, p3, r, n=40):
    """Tube along a cubic Bezier curve."""
    p = [Vector(q) for q in (p0, p1, p2, p3)]
    return tube([p[0] * (1 - t) ** 3 + p[1] * 3 * t * (1 - t) ** 2 + p[2] * 3 * t * t * (1 - t) + p[3] * t ** 3 for t in (i / n for i in range(n + 1))], r, 10)


def merge(parts):
    out = bmesh.new()
    for bm in parts:
        me = bpy.data.meshes.new("merge")
        bm.to_mesh(me)
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
        bm.free()
    return out


def moved(plist, offset):
    for _, bm, _ in plist:
        bm.transform(Matrix.Translation(offset))
    return plist


# ------------------------------------------------------------------------------------------ base
def ribbed(y0, y1, z0, z1, stripe, pitch=0.0046, depth=0.0008):
    """(y, z) outline of the beam: fine ribs on the front and the rear, plain where the stripe sits."""
    def side(y, sign):
        pts, z = [(y, z0)], z0 + 0.0040
        while z + pitch < z1 - 0.0030:
            if not stripe[0] - pitch < z < stripe[1]:
                pts += [(y, z), (y + sign * depth, z + pitch * 0.3), (y + sign * depth, z + pitch * 0.6), (y, z + pitch * 0.9)]
            z += pitch
        return pts + [(y, z1)]
    return side(y1, -1) + side(y0, 1)[::-1]


def base():
    y0, y1 = BEAM_Y
    z0, z1 = BEAM_Z
    stripe = (z0 + 0.0190, z0 + 0.0310)
    out = [("board", extrude(ribbed(y0, y1, z0, z1, stripe), -BEAM_X + 0.0140, BEAM_X - 0.0140, "X"), True),
           ("accent", span((-BEAM_X + 0.0140, BEAM_X - 0.0140), (y0 - 0.0004, y0 + 0.0010), stripe), True),
           ("dark", span((-BEAM_X + 0.0200, BEAM_X - 0.0200), (0.0780, 0.0920), (z1 - 0.0010, z1 + 0.0003)), False)]
    out += [("print", span(sorted((s * BEAM_X, s * (BEAM_X - 0.0140))), (y0 - 0.0015, y1 + 0.0015), (z0 - 0.0015, z1 + 0.0015), 0.0012), True) for s in (-1, 1)]
    for x in LEGS:
        out += [("board", span((x - 0.0220, x + 0.0220), (0.0550, 0.1150), (0.0110, z0 + 0.0005), 0.0015), True), ("board", span((x - 0.0260, x + 0.0260), (0.0100, 0.2500), (0.0020, 0.0120), 0.0015), True)]
        out += [("grey", span((x - 0.0040, x + 0.0040), (0.0545, 0.0560), (0.0200, 0.2000)), False)]
        out += [("dark", rod(x, y, 0.0080, 0.0, 0.0022), True) for y in (0.0250, 0.2350)]
    return out + stack() + valve() + wash() + base_cables()


# name: material, radius, points; they end in plugs on the rear of the beam
CABLES = {
    "terminal": ("board", 0.0018, [COIL_P, (-0.4220, -0.1550, 0.0040), (-0.4400, -0.1000, 0.0022), (-0.4470, 0.0, 0.0022), (-0.4450, 0.1200, 0.0022), (-0.4200, 0.2000, 0.0040), (-0.3900, 0.2250, 0.0600), (-0.3650, 0.2050, 0.2000), (-0.3520, 0.1750, 0.2460), (-0.3500, 0.1600, 0.2500), (-0.3500, 0.1400, 0.2500)]),
    "valve": ("grey", 0.0022, [(-0.2850, 0.1560, 0.1500), (-0.2850, 0.1750, 0.1500), (-0.2820, 0.2000, 0.1650), (-0.2720, 0.2080, 0.2000), (-0.2580, 0.1920, 0.2400), (-0.2550, 0.1650, 0.2500), (-0.2550, 0.1400, 0.2500)]),
    "power": ("dark", 0.0020, [(-0.0160, 0.2000, 0.0200), (-0.0300, 0.2020, 0.0240), (-0.0400, 0.2120, 0.0800), (-0.0300, 0.2050, 0.1900), (-0.0210, 0.1750, 0.2460), (-0.0200, 0.1600, 0.2500), (-0.0200, 0.1400, 0.2500)]),
    "wash": ("grey", 0.0028, [(0.2580, -0.0930, 0.0420), (0.2700, -0.0920, 0.0390), (0.3050, -0.0800, 0.0180), (0.3360, -0.0450, 0.0034), (0.3450, 0.0300, 0.0032), (0.3260, 0.1200, 0.0032), (0.3000, 0.1900, 0.0120), (0.2850, 0.2100, 0.0800), (0.2690, 0.2020, 0.2000), (0.2610, 0.1750, 0.2460), (0.2600, 0.1600, 0.2500), (0.2600, 0.1400, 0.2500)]),
    "mains": ("dark", 0.0030, [(0.0180, 0.2960, 0.0200), (0.0190, 0.3120, 0.0190), (0.0380, 0.3300, 0.0080), (0.0750, 0.3340, 0.0034), (0.1120, 0.3250, 0.0050), (0.1420, 0.3120, 0.0150), (0.1560, 0.3100, 0.0180), (0.1700, 0.3100, 0.0180)]),
}


def cable_path(name):
    """Smooth path of a resting cable that never dips below the table."""
    _, r, points = CABLES[name]
    return [Vector((q.x, q.y, max(q.z, r + 0.0003))) for q in spline(points)]


def plug(x, y, z, r, length, mat="dark"):
    """Round plug that points forward into a rear face at y, with its strain relief."""
    m = Matrix.Translation((x, y, z)) @ ALONG_NEG_Y.inverted()
    return [(mat, lathe([(0, 0), (r, 0), (r, length - 0.0050), (r * 0.8, length - 0.0040), (r * 0.8, length), (0, length)], m, seg=32), True), ("dark", lathe([(0, length - 0.0005), (0.0042, length - 0.0005), (0.0032, length + 0.0110), (0, length + 0.0110)], m, seg=20), True)]


def base_cables():
    """Cables of the terminal, the valve drive and the wash station, and the power supply with its mains lead."""
    out = [(mat, tube(cable_path(name), r), True) for name, (mat, r, _) in CABLES.items()]
    for name in ("terminal", "valve", "power", "wash"):
        x, _, z = CABLES[name][2][-1]
        out += plug(x, BEAM_Y[1] - 0.0012, z, 0.0070, 0.0170)
    out += plug(-0.2850, 0.1495, 0.1500, 0.0075, 0.0150)
    out.append(("board", lathe([(0.0026 * math.sin(math.pi * i / 12), 0.0026 * math.cos(math.pi * i / 12)) for i in range(13)], Matrix.Translation(COIL_P), seg=20), True))      # end of the resting cable
    # the leads of the two solenoid valves join in a boot
    for y, dy in ((-0.1150, -0.0012), (-0.0670, 0.0012)):
        out += [("dark", box((WASH_X + 0.0115, y, 0.0550), (0.0060, 0.0080, 0.0080), 0.0010), True), ("dark", tube(spline([(WASH_X + 0.0130, y, 0.0550), (WASH_X + 0.0240, y, 0.0540), (0.2280, -0.0930 + dy * 5, 0.0470), (0.2400, -0.0930 + dy, 0.0430)]), 0.0015), True)]
    out.append(("dark", lathe([(0, 0), (0.0040, 0), (0.0058, 0.0040), (0.0058, 0.0180), (0.0040, 0.0260), (0, 0.0260)], Matrix.Translation((0.2360, -0.0930, 0.0425)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), seg=28), True))
    # power supply
    out += [("grey", span((-0.0170, 0.0530), (0.1600, 0.3000), (0.0015, 0.0420), 0.0030), True), ("print", span((0.0, 0.0360), (0.1950, 0.2650), (0.0419, 0.0421)), False), ("dark", span((0.0050, 0.0310), (0.2990, 0.3060), (0.0100, 0.0300), 0.0010), True)]
    out += [("dark", rod(x, y, 0.0050, 0.0, 0.0020), True) for x in (-0.0060, 0.0420) for y in (0.1720, 0.2880)]
    m = Matrix.Translation((0.1660, 0.3100, 0.0180)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
    out.append(("dark", lathe([(0, 0), (0.0060, 0), (0.0080, 0.0100), (0.0165, 0.0180), (0.0178, 0.0200), (0.0178, 0.0340), (0.0170, 0.0348), (0, 0.0348)], m, seg=48), True))
    return out + [("steel", lathe([(0, 0.0340), (0.0024, 0.0340), (0.0024, 0.0525), (0.0016, 0.0538), (0, 0.0538)], m @ Matrix.Translation((0, s * 0.0095, 0)), seg=20), True) for s in (-1, 1)]


def coil():
    """The part of the terminal cable that rises with the terminal: straight ends and a coil, from the pivot on."""
    u = (-COIL_D * math.cos(COIL_TILT) + Vector((0, 0, math.sin(COIL_TILT)))).normalized()
    v, r, (a, b), pitch, step = u.cross(Vector(Z)).normalized(), 0.0060, (0.0400, 0.2580), 0.0046, 14
    w, n = u.cross(v), round((0.2580 - 0.0400) / 0.0046) * 14
    path = [COIL_P + u * (a * i / 4) for i in range(4)]
    for i in range(n + 1):
        ramp, q = min(1, i / step, (n - i) / step), 2 * math.pi * i / step
        path.append(COIL_P + u * (a + (b - a) * i / n) + (v * math.sin(q) + w * math.cos(q)) * r * ramp)
    end = (COIL_L + 0.0220) / math.cos(COIL_TILT)
    return [("board", tube(path + [COIL_P + u * (b + (end - b) * i / 4) for i in range(1, 5)], 0.0017, 8), True)]


TERMINAL_LEAD = [(-0.1750, -0.4190, 0.0150), (-0.1750, -0.4300, 0.0150), (-0.1830, -0.4430, 0.0150), (-0.1980, -0.4450, 0.0150), (-0.2120, -0.4360, 0.0150), (-0.2210, -0.4250, 0.0150), (-0.2270, -0.4170, 0.0150)]


def stack():
    """Cabinet of the drawers, clamped to the underside of the beam."""
    x0, x1 = STACK_X - STACK_W / 2, STACK_X + STACK_W / 2
    y0, y1, top = 0.0460, 0.3000, 0.2000
    out = [("board", span(s, (y0, y1), (0.0040, top), 0.0010), True) for s in ((x0, x0 + 0.0220), (x1 - 0.0220, x1))]
    inner = (x0 + 0.0210, x1 - 0.0210)
    edges = [0.0040] + [z + e for z in DRAWERS.values() for e in (0.0025, 0.0525)] + [top]
    out += [("board", span(inner, (y0, y1 - 0.0005), (a, b)), True) for a, b in zip(edges[::2], edges[1::2])]
    out.append(("dark", span(inner, (y1 - 0.0060, y1 - 0.0010), (0.0050, top - 0.0020)), True))
    out += [("grey", span((x - 0.0120, x + 0.0120), (0.0500, 0.0900), (top - 0.0005, BEAM_Z[0] + 0.0005), 0.0010), True) for x in (x0 + 0.0150, x1 - 0.0150)]
    return out + [("dark", rod(x, y, 0.0070, 0.0, 0.0042), True) for x in (x0 + 0.0120, x1 - 0.0120) for y in (0.0600, 0.2860)]


def valve():
    """Valve drive with a six-port injection valve, port for the needle on top."""
    x, port, z = VALVE
    out = [("accent", span((x - 0.0290, x + 0.0290), (0.0480, 0.1500), (z - 0.0350, z + 0.0570), 0.0015), True), ("grey", span((x - 0.0120, x + 0.0120), (0.0600, 0.1000), (z + 0.0565, BEAM_Z[0] + 0.0005), 0.0010), True),
           ("steel", along_y(x, z, 0.0200, 0.0485, 0.0240), True), ("dark", along_y(x, z, 0.0175, 0.0245, -0.0100), True), ("steel", along_y(x, z, 0.0140, -0.0095, -0.0360, 0.0010), True)]
    for i in range(16):
        a = 2 * math.pi * i / 16
        out.append(("dark", box((x + 0.0175 * math.sin(a), 0.0075, z + 0.0175 * math.cos(a)), (0.0020, 0.0280, 0.0020), 0.0004), True))
    for s in (-1, 1):
        out.append(("steel", along_y(x + s * 0.0235, z + 0.0130, 0.0018, 0.0485, 0.0050, seg=16), True))
    # needle port: a funnel with a narrow bore
    out.append(("steel", lathe([(0.0005, z + 0.0130), (0.0045, z + 0.0130), (0.0045, z + 0.0270), (0.0040, z + 0.0275), (0.0025, z + 0.0275), (0.0005, z + 0.0240)], Matrix.Translation((x, port, 0)), seg=32), True))
    ends = []
    for a in (100, 140, 180, 220, 260):
        d = Vector((math.sin(math.radians(a)), 0, math.cos(math.radians(a))))
        m = Matrix.Translation(Vector((x, port, z)) + d * 0.0130) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        out += [("steel", lathe([(0, 0), (0.0028, 0), (0.0028, 0.0040), (0.0018, 0.0045), (0.0018, 0.0090), (0, 0.0090)], m, seg=12), True)]
        ends.append((Vector((x, port, z)) + d * 0.0210, d))
    (a, da), (b, db) = ends[0], ends[1]
    out.append(("steel", curve(a, a + da * 0.0250 + Vector((0, 0, -0.0300)), b + db * 0.0500, b, 0.0008), True))        # sample loop
    for (a, da), y in ((ends[3], -0.0500), (ends[4], -0.0100)):
        out.append(("steel", curve(a, a + da * 0.0350, (x - 0.0300, y, 0.0500), (x - 0.0150 + y * 0.3, y, 0.0300), 0.0008), True))
        out.append(("steel", rod(x - 0.0150 + y * 0.3, y, 0.0030, 0.0180, 0.0310), True))
    return out


def wash():
    """Wash station with two wash ports and a waste port, and the solvent bottle behind the beam."""
    x = WASH_X
    block = span((x - 0.0190, x + 0.0190), (-0.1380, -0.0440), (0.0850, WASH_TOP), 0.0030)
    for y in WASH_Y.values():
        block = cut(block, lathe([(0, 0.0900), (0.0030, 0.0900), (0.0030, WASH_TOP - 0.0060), (0.0055, WASH_TOP + 0.0010), (0, WASH_TOP + 0.0010)], Matrix.Translation((x, y, 0)), seg=40))
    out = [("ptfe", block, True), ("board", span((x - 0.0120, x + 0.0120), (0.0650, 0.0950), (0.0950, BEAM_Z[0] + 0.0005), 0.0015), True), ("board", span((x - 0.0120, x + 0.0120), (-0.0460, 0.0950), (0.0950, 0.1070), 0.0015), True),
           ("steel", span((x - 0.0190, x + 0.0190), (-0.1300, -0.0520), (0.0800, 0.0820), 0.0004), True)]
    for y in (-0.1150, -0.0670):
        out += [("steel", rod(x, y, 0.0040, 0.0700, 0.0855), True), ("dark", rod(x, y, 0.0110, 0.0400, 0.0705, 0.0010), True), ("print", sleeve(x, y, 0.0108, 0.0112, 0.0470, 0.0620), False)]
    # solvent bottle on its holder
    by, bz = 0.1870, 0.1700
    out += [("steel", span((x - 0.0320, x + 0.0320), (0.0940, 0.2200), (bz - 0.0020, bz), 0.0005), True), ("steel", span((x - 0.0200, x + 0.0200), (0.0945, 0.0965), (bz - 0.0020, BEAM_Z[0] + 0.0005)), True),
            ("glass", lathe([(0, bz + 0.0002), (0.0250, bz + 0.0002), (0.0270, bz + 0.0020), (0.0270, bz + 0.0750), (0.0240, bz + 0.0850), (0.0130, bz + 0.0920), (0.0125, bz + 0.1060), (0.0108, bz + 0.1060),
                             (0.0110, bz + 0.0920), (0.0225, bz + 0.0835), (0.0253, bz + 0.0740), (0.0253, bz + 0.0035), (0.0240, bz + 0.0022), (0, bz + 0.0022)], Matrix.Translation((x, by, 0)), seg=56), True),
            ("accent", rod(x, by, 0.0150, bz + 0.0940, bz + 0.1120, 0.0008, 48), True)]
    out.append(("ptfe", curve((x, by, bz + 0.1110), (x + 0.0200, by + 0.0100, bz + 0.1450), (x + 0.1300, 0.0600, 0.1000), (x + 0.0185, -0.0750, 0.1100), 0.0011), True))
    return out


# ------------------------------------------------------------------------------------------ gantry
def carriage():
    z = BEAM_Z[1] + 0.0040
    return [("grey", span((-0.0450, 0.0450), (0.0450, 0.1250), (z, 0.3190), 0.0010), True), ("board", span((-0.0360, 0.0360), (0.0470, 0.1230), (0.3750, 0.3810), 0.0010), True)] + [
        ("board", span(sorted((s * 0.0290, s * 0.0360)), (0.0470, 0.1230), (0.3180, 0.3770), 0.0010), True) for s in (-1, 1)]


def head_outline(inset=0.0):
    w, f, b, c = 0.0400 - inset, -0.0400 + inset, 0.0350 - inset, 0.0110
    return [(-w, b), (-w, f + c), (-w + c, f), (w - c, f), (w, f + c), (w, b)]


def arm():
    """Horizontal arm with the housing of the injection unit on its front end."""
    shell = cut(extrude(head_outline(), HEAD_Z, TOP - 0.0040, "Z"), extrude(head_outline(0.0030), HEAD_Z - 0.0100, TOP - 0.0080, "Z"))
    r, (lo, hi) = 0.0090, WINDOW
    pill = rounded_box([(0.0240, (hi - lo) / 2, r, -0.0450), (0.0240, (hi - lo) / 2, r, -0.0300)])
    pill.transform(Matrix.Translation((0, 0, (lo + hi) / 2)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Scale(-1, 4, Z))
    shell = cut(shell, finish(pill))
    out = [("board", shell, True), ("grey", extrude(head_outline(0.0005), TOP - 0.0040, TOP, "Z"), True), ("dark", span((-0.0340, 0.0340), (0.0295, 0.0321), (0.1920, 0.4300)), True),
           ("board", span((-0.0250, 0.0250), (0.0345, 0.3420), (0.3205, 0.3720), 0.0015), True), ("print", span((-0.0255, 0.0255), (0.3415, 0.3450), (0.3200, 0.3725), 0.0008), True)]
    for s in (-1, 1):
        out.append(("accent", span(sorted((s * 0.0250, s * 0.0253)), (0.1300, 0.3400), (0.3360, 0.3440)), False))
        out += [("steel", along_y(s * 0.0300, z, 0.0018, 0.0296, 0.0285, 0.0002, 16), False) for z in (0.2200, 0.4000)]
    return out


def slide():
    """Vertical slide with the syringe in its adapter."""
    t = TIP
    plate = span((-0.0300, 0.0300), (0.0060, 0.0120), (t + 0.0540, t + 0.2250), 0.0008)
    out = [("dark", plate, True), ("grey", span((-0.0035, 0.0035), (0.0048, 0.0065), (t + 0.1380, t + 0.2230)), True)]
    for s in (-1, 1):
        out.append(("dark", span(sorted((s * 0.0300, s * 0.0275)), (-0.0120, 0.0070), (t + 0.0600, t + 0.2100), 0.0005), True))
        for z in (t + 0.0560, t + 0.1090):
            out += [("dark", sleeve(s * 0.0220, -0.0020, 0.0022, 0.0042, z, z + 0.0080), True), ("dark", span((s * 0.0220 - 0.0030, s * 0.0220 + 0.0030), (0.0015, 0.0065), (z, z + 0.0080)), True)]
    out += [("accent", span((-0.0170, 0.0170), (-0.0085, 0.0062), (t + 0.0600, t + 0.1285), 0.0008), True), ("dark", along_y(-0.0110, t + 0.0950, 0.0055, -0.0080, -0.0170, 0.0008), True)]
    out += [("accent", sleeve(0, NEEDLE_Y, 0.0041, 0.0078, z0, z1), True) for z0, z1 in ((t + 0.0640, t + 0.0720), (t + 0.1195, t + 0.1273))]
    out += [("steel", along_y(x, z, 0.0016, -0.0083, -0.0092, 0.0002, 16), False) for x in (-0.0130, 0.0130) for z in (t + 0.0640, t + 0.1240)]
    return out + moved(syringe.parts()["barrel"], (0, NEEDLE_Y, t))


def guide():
    """Needle guide that rests on a vial and stays there while the needle goes down."""
    g = GUIDE_Z
    m = Matrix.Translation((0, NEEDLE_Y, 0))
    frame = cut(extrude([(-0.0262, 0.0030), (-0.0262, -0.0040), (-0.0050, -0.0210), (0.0050, -0.0210), (0.0262, -0.0040), (0.0262, 0.0030)], g + 0.0030, g + 0.0080, "Z"), lathe([(0, g), (0.0050, g), (0.0050, g + 0.0100), (0, g + 0.0100)], m, seg=40))
    window = extrude([(-0.0150, -0.0010), (0.0150, -0.0010), (0.0060, -0.0080), (-0.0060, -0.0080)], g, g + 0.0100, "Z")
    out = [("dark", cut(frame, window), True), ("dark", lathe([(0.0006, g), (0.0040, g), (0.0052, g + 0.0015), (0.0052, g + 0.0090), (0.0035, g + 0.0090), (0.0006, g + 0.0030)], m, seg=40), True)]
    return out + [("steel", rod(s * 0.0220, -0.0020, 0.0018, g + 0.0060, TIP + 0.1250, seg=24), True) for s in (-1, 1)]


def holder():
    """Plunger holder that grips the button of the syringe plunger."""
    t = TIP
    y0, y1 = NEEDLE_Y, 0.0040
    out = [("accent", span((-0.0105, 0.0105), (y0 + 0.0050, y1), (t + 0.1362, t + 0.1640), 0.0006), True), ("accent", span((-0.0105, 0.0105), (y0 - 0.0090, y0 + 0.0060), (t + 0.1437, t + 0.1640), 0.0006), True),
           ("dark", along_y(0, t + 0.1540, 0.0040, y0 - 0.0085, y0 - 0.0135, 0.0005), True), ("dark", span((-0.0090, 0.0090), (y0 - 0.0060, y1 - 0.0010), (t + 0.1635, t + 0.1670), 0.0005), True)]
    out += [("accent", span(sorted((s * 0.0029, s * 0.0100)), (y0 - 0.0040, y0 + 0.0060), (t + 0.1389, t + 0.1411)), True) for s in (-1, 1)]
    return out + moved(syringe.parts()["plunger"], (0, NEEDLE_Y, t + syringe.ZERO_Z))


def cover():
    lo, hi = WINDOW
    return [("glass", span((-0.0255, 0.0255), (-0.0366, -0.0352), (lo - 0.0050, hi + 0.0050), 0.0003), True), ("dark", along_y(0, lo + 0.0090, 0.0035, -0.0360, -0.0425, 0.0005, 24), True)]


# ------------------------------------------------------------------------------------------ drawers and trays
def drawer(p):
    """Front panel and steel drawer for two plates of 128 x 86 mm; p is the underside of the panel."""
    half, (y0, y1) = STACK_W / 2 - 0.0060, (0.0380, 0.0455)
    x = STACK_X
    out = [("board", span((x - half, x + half), (y0, y1), (p, p + PANEL_H), 0.0015), True), ("steel", span((x - 0.0690, x + 0.0690), (y1 - 0.0005, 0.2880), (p + 0.0046, p + 0.0060)), True), ("steel", span((x - 0.0150, x + 0.0150), (0.2866, 0.2880), (p + 0.0050, p + 0.0240)), True),
           ("steel", span((x - 0.0690, x + 0.0690), (y1 - 0.0005, y1 + 0.0010), (p + 0.0050, p + 0.0180)), True)]
    out += [("steel", span(sorted((x + s * 0.0690, x + s * 0.0675)), (y1 - 0.0005, 0.2880), (p + 0.0050, p + 0.0180)), True) for s in (-1, 1)]
    for s in (-1, 1):
        out += [("steel", along_y(x + s * 0.0780, p + 0.0150, 0.0065, y0 + 0.0005, y0 - 0.0030, 0.0008, 32), True), ("dark", along_y(x + s * 0.0780, p + 0.0150, 0.0026, y0 - 0.0029, y0 - 0.0031, 0.00005, 6), False),
                ("grey", along_y(x + s * 0.0590, p + 0.0150, 0.0026, y0 + 0.0005, y0 - 0.0003, 0.0001, 20), False), ("steel", span((x + s * 0.0450 - 0.0070, x + s * 0.0450 + 0.0070), (0.1362, 0.1378), (p + 0.0055, p + 0.0120)), True)]
    return out


def hole(number, where):
    """Centre of a tray position; 1 is at the rear left, rows of nine."""
    row, col = divmod(number - 1, 9)
    return STACK_X + (col - 4) * PITCH, PLATE_Y[where] + (2.5 - row) * PITCH


def tray(where):
    y, z = PLATE_Y[where], TRAY_Z
    block = rounded_box([(0.0625, 0.0415, 0.0070, z), (0.0630, 0.0420, 0.0075, z + 0.0010), (0.0638, 0.0427, 0.0080, z + TRAY_H - 0.0006), (0.0632, 0.0421, 0.0074, z + TRAY_H)])
    block.transform(Matrix.Translation((STACK_X, y, 0)))
    wells = merge([lathe([(0, z + WELL_Z), (HOLE_R, z + WELL_Z), (HOLE_R, z + TRAY_H + 0.0020), (0, z + TRAY_H + 0.0020)], Matrix.Translation((*hole(n, where), 0)), seg=36) for n in range(1, 55)])
    out = [("accent", cut(block, wells), True)]
    for n in range(1, 55):
        hx, hy = hole(n, where)
        out.append(("dark", top_text(str(n), (hx - 0.0052, hy + 0.0063, z + TRAY_H + 0.00006), 0.0034), False))
    return out


def vial_body():
    """2 ml screw vial, 11.6 mm across."""
    outer = [(0, 0.0), (0.0052, 0.0), (0.0058, 0.0006), (0.0058, 0.0215), (0.0054, 0.0232), (0.0040, 0.0248), (0.0040, 0.0318)]
    inner = [(0.0030, 0.0318), (0.0030, 0.0244), (0.0044, 0.0226), (0.0048, 0.0212), (0.0048, 0.0018), (0.0044, 0.0012), (0, 0.0012)]
    return [("amber", lathe(outer + inner, seg=40), True), ("amber", thread(0.0040, 0.0044, 0.0278, 0.0015, 1.6, 0.0009, 32), True), ("print", lathe([(0.00582, 0.0060), (0.00584, 0.0060), (0.00584, 0.0160), (0.00582, 0.0160)], seg=40), False)][:2]


def vial_cap():
    """Screw cap with a septum, in the coordinates of the closed vial."""
    cap = [("dark", lathe([(0.0046, 0.0262), (0.0053, 0.0262), (0.0056, 0.0265), (0.0056, 0.0322), (0.0053, 0.0325), (0.0030, 0.0325), (0.0030, 0.0320), (0.0046, 0.0320)], seg=40), True), ("print", lathe([(0, 0.0319), (0.0046, 0.0319), (0.0046, 0.0321), (0, 0.0321)], seg=40), True)]
    return cap + [("dark", box((0.0056, 0, 0.0292), (0.0003, 0.0004, 0.0050), 0, Matrix.Rotation(2 * math.pi * i / 30, 4, "Z")), True) for i in range(30)]


# ------------------------------------------------------------------------------------------ terminal
KEYS = {**{f"f{i + 1}_key": ((i - 1.5) * 0.0230, 0.0030, 0.0190) for i in range(4)}, "esc_key": (-0.0370, -0.0220, 0.0190), "stop_key": (0.0370, -0.0220, 0.0190)}


def terminal():
    tx, ty = TERMINAL
    body = rounded_box([(0.0515, 0.0815, 0.0030, 0.0020), (0.0525, 0.0825, 0.0040, 0.0030), (0.0525, 0.0825, 0.0040, T_TOP - 0.0010), (0.0515, 0.0815, 0.0030, T_TOP)])
    body.transform(Matrix.Translation((tx, ty, 0)))
    z = T_TOP
    out = [("board", body, True), ("accent", span((tx - 0.0450, tx + 0.0450), (ty + 0.0160, ty + 0.0760), (z - 0.0005, z + 0.0003)), True), ("dark", span((tx - 0.0340, tx + 0.0340), (ty + 0.0230, ty + 0.0690), (z - 0.0005, z + 0.0007), 0.0002), True)]
    for i, line in enumerate(("JOB QUEUE", "01   Tray 1    001 - 004", "02   Tray 2    001 - 054", "Menu    Add    Del    Start")):
        out.append(("print", top_text(line, (tx, ty + (0.0625, 0.0520, 0.0440, 0.0275)[i], z + 0.00076), 0.0050 if i == 0 else 0.0042), False))
    for name, (x, y, w) in KEYS.items():
        out += [("accent", span((tx + x - w / 2, tx + x + w / 2), (ty + y - 0.0045, ty + y + 0.0045), (z - 0.0005, z + 0.0008), 0.0003), True), ("print", top_text(name[:-4].upper(), (tx + x, ty + y, z + 0.00086), 0.0050), False)]
    out += [("dark", rod(tx + sx * 0.0420, ty + sy * 0.0720, 0.0040, 0.0, 0.0022), True) for sx in (-1, 1) for sy in (-1, 1)]
    boot = Matrix.Translation(BOOT) @ COIL_D.to_track_quat("Z", "Y").to_matrix().to_4x4()
    return out + [("dark", along_y(tx - 0.0250, 0.0150, 0.0045, ty - 0.0820, ty - 0.0930, 0.0008, 24), True), ("board", tube(spline(TERMINAL_LEAD), 0.0018), True),
                  ("board", lathe([(0, 0), (0.0030, 0), (0.0052, 0.0040), (0.0055, 0.0340), (0.0050, 0.0350), (0, 0.0350)], boot, seg=28), True)]


def wheel():
    z, m = T_TOP, Matrix.Translation((TERMINAL[0], WHEEL_Y, 0))
    out = [("steel", lathe([(0.0078, z + 0.0003), (0.0200, z + 0.0003), (0.0205, z + 0.0008), (0.0205, z + 0.0115), (0.0195, z + 0.0125), (0.0082, z + 0.0125), (0.0078, z + 0.0121)], m, seg=72), True), ("dark", rod(TERMINAL[0] + 0.0090 + 0.0045, WHEEL_Y + 0.0040, 0.0030, z + 0.0120, z + 0.01256, 0.0001), False)]
    return out + [("steel", box((0.0205, 0, z + 0.0061), (0.0008, 0.0009, 0.0100), 0, m @ Matrix.Rotation(2 * math.pi * i / 48, 4, "Z")), True) for i in range(48)]


# ------------------------------------------------------------------------------------------ model
PRESS = 0.0015
JOINTS = {"x_carriage": ("base", "prismatic", X, -X_RANGE, X_RANGE, 0.0500), "y_arm": ("x_carriage", "prismatic", (0, -1, 0), 0.0, Y_TRAVEL, 0.1000), "z_slide": ("y_arm", "prismatic", (0, 0, -1), 0.0, Z_TRAVEL, 0.0900),
          "needle_guide": ("z_slide", "prismatic", Z, 0.0, GUIDE_STROKE, 0.0), "plunger_holder": ("z_slide", "prismatic", Z, 0.0, syringe.SCALE_L, 0.0300), "cover": ("y_arm", "prismatic", Z, 0.0, 0.1900, 0.1900),
          **{k: ("base", "prismatic", (0, -1, 0), 0.0, DRAWER_TRAVEL, DRAWER_TRAVEL if k == "drawer_top" else 0.0) for k in DRAWERS}, **{f"tray_{k}": ("drawer_top", "prismatic", Z, 0.0, 0.0600, 0.0) for k in PLATE_Y},
          "terminal": ("base", "prismatic", Z, 0.0, TERMINAL_LIFT, 0.0), "terminal_cable": ("base", "revolute", (-0.8, -0.6, 0), 0.0, round(COIL_FACTOR * TERMINAL_LIFT, 4), None), "jog_wheel": ("terminal", "continuous", Z, None, None, 0.8000), "select_button": ("terminal", "prismatic", (0, 0, -1), 0.0, PRESS, 0.0)}


MIMIC = {"terminal_cable": ("terminal", COIL_FACTOR)}
CONTACTS = {frozenset(("terminal_cable", "terminal")), frozenset(("terminal_cable", "base"))}      # cable ends inside the boot and at the pivot


def frames():
    """(name, link, position in the assembled object, rpy, purpose)"""
    down, front, t = (math.pi, 0, 0), (math.pi / 2, 0, 0), TIP
    out = [("needle_tip", "z_slide", (0, NEEDLE_Y, TIP), down, "dispense_outlet"), ("needle_guide_face", "needle_guide", (0, NEEDLE_Y, GUIDE_Z), down, "tool_attachment"), ("syringe_adapter_grip", "z_slide", (-0.0110, -0.0170, t + 0.0950), front, "grasp"),
           ("plunger_screw", "plunger_holder", (0, NEEDLE_Y - 0.0135, t + 0.1540), front, "control"), ("cover_grip", "cover", (0, -0.0425, WINDOW[0] + 0.0090), front, "grasp"),
           ("injection_port", "base", (VALVE[0], VALVE[1], VALVE[2] + 0.0275), (0, 0, 0), "tool_attachment"), ("solvent_bottle", "base", (WASH_X, 0.1870, 0.1722), (0, 0, 0), "container_volume")]
    out += [(k, "base", (WASH_X, y, WASH_TOP), (0, 0, 0), "tool_attachment") for k, y in WASH_Y.items()]
    for k, p in DRAWERS.items():
        out.append((f"{k}_grip", k, (STACK_X, 0.0380, p + PANEL_H / 2), front, "grasp"))
        out += [(f"{k}_{w}_plate", k, (STACK_X, y, p + 0.0060), (0, 0, 0), "place_surface") for w, y in PLATE_Y.items()]
    out += [(f"tray_{k}_grip", f"tray_{k}", (STACK_X, y, TRAY_Z + TRAY_H / 2), (0, 0, 0), "grasp") for k, y in PLATE_Y.items()]
    out += [(f"tray_{k}_position_1", f"tray_{k}", (*hole(1, k), TRAY_Z + WELL_Z), (0, 0, 0), "sample_holder") for k in PLATE_Y]
    out += [("terminal_grip", "terminal", (*TERMINAL, 0.0150), (0, 0, 0), "grasp")] + [(k, "terminal", (TERMINAL[0] + x, TERMINAL[1] + y, T_TOP + 0.0008), (0, 0, 0), "control") for k, (x, y, _) in KEYS.items()]
    return out + [("jog_wheel_rim", "jog_wheel", (TERMINAL[0], WHEEL_Y, T_TOP + 0.0063), (0, 0, 0), "control"), ("select_button_top", "select_button", (TERMINAL[0], WHEEL_Y, T_TOP + 0.0140), (0, 0, 0), "control")]


def shifted_ring(x, y, *args):
    return [(kind, (c[0] + x, c[1] + y, c[2]), rpy, dims) for kind, c, rpy, dims in ring(*args)]


def collisions():
    t, along = TIP, (math.pi / 2, 0, 0)
    x0, x1 = STACK_X - STACK_W / 2, STACK_X + STACK_W / 2
    edges = [0.0040] + [z + e for z in DRAWERS.values() for e in (0.0025, 0.0525)] + [0.2000]
    b = [slab((-BEAM_X, BEAM_X), BEAM_Y, BEAM_Z)] + [s for x in LEGS for s in (slab((x - 0.0220, x + 0.0220), (0.0550, 0.1150), (0.0120, BEAM_Z[0])), slab((x - 0.0260, x + 0.0260), (0.0100, 0.2500), (0.0, 0.0120)))]
    b += [slab(s, (0.0460, 0.3000), (0.0, 0.2000)) for s in ((x0, x0 + 0.0210), (x1 - 0.0210, x1))] + [slab((x0 + 0.0210, x1 - 0.0210), (0.0460, 0.3000), e) for e in zip(edges[::2], edges[1::2])]
    b += [slab((x0 + 0.0210, x1 - 0.0210), (0.2940, 0.3000), (0.0040, 0.2000)), slab((x0 + 0.0030, x1 - 0.0030), (0.0500, 0.0900), (0.2000, BEAM_Z[0]))]
    vx, _, vz = VALVE
    b += [slab((vx - 0.0290, vx + 0.0290), (0.0480, 0.1500), (vz - 0.0350, BEAM_Z[0])), cyl((vx, 0.0192, vz), 0.0190, 0.0585, along), cyl((vx, -0.0230, vz), 0.0140, 0.0260, along)] + shifted_ring(vx, VALVE[1], 0.0045, 0.0030, vz + 0.0130, vz + 0.0275, 8)
    wx = WASH_X
    rows = sorted(WASH_Y.values())
    cuts = [-0.1380] + [y + s * 0.0035 for y in rows for s in (-1, 1)] + [-0.0440]
    b += [slab((wx - 0.0190, wx + 0.0190), c, (0.0900, WASH_TOP)) for c in zip(cuts[::2], cuts[1::2])]
    b += [slab(s, (y - 0.0035, y + 0.0035), (0.0900, WASH_TOP)) for y in rows for s in ((wx - 0.0190, wx - 0.0035), (wx + 0.0035, wx + 0.0190))]
    b += [slab((wx - 0.0190, wx + 0.0190), (-0.1380, -0.0440), (0.0800, 0.0900)), slab((wx - 0.0120, wx + 0.0120), (-0.0440, 0.0950), (0.0950, 0.1070)), slab((wx - 0.0120, wx + 0.0120), (0.0650, 0.0950), (0.1070, BEAM_Z[0])),
          cyl((wx, -0.1150, 0.0600), 0.0110, 0.0400), cyl((wx, -0.0670, 0.0600), 0.0110, 0.0400), slab((wx - 0.0320, wx + 0.0320), (0.0945, 0.2200), (0.1680, 0.1700)), cyl((wx, 0.1870, 0.2120), 0.0270, 0.0840), cyl((wx, 0.1870, 0.2680), 0.0150, 0.0280)]
    for name, (_, r, _) in CABLES.items():
        b += path_shapes(cable_path(name), r)
    b += [slab((-0.0170, 0.0530), (0.1600, 0.3000), (0.0, 0.0420)), cyl((0.1920, 0.3100, 0.0180), 0.0170, 0.0180, (0, math.pi / 2, 0))]
    car = [slab((-0.0450, 0.0450), (0.0450, 0.1250), (0.3110, 0.3190)), slab((-0.0360, 0.0360), (0.0470, 0.1230), (0.3750, 0.3810))] + [slab(sorted((s * 0.0290, s * 0.0360)), (0.0470, 0.1230), (0.3190, 0.3750)) for s in (-1, 1)]
    lo, hi = WINDOW
    y_arm = [slab((-0.0250, 0.0250), (0.0350, 0.3450), (0.3205, 0.3720)), slab((-0.0400, 0.0400), (0.0295, 0.0350), (HEAD_Z, TOP)), slab((-0.0400, 0.0400), (-0.0290, 0.0295), (TOP - 0.0080, TOP)), slab((-0.0290, 0.0290), (-0.0400, -0.0370), (hi, TOP)), slab((-0.0290, 0.0290), (-0.0400, -0.0370), (HEAD_Z, lo))]
    for s in (-1, 1):
        y_arm += [slab(sorted((s * 0.0370, s * 0.0400)), (-0.0290, 0.0295), (HEAD_Z, TOP)), slab(sorted((s * 0.0240, s * 0.0290)), (-0.0400, -0.0370), (lo, hi)),
                  ("box", (s * 0.0334, -0.0334, (HEAD_Z + TOP) / 2), (0, 0, s * math.pi / 4), (0.0150, 0.0030, TOP - HEAD_Z))]
    sl = [slab((-0.0300, 0.0300), (0.0060, 0.0120), (t + 0.0540, t + 0.2250)), slab((-0.0170, 0.0170), (-0.0085, 0.0060), (t + 0.0600, t + 0.1285)), cyl((-0.0110, -0.0125, t + 0.0950), 0.0055, 0.0090, along)]
    sl += [slab(sorted((s * 0.0300, s * 0.0275)), (-0.0120, 0.0060), (t + 0.0600, t + 0.2100)) for s in (-1, 1)]
    offset = lambda shapes, d: [(k, tuple(a + e for a, e in zip(c, d)), rpy, dims) for k, c, rpy, dims in shapes]
    sc = syringe.collisions()
    sl += offset(sc["barrel"], (0, NEEDLE_Y, t))
    guide_c = shifted_ring(0, NEEDLE_Y, 0.0052, 0.0042, GUIDE_Z, GUIDE_Z + 0.0090, 8) + [cyl((s * 0.0220, -0.0020, (GUIDE_Z + TIP + 0.1310) / 2), 0.0018, TIP + 0.1190 - GUIDE_Z) for s in (-1, 1)]
    guide_c += [("box", (s * 0.0145, -0.0090, GUIDE_Z + 0.0055), (0, 0, s * math.atan2(0.0130, 0.0220)), (0.0220, 0.0050, 0.0050)) for s in (-1, 1)]
    hold = [slab((-0.0105, 0.0105), (NEEDLE_Y - 0.0090, 0.0040), (t + 0.1437, t + 0.1670)), slab((-0.0105, 0.0105), (NEEDLE_Y + 0.0050, 0.0040), (t + 0.1362, t + 0.1437)), cyl((0, NEEDLE_Y - 0.0110, t + 0.1540), 0.0040, 0.0050, along)] + offset(sc["plunger"], (0, NEEDLE_Y, t + syringe.ZERO_Z))
    out = {"base": b, "x_carriage": car, "y_arm": y_arm, "z_slide": sl, "needle_guide": guide_c, "plunger_holder": hold, "cover": [slab((-0.0255, 0.0255), (-0.0366, -0.0352), (lo - 0.0050, hi + 0.0050))]}
    for k, p in DRAWERS.items():
        half = STACK_W / 2 - 0.0060
        out[k] = [slab((STACK_X - half, STACK_X + half), (0.0380, 0.0455), (p, p + PANEL_H)), slab((STACK_X - 0.0690, STACK_X + 0.0690), (0.0455, 0.2880), (p + 0.0046, p + 0.0060)), slab((STACK_X - 0.0150, STACK_X + 0.0150), (0.2866, 0.2880), (p + 0.0060, p + 0.0240))]
        out[k] += [slab(sorted((STACK_X + s * 0.0690, STACK_X + s * 0.0675)), (0.0455, 0.2880), (p + 0.0060, p + 0.0180)) for s in (-1, 1)] + [cyl((STACK_X + s * 0.0780, 0.0365, p + 0.0150), 0.0065, 0.0030, along) for s in (-1, 1)]
    for k, y in PLATE_Y.items():
        out[f"tray_{k}"] = [slab((STACK_X - 0.0630, STACK_X + 0.0630), (y - 0.0420, y + 0.0420), (TRAY_Z, TRAY_Z + WELL_Z))] + offset(grid_bars(6, 9, PITCH, HOLE_R, 0.0635, 0.0425, TRAY_Z + WELL_Z, TRAY_Z + TRAY_H), (STACK_X, y, 0))
    tx, ty = TERMINAL
    out["terminal"] = [slab((tx - 0.0525, tx + 0.0525), (ty - 0.0825, ty + 0.0825), (0.0, T_TOP))]
    out["terminal"] += path_shapes(spline(TERMINAL_LEAD), 0.0018)
    u = -COIL_D * math.cos(COIL_TILT) + Vector((0, 0, math.sin(COIL_TILT)))
    out["terminal_cable"] = path_shapes([COIL_P + u * 0.0400, COIL_P + u * 0.2580], 0.0077)
    out["jog_wheel"] = shifted_ring(tx, WHEEL_Y, 0.0209, 0.0060, T_TOP + 0.0003, T_TOP + 0.0125, 16)
    out["select_button"] = [cyl((tx, WHEEL_Y, T_TOP + 0.0080), 0.0072, 0.0120)]
    return out


def local(origin, shapes):
    return [(kind, tuple(a - b for a, b in zip(c, origin)), rpy, dims) for kind, c, rpy, dims in shapes]


def sweeps():
    steps = lambda lo, hi, n: [lo + (hi - lo) * i / n for i in range(n + 1)]
    out = [dict(x_carriage=x, y_arm=y) for y in (0, Y_TRAVEL) for x in steps(-X_RANGE, X_RANGE, 34)] + [dict(y_arm=y) for y in steps(0, Y_TRAVEL, 8)]
    out += [dict(x_carriage=x, drawer_top=DRAWER_TRAVEL, y_arm=y) for x in steps(-X_RANGE, 0, 10) for y in (0.0, 0.1700)]                              # over the open top drawer
    out += [dict(z_slide=z, plunger_holder=p) for z in steps(0, Z_TRAVEL, 10) for p in (0, syringe.SCALE_L)] + [dict(needle_guide=g, plunger_holder=0.02) for g in steps(0, GUIDE_STROKE, 8)] + [dict(cover=c) for c in steps(0, 0.19, 8)]
    for k in DRAWERS:
        out += [{k: d} for d in steps(0, DRAWER_TRAVEL, 12)]
    out += [{"drawer_top": DRAWER_TRAVEL, f"tray_{k}": z, "x_carriage": 0.2} for k in PLATE_Y for z in steps(0, 0.06, 6)]
    # needle at work: guide on the target, needle going on through it
    wash_q = GUIDE_Z - WASH_TOP - 0.0002
    port_q = GUIDE_Z - VALVE[2] - 0.0275 - 0.0002
    for y in WASH_Y.values():
        out += [dict(x_carriage=WASH_X, y_arm=NEEDLE_Y - y, z_slide=wash_q * f) for f in (0.5, 1)] + [dict(x_carriage=WASH_X, y_arm=NEEDLE_Y - y, z_slide=wash_q + g, needle_guide=g) for g in steps(0, GUIDE_STROKE, 5)]
    out += [dict(x_carriage=VALVE[0], y_arm=NEEDLE_Y - VALVE[1], z_slide=port_q * f) for f in steps(0, 1, 4)]
    for where in PLATE_Y:
        for n in (1, 9, 46, 54):
            x, y = hole(n, where)
            out.append(dict(x_carriage=x, y_arm=NEEDLE_Y - (y - DRAWER_TRAVEL), drawer_top=DRAWER_TRAVEL, z_slide=GUIDE_Z - TRAY_Z - WELL_Z - 0.0332))
            out.append(dict(x_carriage=x, y_arm=NEEDLE_Y - (y - DRAWER_TRAVEL), drawer_bottom=DRAWER_TRAVEL, z_slide=0.1330))
    out += [dict(terminal=q) for q in steps(0, TERMINAL_LIFT, 10)]
    return out + [dict(terminal=TERMINAL_LIFT, jog_wheel=a, select_button=p) for a in steps(0, math.pi, 6) for p in (0, PRESS)]


def build():
    parts = {"base": base(), "x_carriage": carriage(), "y_arm": arm(), "z_slide": slide(), "needle_guide": guide(), "plunger_holder": holder(), "cover": cover(), **{k: drawer(p) for k, p in DRAWERS.items()},
             **{f"tray_{k}": tray(k) for k in PLATE_Y}, "terminal": terminal(), "terminal_cable": coil(), "jog_wheel": wheel(), "select_button": [("board", rod(TERMINAL[0], WHEEL_Y, 0.0074, T_TOP + 0.0020, T_TOP + 0.0140, 0.0006, 40), True)]}
    for link, plist in parts.items():
        moved(plist, tuple(-a for a in ORIGIN[link]))
    joints = {k: (j[0], j[1], tuple(a - b for a, b in zip(ORIGIN[k], ORIGIN[j[0]])), *j[2:]) for k, j in JOINTS.items()}
    shapes = {k: local(ORIGIN[k], v) for k, v in collisions().items()}
    located = [(n, link, tuple(a - b for a, b in zip(p, ORIGIN[link])), rpy, purpose) for n, link, p, rpy, purpose in frames()]
    vials = Pieces("2 ml screw vial with cap", vial_body() + vial_cap(), [cyl((0, 0, 0.0116), 0.0058, 0.0232), cyl((0, 0, 0.0247), 0.0042, 0.0030), cyl((0, 0, 0.02935), 0.0056, 0.0063)],
                   [[*hole(n, "front"), TRAY_Z + WELL_Z + 0.0002, 0, 0, 0, 1] for n in VIALS], [f"front_{n}" for n in VIALS], carrier="tray_front")
    return Model(SLUG, parts, joints, located, shapes, sweeps(), CONTACTS, vials, MIMIC)


def write_vial(folder):
    """vial.urdf: one vial whose cap turns and lifts off."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    shift = 0.0262
    model = Model(f"{SLUG}_vial", {"body": vial_body(), "cap_lift": [("print", lathe([(0, 0.0315 - shift), (0.0012, 0.0315 - shift), (0.0012, 0.0317 - shift), (0, 0.0317 - shift)], seg=16), True)], "cap": moved(vial_cap(), (0, 0, -shift))},
                  {"cap_lift": ("body", "prismatic", (0, 0, shift), Z, 0.0, 0.0500, 0.0500), "cap": ("cap_lift", "continuous", (0, 0, 0), Z, None, None, 0.0)},
                  [("body_grip", "body", (0, 0, 0.0120), (0, 0, 0), "grasp"), ("cap_grip", "cap", (0, 0, 0.0030), (0, 0, 0), "grasp"), ("contents_volume", "body", (0, 0, 0.0115), (0, 0, 0), "container_volume")],
                  {"body": ring(0.0058, 0.0010, 0.0012, 0.0225, 12) + [cyl((0, 0, 0.0006), 0.0058, 0.0012)] + ring(0.0040, 0.0010, 0.0225, 0.0318, 8), "cap_lift": [], "cap": ring(0.0056, 0.0010, 0, 0.0056, 12) + [cyl((0, 0, 0.0060), 0.0056, 0.0006)]}, [])
    objs, masses = build_scene(model)
    export_glbs(objs, folder)
    (folder / "vial.urdf").write_text(urdf(model, masses), encoding="utf-8")
    print("VIAL", {k: round(m[0], 5) for k, m in masses.items()})


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    run(build())
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    write_vial(Path(args[args.index("--out") + 1]) if "--out" in args else ROOT / "objects" / "laboratory" / SLUG)


if __name__ == "__main__":
    main()
