"""Build object #179, the 20-200 ul pipette with a twist button, in objects/laboratory/twist_button_pipette/.

    blender --background --factory-startup --python scripts/build_twist_button_pipette.py

See laboratory_model.py for the outputs and options. All dimensions are metres. As in #176, the origin is the
outlet of the fitted tip, with the pipette upright, and the piston bore sets the button travel.
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from laboratory_model import (Model, box, cut, cyl, front_text, lathe, loft, pipette_tip, ring, run, text,  # noqa: E402
                              tip_level, tip_volume)

PISTON_R = 0.00205
STROKE = round(0.2e-6 / (math.pi * PISTON_R ** 2), 5)    # button travel for 200 ul: first stop
BLOW_OUT = 0.0030                                        # further travel to the second stop
UL_PER_TURN = 20
DIAL_RANGE = round(180 / UL_PER_TURN * 2 * math.pi, 3)   # 200 ul down to 20 ul
DIAL_SHOWN = -1.57                                       # a quarter turn back: 195 ul
HEIGHT, MM_PER_TURN = 0.0020, 2                          # ejector height setting, up and down

# 200 ul tip, (r, z) from the outlet up
TIP_L = 0.0496
OUTER = [(0.0005, 0.0), (0.0011, 0.0140), (0.0024, 0.0340), (0.0028, 0.0415), (0.0036, 0.0425), (0.0036, TIP_L)]
INNER = [(0.00025, 0.0), (0.0007, 0.0140), (0.0020, 0.0340), (0.0024, 0.0415), (0.0027, TIP_L)]
MARKS = (50, 100, 150)

CONE_Z = 0.0418                # lower end of the tip cone
GAP = 0.0005                   # between the tip and the ejector sleeve at height setting 0
SLEEVE_Z = TIP_L + GAP
EJECT, TIP_DROP = 0.0090, 0.0300
HANDLE_Z, DECK_Z = 0.1310, 0.2350
FRONT = 0.0165                 # half depth of the handle at the display
DIAL_Z, CAP_Z = 0.0195, 0.0142 # dial above the deck, cap above the lower edge of the dial
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def ribs(n, r, z, size, dark=None):
    """Knurl: n small bars around Z, one of them dark to show the angle."""
    return [("dark" if i == dark else "board", box((r, 0, z), size, 0.0003, Matrix.Rotation(2 * math.pi * i / n, 4, "Z")), True) for i in range(n)]


def smooth(points, steps=5):
    """Catmull-Rom curve through tuples of numbers."""
    out = []
    ext = [points[0], *points, points[-1]]
    for p0, p1, p2, p3 in zip(ext, ext[1:], ext[2:], ext[3:]):
        for i in range(steps):
            t = i / steps
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    return out + [points[-1]]


def parts():
    """{link: [(material, bmesh, has_mass)]}, each in its link frame."""
    handle = loft([((0, 0, z), X, Y, a, b, n) for z, a, b, n in (
        (HANDLE_Z, 0.0098, 0.0098, 2.0), (0.1325, 0.0112, 0.0112, 2.0), (0.1360, 0.0118, 0.0118, 2.0), (0.1460, 0.0118, 0.0118, 2.0), (0.1600, 0.0118, 0.0126, 2.2),
        (0.1740, 0.0123, 0.0148, 2.5), (0.1850, 0.0130, FRONT, 2.8), (0.2100, 0.0136, FRONT, 2.8), (0.2300, 0.0138, FRONT, 2.8), (0.2336, 0.0136, FRONT - 0.0003, 2.8),
        (DECK_Z, 0.0128, FRONT - 0.0010, 2.8))])
    handle = cut(handle, lathe([(0, 0.2090), (0.0065, 0.2090), (0.0065, 0.2500), (0, 0.2500)]))          # bore of the push button
    handle = cut(handle, lathe([(0, 0.1200), (0.0076, 0.1200), (0.0076, 0.1475), (0, 0.1475)]))          # room for the ejector tube
    handle = cut(handle, box((0, -0.0125, 0.2342), (0.0086, 0.0032, 0.0314)))                            # slot of the ejector post
    hook_path = smooth([(0.0125, 0.2180, 0.0088, 0.0095), (0.0190, 0.2210, 0.0082, 0.0076), (0.0260, 0.2245, 0.0076, 0.0048), (0.0345, 0.2258, 0.0072, 0.0035),
                        (0.0425, 0.2235, 0.0068, 0.0031), (0.0485, 0.2180, 0.0064, 0.0029), (0.0515, 0.2110, 0.0058, 0.0027), (0.0520, 0.2065, 0.0044, 0.0019)])
    hook = []
    for i, (y, z, a, b) in enumerate(hook_path):
        before, after = hook_path[max(i - 1, 0)], hook_path[min(i + 1, len(hook_path) - 1)]
        dy, dz = after[0] - before[0], after[1] - before[1]
        length = math.hypot(dy, dz)
        hook.append(((0, y, z), X, (0, -dz / length, dy / length), a, b, 2.6))
    body = [("board", handle, True),
            ("grey", loft(hook, seg=40), True),
            ("accent", lathe([(0.0105, 0.1385), (0.0118, 0.1385), (0.0121, 0.1388), (0.0121, 0.1442), (0.0118, 0.1445), (0.0105, 0.1445)]), True),
            ("grey", lathe([(0.0008, CONE_Z), (0.0021, CONE_Z), (0.0023, CONE_Z + 0.0005), (0.0026, SLEEVE_Z), (0.0034, 0.0750), (0.0040, 0.1100), (0.0040, 0.1500), (0.0008, 0.1500)], seg=48), True),
            ("print", text("200", 0.01216, 0.0, 0.1415, 0.0044), False)]
    # volume display: three digits read from top to bottom
    body.append(("dark", box((0, -FRONT + 0.0006, 0.1985), (0.0088, 0.0020, 0.0236), 0.0006), True))
    for i, digit in enumerate("200"):
        body.append(("print", front_text(digit, (0, -FRONT - 0.00046, 0.2057 - 0.0072 * i), 0.0064), False))
    body.append(("dark", front_text("20–200 µl", (0, -FRONT - 0.00008, 0.2160), 0.0030,
                                    lambda x: FRONT * (1 - (1 - (abs(x) / 0.0136) ** 2.8) ** (1 / 2.8))), False))

    button = [("ptfe", lathe([(0, -0.0060), (0.0057, -0.0060), (0.0060, -0.0057), (0.0060, DIAL_Z + 0.0130), (0, DIAL_Z + 0.0130)], seg=48), True)]
    dial = [("board", lathe([(0.0063, 0), (0.0088, 0), (0.0094, 0.0006), (0.0094, 0.0132), (0.0088, 0.0138), (0.0063, 0.0138)]), True)]
    dial += ribs(28, 0.0094, 0.0069, (0.0012, 0.0011, 0.0112), dark=21)
    cap = [("accent", lathe([(0, 0), (0.0084, 0), (0.0088, 0.0004), (0.0088, 0.0024), (0.0080, 0.0034), (0.0060, 0.0036), (0.0030, 0.0031), (0, 0.0030)], seg=48), True),
           ("print", box((0.0068, 0, 0.0036), (0.0016, 0.0008, 0.0004), 0.0001), False)]

    # thumb pad, post and tube are one part; the rod that joins post and tube runs inside the handle
    pad = loft([((0, y, z), X, Z, a, b, 2.8) for y, z, a, b in (
        (-0.0030, 0.2484, 0.0120, 0.0018), (-0.0060, 0.2484, 0.0128, 0.0026), (-0.0130, 0.2485, 0.0128, 0.0028), (-0.0190, 0.2490, 0.0112, 0.0028),
        (-0.0235, 0.2498, 0.0086, 0.0024), (-0.0255, 0.2502, 0.0060, 0.0014))], seg=40)
    pad = cut(pad, lathe([(0, 0.2300), (0.0108, 0.2300), (0.0108, 0.2600), (0, 0.2600)]))
    ejector = [("accent", pad, True),
               ("grey", box((0, -0.0125, 0.2380), (0.0080, 0.0026, 0.0180), 0.0002), True),
               ("grey", lathe([(0.0050, 0.1215), (0.0070, 0.1215), (0.0070, 0.1450), (0.0050, 0.1450)], seg=48), True)]
    screw = [("board", lathe([(0.0073, -0.0050), (0.0086, -0.0050), (0.0091, -0.0045), (0.0091, 0.0045), (0.0086, 0.0050), (0.0073, 0.0050)]), True)]
    screw += ribs(24, 0.0091, 0.0, (0.0012, 0.0012, 0.0080), dark=18)
    sleeve = [("grey", lathe([(0.0029, SLEEVE_Z), (0.0037, SLEEVE_Z), (0.0040, SLEEVE_Z + 0.0004), (0.0050, 0.0750), (0.0064, 0.1100), (0.0070, 0.1150), (0.0070, 0.1192),
                              (0.0050, 0.1192), (0.0046, 0.1100), (0.0037, 0.0750)], seg=48), True)]
    return {"body": body, "button": button, "volume_dial": dial, "button_cap": cap, "ejector": ejector, "height_screw": screw, "ejector_sleeve": sleeve,
            "tip": pipette_tip(48, 10, OUTER, INNER, MARKS, rib=0.0050)}


def height(angle):
    return angle / (2 * math.pi) * MM_PER_TURN / 1000


TURN = round(HEIGHT * 1000 / MM_PER_TURN * 2 * math.pi, 3)
# child: parent, type, origin, axis, lower, upper, inspection position
JOINTS = {
    "button": ("body", "prismatic", (0, 0, DECK_Z), (0, 0, -1), 0.0, round(STROKE + BLOW_OUT, 5), round(STROKE * 195 / 200, 5)),
    "volume_dial": ("button", "revolute", (0, 0, DIAL_Z), Z, -DIAL_RANGE, 0.0, DIAL_SHOWN),
    "button_cap": ("volume_dial", "continuous", (0, 0, CAP_Z), Z, None, None, 0.8),
    "ejector": ("body", "prismatic", (0, 0, 0), (0, 0, -1), 0.0, EJECT, EJECT),
    "height_screw": ("ejector", "revolute", (0, 0, 0.1215), Z, -TURN, TURN, 1.571),
    "ejector_sleeve": ("ejector", "prismatic", (0, 0, 0), Z, -HEIGHT, HEIGHT, 0.0005),
    "tip": ("body", "prismatic", (0, 0, 0), (0, 0, -1), 0.0, TIP_DROP, 0.0160),
}
# name, link, origin, rpy, purpose
FRAMES = [
    ("handle_grip", "body", (0, 0, 0.1800), (0, -math.pi / 2, 0), "grasp"),
    ("finger_hook", "body", (0, 0.0345, 0.2223), (0, 0, 0), "wall_mount"),
    ("tip_cone", "body", (0, 0, CONE_Z), (math.pi, 0, 0), "tool_attachment"),
    ("volume_dial_grip", "volume_dial", (0, 0, 0.0069), (0, 0, 0), "control"),
    ("button_top", "button_cap", (0, 0, 0.0030), (0, 0, 0), "control"),
    ("ejector_pad", "ejector", (0, -0.0180, 0.2517), (0, 0, 0), "control"),
    ("height_screw_grip", "height_screw", (0, 0, 0), (0, 0, 0), "control"),
    ("tip_volume", "tip", (0, 0, 0.0300), (0, 0, 0), "container_volume"),
    ("tip_outlet", "tip", (0, 0, 0), (math.pi, 0, 0), "dispense_outlet"),
]


def collisions():
    """Rings of boxes keep the tip, the ejector parts, the dial and both ends of the handle hollow."""
    bore, top = 0.0066, (0.2085 + DECK_Z) / 2
    walls = []
    for s in (-1, 1):
        walls.append(("box", (s * (bore + 0.0136) / 2, 0, top), (0, 0, 0), (0.0136 - bore, 2 * FRONT, DECK_Z - 0.2085)))
        walls.append(("box", (0, s * (bore + FRONT) / 2, top), (0, 0, 0), (2 * bore, FRONT - bore, DECK_Z - 0.2085)))
    return {
        "body": ring(0.0118, 0.0042, HANDLE_Z, 0.1475) + [cyl((0, 0, 0.1560), 0.0118, 0.0170), ("box", (0, 0, 0.18655), (0, 0, 0), (0.0272, 0.0330, 0.0439)), *walls, cyl((0, 0, 0.0960), 0.0026, 0.1080),
                 ("box", (0, 0.0270, 0.2235), (0.35, 0, 0), (0.0150, 0.0220, 0.0090)), ("box", (0, 0.0460, 0.2180), (-0.85, 0, 0), (0.0130, 0.0200, 0.0062))],
        "button": [cyl((0, 0, 0.0163), 0.0060, 0.0325)],
        "volume_dial": ring(0.0099, 0.0035, 0.0, 0.0138),
        "button_cap": [cyl((0, 0, 0.0017), 0.0088, 0.0034)],
        "ejector": ring(0.0070, 0.0020, 0.1215, 0.1450, 8) + [("box", (0, -0.0182, 0.2489), (0, 0, 0), (0.0230, 0.0146, 0.0054))],
        "height_screw": ring(0.0096, 0.0023, -0.0050, 0.0050),
        "ejector_sleeve": ring(0.0044, 0.0012, SLEEVE_Z, 0.0800, 8) + ring(0.0064, 0.0016, 0.0800, 0.1192, 8),
        "tip": [cyl((0, 0, 0.0080), 0.0007, 0.0160)] + ring(0.0019, 0.0006, 0.0160, 0.0300, 8) + ring(0.0027, 0.0004, 0.0300, 0.0417, 8) + ring(0.0036, 0.0008, 0.0425, TIP_L, 8),
    }


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    print("TIP ul below the cone", round(tip_volume(CONE_Z, INNER)), {ul: round(tip_level(ul, INNER) * 1e3, 1) for ul in (*MARKS, 200)}, "STROKE", STROKE)
    # the sleeve pushes the tip ahead of it
    sweeps = [dict(button=b * (STROKE + BLOW_OUT), volume_dial=-b, button_cap=b, ejector=e, height_screw=h, ejector_sleeve=height(h), tip=t)
              for b in (0, 0.5, 1) for e in (0, 0.0045, EJECT) for h in (-TURN, -TURN / 4, 0, TURN)
              for t in (0, 0.0020, 0.0045, EJECT, 0.0110, 0.0160, TIP_DROP) if t >= e - height(h) - GAP + 0.0001]
    run(Model("twist_button_pipette", parts(), JOINTS, FRAMES, collisions(), sweeps))


if __name__ == "__main__":
    main()
