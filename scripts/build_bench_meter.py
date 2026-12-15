"""Build object #184, the bench meter with electrode arm, in objects/laboratory/bench_meter/.

    blender --background --factory-startup --python scripts/build_bench_meter.py

See laboratory_model.py for the outputs and options. All dimensions are metres. The origin is the centre of the
housing at the support surface; the electrode arm stands on its right side. Two parallelograms keep the probe
holder level: the elbow bracket and the probe holder turn back by the angle of the arm below them (mimic joints).
The cables stay connected in every pose: they cross each pivot on its axis, lie around the column of the arm, and the
loop above each probe follows its lift at half the distance (mimic joints).
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from laboratory_model import ALONG_NEG_Y, Model, box, cut, cyl, finish, glyphs, lathe, path_shapes, ring, rounded_box, run, spline, tube  # noqa: E402

X, Z = (1, 0, 0), (0, 0, 1)
ALONG_X = Matrix.Rotation(math.pi / 2, 4, "Y")         # local Z -> +X
W, D = 0.160, 0.231
FRONT, CREST = (-D / 2, 0.0280), (0.0830, 0.0940)      # (y, z) ends of the sloped face
SLOPE = math.atan2(CREST[1] - FRONT[1], CREST[0] - FRONT[0])
FACE = Matrix.Translation((0, *FRONT)) @ Matrix.Rotation(SLOPE, 4, "X")        # x across, y up the slope, z outward

# electrode arm in the zero pose, (y, z) in the plane x = ARM_X
ARM_X = 0.1200
SHOULDER = (0.0875, 0.0500)
L1, L2, LEAN, DROP = 0.2000, 0.1900, math.radians(10), math.radians(40)
ELBOW = (SHOULDER[0] + L1 * math.sin(LEAN), SHOULDER[1] + L1 * math.cos(LEAN))
BRACKET = (-0.0140, 0.0260)                            # lower to upper pivot of the elbow bracket
UPPER = (-L2 * math.cos(DROP), -L2 * math.sin(DROP))   # from the upper pivot to the probe holder
SEAT = -0.0120                                         # top of the holder plate below its pivot
PROBES = {"ph_probe": (-0.0140, -0.0400), "ec_probe": (0.0140, -0.0400), "temperature_probe": (0, -0.0640)}
PROBE_L, LIFT = 0.1200, 0.1400
KEYS_Y, SOFT_Y, KEY_DX = 0.0330, 0.0520, 0.0290
KEY_X = [(i - 1.5) * KEY_DX for i in range(4)]
KEY_NAMES = ("cal", "mode", "setup", "help")


# cables: across the arm (x from the arm plane), at the probe holder, and their loops above the probes
CABLE_R, SLEEVE_R = 0.0012, 0.0022
CABLE_X = {"ph_probe": -0.0176, "ec_probe": 0.0186, "temperature_probe": -0.0146}
CABLE_MAT = {"ph_probe": "dark", "ec_probe": "grey", "temperature_probe": "dark"}
CABLE_FOOT = {"ph_probe": (CABLE_X["ph_probe"], 0, 0), "ec_probe": (CABLE_X["ec_probe"], 0, 0), "temperature_probe": (0, -0.0235, 0.0120)}      # lower end of the standing strand
CAP_TOP = {"ph_probe": 0.0590, "ec_probe": 0.0590, "temperature_probe": 0.0540}                         # cable outlet above the seat
LOOP_H = {"ph_probe": 0.0850, "ec_probe": 0.0850, "temperature_probe": 0.0880}                          # outlet to the start of the bend
COIL_R, COIL_Z = 0.0160, 0.0195                        # turn of the cables around the column
LOOPS = {k: k.replace("_probe", "_cable_loop") for k in PROBES}


def loop_origin(k):
    (px, py), (fx, fy, _) = PROBES[k], CABLE_FOOT[k]
    return ((px + fx) / 2, (py + fy) / 2, SEAT + CAP_TOP[k] + LOOP_H[k])


def loop_path(k):
    """Bend above a probe with two straight ends that slide over the strands of the probe and the holder."""
    (px, py), (cx, cy, _) = PROBES[k], loop_origin(k)
    half = Vector((px - cx, py - cy, 0))
    arc = [half * math.cos(math.pi * i / 24) + Vector((0, 0, half.length * math.sin(math.pi * i / 24))) for i in range(25)]
    return [half - Vector((0, 0, LOOP_H[k] - 0.0155))] + arc + [-half - Vector((0, 0, LIFT / 2 + 0.0020))]


def guide_discs(pivots):
    """Cable guides on the axis of a pivot; the cables of both links end inside."""
    return [("dark", disc(*lim, 0.0050, y, z), True) for y, z in pivots for lim in ((-0.0196, -0.0120), (0.0150, 0.0206))]


def arm_cables(y, z):
    """The three cables along an arm, with two clips."""
    out = [(CABLE_MAT[k], tube([(x, y * i / 8, z * i / 8) for i in range(9)], CABLE_R), True) for k, x in CABLE_X.items()]
    m = Matrix.Rotation(math.atan2(-y, z), 4, "X")
    for f in (0.3, 0.7):
        c = f * math.hypot(y, z)
        out += [("dark", box(((a + b) / 2, 0, c), (b - a, 0.0070, 0.0060), 0.0006, m), True) for a, b in ((-0.0196, -0.0068), (0.0068, 0.0206))]
    return out


def base_cables():
    """From the shoulder pivot down into the sleeve that lies around the column."""
    at = lambda deg, z: (COIL_R * math.cos(math.radians(deg)), COIL_R * math.sin(math.radians(deg)), z)
    out = [("dark", lathe([(COIL_R + SLEEVE_R * math.cos(2 * math.pi * i / 16), COIL_Z + SLEEVE_R * math.sin(2 * math.pi * i / 16)) for i in range(16)], seg=64), True)]
    for k, x in CABLE_X.items():
        a = 0 if x > 0 else 180
        out.append((CABLE_MAT[k], tube(spline([(x, 0, SHOULDER[1]), (x, 0, SHOULDER[1] - 0.0120), (x * 0.97, -0.0035 * (1 if x < 0 else -1), 0.0280), at(a + 35, COIL_Z + 0.0016), at(a + 60, COIL_Z)]), CABLE_R), True))
    return out


def holder_cables():
    out = guide_discs([(0, 0)])
    for k, (x, y, z) in CABLE_FOOT.items():
        out.append((CABLE_MAT[k], tube([(x, y, z), (x, y, loop_origin(k)[2])], CABLE_R), True))
    x = CABLE_X["temperature_probe"]
    return out + [("dark", tube(spline([(x, 0, 0), (x, -0.0080, 0), (x + 0.0006, -0.0180, 0.0020), (-0.0070, -0.0232, 0.0040), (-0.0005, -0.0235, 0.0080), CABLE_FOOT["temperature_probe"]]), CABLE_R), True)]


def rear_paths():
    """{name: (material, radius, path)} of the cables behind the housing."""
    y, x0 = SHOULDER[0], ARM_X
    end = (0.0550, 0.1360, 0.0300)
    out = {"sleeve": ("dark", SLEEVE_R, spline([(x0, y + COIL_R, COIL_Z), (x0 - 0.0080, y + COIL_R + 0.0001, COIL_Z), (0.0960, 0.1105, 0.0197), (0.0780, 0.1250, 0.0220), end]))}
    plugs = {n: (x, z) for n, x, z, *_ in INPUTS}
    for k, name, dz in (("ph_probe", "ph_input", -0.0012), ("ec_probe", "ec_input", 0.0012), ("temperature_probe", "temperature_input", 0.0)):
        x, z = plugs[name]
        out[name] = (CABLE_MAT[k], CABLE_R, spline([(end[0] + 0.0040, end[1] - 0.0015, end[2] - 0.0010 + dz), (end[0] - 0.0080, 0.1420, 0.0320 + 3 * dz), (x + 0.0160, 0.1560, 0.0440 + 2 * dz), (x + 0.0010, 0.1540, z - 0.0020), (x, 0.1440, z), (x, 0.1340, z)]))
    x, z = plugs["power_input"]
    out["power_input"] = ("dark", 0.0015, spline([(x, 0.1260, z), (x, 0.1380, z), (x + 0.0020, 0.1540, 0.0440), (x + 0.0080, 0.1640, 0.0180), (x + 0.0140, 0.1760, 0.0120), (x + 0.0150, 0.1880, 0.0120)]))
    return out


def rear_cables():
    """Cables, plugs and the power adapter on the table behind the housing."""
    out = [(mat, tube(path, r), True) for mat, r, path in rear_paths().values()]
    for name, r, length, mat in (("ph_input", 0.0074, 0.0220, "steel"), ("ec_input", 0.0082, 0.0200, "dark"), ("temperature_input", 0.0046, 0.0180, "dark"), ("power_input", 0.0056, 0.0160, "dark")):
        x, z = next((x, z) for n, x, z, *_ in INPUTS if n == name)
        y0 = rear_y(z) + 0.0010
        m = Matrix.Translation((x, y0, z)) @ ALONG_NEG_Y.inverted()
        out += [(mat, lathe([(0, 0), (r, 0), (r, length - 0.0060), (r * 0.8, length - 0.0050), (r * 0.8, length), (0, length)], m, seg=32), True), ("dark", lathe([(0, length - 0.0005), (0.0032, length - 0.0005), (0.0020, length + 0.0110), (0, length + 0.0110)], m, seg=20), True)]
    a, b = rear_paths()["sleeve"][2][-3], rear_paths()["sleeve"][2][-1]
    out.append(("dark", tube([a, b + (b - a) * 0.6], 0.0031), True))
    x, (y0, y1) = 0.0750, (0.1850, 0.2450)
    out += [("dark", box((x, (y0 + y1) / 2, 0.0170), (0.0440, y1 - y0, 0.0340), 0.0030), True), ("print", box((x, (y0 + y1) / 2, 0.03406), (0.0300, 0.0360, 0.0001)), False)]
    return out + [("steel", lathe([(0, 0), (0.0020, 0), (0.0020, 0.0180), (0.0014, 0.0190), (0, 0.0190)], Matrix.Translation((x + s * 0.0095, y1 - 0.0005, 0.0170)) @ ALONG_NEG_Y.inverted(), seg=20), True) for s in (-1, 1)]


def on_face(x, y, z=0.0):
    return tuple(FACE @ Vector((x, y, z)))


def label(body, x, y, size, z):
    bm = glyphs(body, size)
    bm.transform(FACE @ Matrix.Translation((x, y, z)))
    return bm


def pad(x, y, w, h, rad, z0, z1):
    """Thin rounded plate on the sloped face."""
    bm = rounded_box([(w / 2, h / 2, rad, z0), (w / 2, h / 2, rad, z1 - 0.0002), (w / 2 - 0.0002, h / 2 - 0.0002, rad - 0.0002, z1)])
    bm.transform(FACE @ Matrix.Translation((x, y, 0)))
    return bm


def prism(outline, width, bevel):
    """(y, z) outline extruded along X, with rounded edges."""
    bm = bmesh.new()
    a, b = ([bm.verts.new((x, y, z)) for y, z in outline] for x in (-width / 2, width / 2))
    bm.faces.new(a)
    bm.faces.new(b)
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=4, affect="EDGES", profile=0.5)
    return finish(bm)


def disc(x0, x1, r, y, z, edge=0.0004):
    """Round part with its axis along X."""
    return lathe([(0, x0), (r - edge, x0), (r, x0 + edge), (r, x1 - edge), (r - edge, x1), (0, x1)], Matrix.Translation((0, y, z)) @ ALONG_X, seg=40)


def housing():
    outline = [(FRONT[0] + 0.0030, 0.0030), FRONT, CREST, (0.0980, 0.0930), (D / 2, 0.0030), (0.0720, 0.0030), (0.0600, 0.0600), (-0.0740, 0.0150), (-0.0840, 0.0030)]
    out = [("board", prism(outline, W, 0.0030), True)]
    for sx in (-1, 1):
        for y in (-0.0960, 0.0950):
            out.append(("dark", lathe([(0, 0), (0.0055, 0), (0.0060, 0.0005), (0.0060, 0.0034), (0, 0.0034)], Matrix.Translation((sx * 0.0640, y, 0)), seg=32), True))
    # screen: dark glass with printed content
    y0, y1 = 0.0670, 0.1850
    mid = (y0 + y1) / 2
    out += [("grey", pad(0, mid, 0.0960, y1 - y0 + 0.0050, 0.0040, -0.0010, 0.0005), True), ("dark", pad(0, mid, 0.0900, y1 - y0, 0.0020, -0.0010, 0.0008), True)]
    top = 0.00086
    for body, x, y, size in (("7.00", -0.0060, 0.1590, 0.0210), ("pH", 0.0300, 0.1545, 0.0090), ("25.0 °C", 0.0240, 0.1390, 0.0060), ("1413", -0.0060, 0.1130, 0.0210), ("µS/cm", 0.0310, 0.1085, 0.0075),
                             ("25.0 °C", 0.0240, 0.0930, 0.0060), ("1", -0.0390, 0.1780, 0.0050), ("2", -0.0390, 0.1300, 0.0050)):
        out.append(("print", label(body, x, y, size, top), False))
    for x, body in zip(KEY_X, ("Display", "Log", "Hold", "Channel")):
        out.append(("print", label(body, x * 0.75, 0.0725, 0.0042, top), False))
    for y in (0.0790, 0.1335):
        out.append(("print", box((0, y, top), (0.0840, 0.0004, 0.00002), 0, FACE), False))
    # touch keys
    for x, body in zip(KEY_X, KEY_NAMES):
        out += [("grey", pad(x, SOFT_Y, 0.0220, 0.0130, 0.0030, -0.0010, 0.0005), True), ("print", disc_on_face(x, SOFT_Y, 0.0016, 0.00056), False),
                ("accent", pad(x, KEYS_Y, 0.0220, 0.0130, 0.0030, -0.0010, 0.0005), True), ("print", label(body.upper(), x, KEYS_Y, 0.0048, 0.00056), False)]
    out.append(("dark", label("pH  ·  ISE  ·  EC", 0, 0.0155, 0.0060, 0.00005), False))
    return out


def disc_on_face(x, y, r, z):
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=24, radius=r)
    bm.transform(FACE @ Matrix.Translation((x, y, z)))
    return bm


# rear connectors: name, x, z, radius, length, material
INPUTS = (("ph_input", -0.0560, 0.0600, 0.0065, 0.0110, "steel"), ("reference_input", -0.0350, 0.0600, 0.0030, 0.0040, "dark"), ("ec_input", -0.0140, 0.0600, 0.0075, 0.0050, "dark"),
          ("temperature_input", 0.0060, 0.0600, 0.0040, 0.0050, "dark"), ("power_input", 0.0600, 0.0600, 0.0050, 0.0040, "dark"))


def rear_y(z):
    return 0.0980 + (D / 2 - 0.0980) * (0.0930 - z) / 0.0900


def connectors():
    out = []
    for _, x, z, r, length, mat in INPUTS:
        m = Matrix.Translation((x, rear_y(z) - 0.0020, z)) @ ALONG_NEG_Y.inverted()
        end = min(length + 0.0020, D / 2 - rear_y(z) + 0.0020)
        out.append((mat, lathe([(0, 0), (r, 0), (r, end - 0.0004), (r - 0.0004, end), (r * 0.7, end), (r * 0.7, 0.0025), (r * 0.25, 0.0025), (r * 0.25, end - 0.0010), (0, end - 0.0010)], m, seg=32), True))
    for x, w, h in ((0.0260, 0.0120, 0.0110), (0.0260, 0.0310, 0.0125)):
        z = 0.0600 if w < 0.02 else 0.0330
        out.append(("grey" if w > 0.02 else "dark", box((x, rear_y(z), z), (w, 0.0050, h), 0.0008), True))
    return out


def foot():
    """Bracket on the right side of the housing with the pivot pin of the arm."""
    y = SHOULDER[0]
    return [("steel", box((W / 2 + 0.0007, y, 0.0240), (0.0020, 0.0360, 0.0400), 0.0004), True),
            ("steel", box(((W / 2 + 0.1400) / 2, y, 0.0052), (0.1400 - W / 2, 0.0360, 0.0024), 0.0004), True),
            ("dark", lathe([(0, 0), (0.0095, 0), (0.0100, 0.0005), (0.0100, 0.0042), (0, 0.0042)], Matrix.Translation((ARM_X + 0.0080, y, 0)), seg=32), True),
            ("dark", lathe([(0, 0.0062), (0.0150, 0.0062), (0.0150, 0.0120), (0.0140, 0.0130), (0, 0.0130)], Matrix.Translation((ARM_X, y, 0)), seg=48), True),
            ("steel", lathe([(0, 0.0128), (0.0040, 0.0128), (0.0040, 0.0275), (0.0035, 0.0280), (0, 0.0280)], Matrix.Translation((ARM_X, y, 0)), seg=32), True)]


def arm(y, z):
    """Closed arm from its pivot (0, 0) to the pivot (y, z); it covers the second bar of the parallelogram."""
    length, angle = math.hypot(y, z), math.atan2(-y, z)       # angle about X that turns +Z toward (y, z)
    m = Matrix.Rotation(angle, 4, "X")
    out = [("board", box((0, 0, length / 2), (0.0140, 0.0160, length - 0.0060), 0.0020, m), True)]
    for c in (0, length):
        out.append(("board", finish(disc(-0.0070, 0.0070, 0.0085, 0, c), m), True))
    for sx in (-1, 1):
        out.append(("grey", box((sx * 0.0070, 0, length / 2), (0.0006, 0.0060, length - 0.0440), 0.0002, m), False))
    return out


def arm_collision(y, z):
    length, angle = math.hypot(y, z), math.atan2(-y, z)
    return [("box", (0, y / 2, z / 2), (angle, 0, 0), (0.0140, 0.0170, length + 0.0120))]


def cheeks(outline, pivots, knob=True):
    """Two side plates around the arms with a bolt head at each pivot."""
    out = []
    for sx in (-1, 1):
        bm = prism(outline, 0.0030, 0.0007)
        bm.transform(Matrix.Translation((sx * 0.0095, 0, 0)))
        out.append(("board", bm, True))
        for y, z in pivots:
            out.append(("dark", disc(*sorted((sx * 0.0108, sx * (0.0160 if knob and sx > 0 else 0.0126))), 0.0060, y, z), True))
    return out


def capsule(a, b, r, n=10):
    """(y, z) outline around two pivots."""
    base = math.atan2(b[1] - a[1], b[0] - a[0])
    return [(c[0] + r * math.cos(base + start + math.pi * i / n), c[1] + r * math.sin(base + start + math.pi * i / n))
            for c, start in ((b, -math.pi / 2), (a, math.pi / 2)) for i in range(n + 1)]


def holder():
    plate = rounded_box([(0.0252, 0.0312, 0.0090, SEAT - 0.0120), (0.0260, 0.0320, 0.0098, SEAT - 0.0112), (0.0260, 0.0320, 0.0098, SEAT - 0.0008), (0.0252, 0.0312, 0.0090, SEAT)])
    plate.transform(Matrix.Translation((0, -0.0460, 0)))
    for name, (x, y) in PROBES.items():
        r = 0.0030 if name == "temperature_probe" else 0.0064
        plate = cut(plate, lathe([(0, SEAT - 0.0200), (r, SEAT - 0.0200), (r, SEAT + 0.0100), (0, SEAT + 0.0100)], Matrix.Translation((x, y, 0)), seg=48))
    out = [("board", plate, True), ("board", box((0, -0.0160, -0.0075), (0.0220, 0.0050, 0.0330), 0.0010), True)]
    return out + cheeks([(0.0085, -0.0080), (0.0085, 0.0080), (-0.0170, 0.0090), (-0.0170, -0.0235), (-0.0080, -0.0235)], [(0, 0)])


def probe(kind):
    """Probe in its holder: the origin is the underside of the cap, which rests on the plate."""
    if kind == "temperature_probe":
        stem = ("steel", lathe([(0, -PROBE_L), (0.0008, -PROBE_L + 0.0002), (0.0020, -PROBE_L + 0.0040), (0.0020, 0.0010), (0, 0.0010)], seg=32), True)
        r, top, cap = 0.0050, 0.0400, "grey"
        body = [stem]
    elif kind == "ph_probe":
        bulb = [(0.0050 * math.cos(a), -PROBE_L + 0.0050 - 0.0050 * math.sin(a)) for a in (math.radians(90 - 10 * i) for i in range(9))]
        inner = [(0.0042 * math.cos(a), -PROBE_L + 0.0050 - 0.0042 * math.sin(a)) for a in (math.radians(90 - 10 * i) for i in range(9))]
        body = [("glass", lathe([(0, -PROBE_L)] + bulb[1:] + [(0.0046, -PROBE_L + 0.0080), (0.0060, -PROBE_L + 0.0120), (0.0060, 0.0010), (0.0050, 0.0010), (0.0050, -PROBE_L + 0.0125), (0.0038, -PROBE_L + 0.0084)]
                                + inner[:0:-1] + [(0, -PROBE_L + 0.0008)], seg=48), True),
                ("ptfe", lathe([(0, -PROBE_L + 0.0100), (0.0015, -PROBE_L + 0.0100), (0.0015, 0.0010), (0, 0.0010)], seg=24), True)]
        r, top, cap = 0.0080, 0.0450, "accent"
    else:
        body = [("dark", lathe([(0, -PROBE_L), (0.0050, -PROBE_L), (0.0060, -PROBE_L + 0.0010), (0.0060, 0.0010), (0, 0.0010)], seg=48), True)]
        for i in range(4):
            z = -PROBE_L + 0.0100 + 0.0070 * i
            body.append(("steel", lathe([(0.0058, z), (0.0061, z), (0.0061, z + 0.0020), (0.0058, z + 0.0020)], seg=48), True))
        r, top, cap = 0.0080, 0.0450, "grey"
    return body + [(cap, lathe([(0, 0.0002), (r - 0.0004, 0.0002), (r, 0.0006), (r, top - 0.0100), (r - 0.0012, top - 0.0020), (r - 0.0025, top), (0, top)], seg=48), True),
                   ("dark", lathe([(0, top - 0.0005), (0.0030, top - 0.0005), (0.0022, top + 0.0130), (0.0016, top + 0.0140), (0, top + 0.0140)], seg=24), True)]


def cables():
    """{link: cable parts}, each in its link frame."""
    out = {"body": rear_cables(), "arm_base": base_cables() + guide_discs([(0, SHOULDER[1])]), "lower_arm": arm_cables(ELBOW[0] - SHOULDER[0], ELBOW[1] - SHOULDER[1]),
           "elbow_bracket": guide_discs([(0, 0), BRACKET]) + [(CABLE_MAT[k], tube([(x, 0, 0), (x, *BRACKET)], CABLE_R), True) for k, x in CABLE_X.items()],
           "upper_arm": arm_cables(*UPPER), "probe_holder": holder_cables()}
    out |= {k: [(CABLE_MAT[k], tube([(0, 0, CAP_TOP[k] - 0.0020), (0, 0, CAP_TOP[k] + 0.0165)], CABLE_R), True)] for k in PROBES}
    return out | {v: [(CABLE_MAT[k], tube(loop_path(k), CABLE_R + 0.00005), True)] for k, v in LOOPS.items()}


def parts():
    """{link: [(material, bmesh, has_mass)]}, each in its link frame."""
    out = plain_parts()
    for link, plist in cables().items():
        out[link] = out.get(link, []) + plist
    return out


def plain_parts():
    top = SHOULDER[1]
    base = [("board", lathe([(0, 0.0345), (0.0125, 0.0345), (0.0135, 0.0330), (0.0135, 0.0139), (0.0130, 0.0134), (0.0042, 0.0134), (0.0042, 0.0290), (0, 0.0290)], seg=48), True)]
    base += cheeks([(-0.0080, 0.0340), (0.0080, 0.0340), *[(0.0085 * math.cos(math.pi * i / 10), top + 0.0085 * math.sin(math.pi * i / 10)) for i in range(11)]], [(0, top)])
    return {"body": housing() + connectors() + foot(), "arm_base": base, "lower_arm": arm(ELBOW[0] - SHOULDER[0], ELBOW[1] - SHOULDER[1]),
            "elbow_bracket": cheeks(capsule((0, 0), BRACKET, 0.0085), [(0, 0), BRACKET]), "upper_arm": arm(*UPPER), "probe_holder": holder(), **{k: probe(k) for k in PROBES}}


# child: parent, type, origin, axis, lower, upper, inspection position
JOINTS = {"arm_base": ("body", "revolute", (ARM_X, SHOULDER[0], 0), Z, -1.571, 1.571, 1.2),
          "lower_arm": ("arm_base", "revolute", (0, 0, SHOULDER[1]), X, -0.436, 0.611, 0.2),
          "elbow_bracket": ("lower_arm", "revolute", (0, ELBOW[0] - SHOULDER[0], ELBOW[1] - SHOULDER[1]), X, -0.611, 0.436, None),
          "upper_arm": ("elbow_bracket", "revolute", (0, *BRACKET), (-1, 0, 0), -0.175, 1.047, 0.8),
          "probe_holder": ("upper_arm", "revolute", (0, *UPPER), (-1, 0, 0), -1.047, 0.175, None),
          **{k: ("probe_holder", "prismatic", (x, y, SEAT), Z, 0.0, LIFT, LIFT if k == "ph_probe" else 0.0) for k, (x, y) in PROBES.items()},
          **{v: ("probe_holder", "prismatic", loop_origin(k), Z, 0.0, LIFT / 2, None) for k, v in LOOPS.items()}}
MIMIC = {"elbow_bracket": ("lower_arm", -1.0), "probe_holder": ("upper_arm", -1.0), **{v: (k, 0.5) for k, v in LOOPS.items()}}
# the cables of neighbouring links meet on the axis between them, and the ends of a loop slide over its strands
CONTACTS = {frozenset(p) for p in (("body", "arm_base"), ("arm_base", "lower_arm"), ("lower_arm", "elbow_bracket"), ("elbow_bracket", "upper_arm"), ("upper_arm", "probe_holder"))}
CONTACTS |= {frozenset(p) for k, v in LOOPS.items() for p in ((v, k), (v, "probe_holder"))}
# name, link, origin, rpy, purpose
FRAMES = ([(f"soft_key_{i + 1}", "body", on_face(x, SOFT_Y, 0.0005), (SLOPE, 0, 0), "control") for i, x in enumerate(KEY_X)]
          + [(f"{n}_key", "body", on_face(x, KEYS_Y, 0.0005), (SLOPE, 0, 0), "control") for n, x in zip(KEY_NAMES, KEY_X)]
          + [(n, "body", (x, min(rear_y(z) + length, D / 2), z), (-math.pi / 2, 0, 0), "tool_attachment") for n, x, z, _, length, _ in INPUTS]
          + [("holder_grip", "probe_holder", (0, -0.0780, SEAT - 0.0060), (math.pi / 2, 0, 0), "grasp")]
          + [(f"{k}_grip", k, (0, 0, 0.0200), (0, 0, 0), "grasp") for k in PROBES]
          + [(f"{k}_tip", k, (0, 0, -PROBE_L), (math.pi, 0, 0), "sensor_tip") for k in PROBES])


def collisions():
    t, length = 0.0240, math.hypot(CREST[0] - FRONT[0], CREST[1] - FRONT[1])
    y = SHOULDER[0]
    body = [("box", on_face(0, length / 2, 0.0005 - t / 2), (SLOPE, 0, 0), (W, length, t)), ("box", (0, 0.0860, 0.0480), (0, 0, 0), (W, 0.0260, 0.0900)), ("box", (0, 0.1060, 0.0320), (0, 0, 0), (W, 0.0140, 0.0580)),
            ("box", (0, -0.0960, 0.0150), (0, 0, 0), (W, 0.0330, 0.0240)), ("box", (W / 2 + 0.0007, y, 0.0240), (0, 0, 0), (0.0020, 0.0360, 0.0400)),
            ("box", (0.1100, y, 0.0052), (0, 0, 0), (0.0600, 0.0360, 0.0024)), cyl((ARM_X + 0.0080, y, 0.0021), 0.0100, 0.0042), cyl((ARM_X, y, 0.0096), 0.0150, 0.0068), cyl((ARM_X, y, 0.0200), 0.0038, 0.0160)]
    body += [cyl((sx * 0.0640, yy, 0.0017), 0.0060, 0.0034) for sx in (-1, 1) for yy in (-0.0960, 0.0950)]
    along_x = (0, math.pi / 2, 0)
    sides = lambda c, size: [("box", (sx * 0.0100, *c), (0, 0, 0), (0.0040, *size)) for sx in (-1, 1)]
    base = ring(0.0135, 0.0090, 0.0134, 0.0290, 8) + [cyl((0, 0, 0.0320), 0.0135, 0.0050)] + sides((0, 0.0460), (0.0160, 0.0250)) + [cyl((0.0138, 0, SHOULDER[1]), 0.0060, 0.0044, along_x)]
    tilt = math.atan2(-BRACKET[0], BRACKET[1])
    bracket = [("box", (sx * 0.0100, BRACKET[0] / 2, BRACKET[1] / 2), (tilt, 0, 0), (0.0040, 0.0170, math.hypot(*BRACKET) + 0.0130)) for sx in (-1, 1)]
    plate = []
    z, h = SEAT - 0.0060, 0.0120
    # bars around the three openings; each opening is square in the collision model
    for x0, x1, y0, y1 in ((-0.0260, 0.0260, -0.0332, -0.0140), (-0.0260, 0.0260, -0.0608, -0.0468), (-0.0260, -0.0208, -0.0468, -0.0332), (-0.0072, 0.0072, -0.0468, -0.0332), (0.0208, 0.0260, -0.0468, -0.0332),
                           (-0.0260, -0.0032, -0.0672, -0.0608), (0.0032, 0.0260, -0.0672, -0.0608), (-0.0260, 0.0260, -0.0780, -0.0672)):
        plate.append(("box", ((x0 + x1) / 2, (y0 + y1) / 2, z), (0, 0, 0), (x1 - x0, y1 - y0, h)))
    plate += [("box", (0, -0.0160, -0.0015), (0, 0, 0), (0.0220, 0.0050, 0.0210))] + sides((-0.0042, 0.0), (0.0254, 0.0170))
    probes = {k: [cyl((0, 0, -PROBE_L / 2), 0.0020 if k == "temperature_probe" else 0.0060, PROBE_L)]
              + ([cyl((0, 0, 0.0201), 0.0050, 0.0398), cyl((0, 0, 0.0470), 0.0025, 0.0140)] if k == "temperature_probe" else [cyl((0, 0, 0.0226), 0.0080, 0.0448), cyl((0, 0, 0.0520), 0.0025, 0.0140)]) for k in PROBES}
    # cables: behind the housing, the standing strands at the holder, and the bends above the probes
    for name, (_, r, path) in rear_paths().items():
        body += path_shapes(path[18 if name == "sleeve" else 0:], r)
    body += [("box", (0.0750, 0.2150, 0.0170), (0, 0, 0), (0.0440, 0.0600, 0.0340)), ("box", (0.0750, 0.2540, 0.0170), (0, 0, 0), (0.0230, 0.0180, 0.0040))]
    plate += [cyl((x, y, (max(z, 0.0060) + loop_origin(k)[2]) / 2), CABLE_R, loop_origin(k)[2] - max(z, 0.0060)) for k, (x, y, z) in CABLE_FOOT.items()]
    probes |= {v: path_shapes(loop_path(k)[1:-1], CABLE_R, 4) for k, v in LOOPS.items()}
    return {"body": body, "arm_base": base, "lower_arm": arm_collision(ELBOW[0] - SHOULDER[0], ELBOW[1] - SHOULDER[1]), "elbow_bracket": bracket, "upper_arm": arm_collision(*UPPER),
            "probe_holder": plate, **probes}


def sweeps():
    steps = lambda lo, hi, n: [lo + (hi - lo) * i / n for i in range(n + 1)]
    out = [dict(lower_arm=a, upper_arm=b) for a in steps(-0.436, 0.611, 12) for b in steps(-0.175, 1.047, 12)]
    out += [dict(arm_base=s) for s in steps(0, 1.571, 12)]                                  # outward, at measuring height
    out += [dict(arm_base=s, lower_arm=0.175, upper_arm=1.0) for s in steps(-1.571, 1.571, 24)]        # over the housing, raised
    return out + [{k: q, "upper_arm": b} for k in PROBES for q in steps(0, LIFT, 14) for b in (0, 1.047)]


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    run(Model("bench_meter", parts(), JOINTS, FRAMES, collisions(), sweeps(), CONTACTS, mimic=MIMIC))


if __name__ == "__main__":
    main()
