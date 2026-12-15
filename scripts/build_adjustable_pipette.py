"""Build object #176, the adjustable single-channel pipette, in objects/laboratory/adjustable_pipette/.

    blender --background --factory-startup --python scripts/build_adjustable_pipette.py

See laboratory_model.py for the outputs and options. All dimensions are metres. The origin is the
outlet of the fitted tip, with the pipette upright. The piston bore sets the button travel:
1000 ul need 1e-6 / (pi * PISTON_R**2).
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from laboratory_model import Model, box, cut, cyl, front_text, lathe, loft, ring, run, text  # noqa: E402

PISTON_R = 0.0046
STROKE = round(1e-6 / (math.pi * PISTON_R ** 2), 5)      # button travel for 1000 ul: first stop
BLOW_OUT = 0.0030                                        # further travel to the second stop
UL_PER_TURN = 200
RING_RANGE = round(900 / UL_PER_TURN * 2 * math.pi, 3)   # 1000 ul down to 100 ul
RING_SHOWN = -1.57                                       # a quarter turn back: 950 ul

TIP_L = 0.0710                 # tip length; its top edge on the fitted cone
CONE_Z = 0.0640                # lower end of the tip cone
SLEEVE_Z = 0.0715              # lower end of the ejector sleeve
EJECT, TIP_DROP = 0.0090, 0.0300
DECK_Z = 0.2620                # top of the handle
FRONT = 0.0160                 # half depth of the handle at the display
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def parts():
    """{link: [(material, bmesh, has_mass)]}, each in its link frame."""
    handle = loft([((0, 0, z), X, Y, a, b, n) for z, a, b, n in (
        (0.1580, 0.0112, 0.0112, 2.0), (0.1592, 0.0122, 0.0122, 2.0), (0.1660, 0.0126, 0.0128, 2.2), (0.1780, 0.0130, 0.0145, 2.5),
        (0.1900, 0.0132, 0.0156, 2.7), (0.1960, 0.0133, FRONT, 2.8), (0.2300, 0.0138, FRONT, 2.8), (0.2560, 0.0142, FRONT, 2.8),
        (0.2608, 0.0142, FRONT, 2.8), (DECK_Z, 0.0132, FRONT - 0.0010, 2.8))])
    bore = lathe([(0, 0.2340), (0.0092, 0.2340), (0.0092, 0.2700), (0, 0.2700)])
    hook_path = [((0, 0.0120, 0.2480), 0.0085, 0.0085), ((0, 0.0180, 0.2500), 0.0080, 0.0072), ((0, 0.0250, 0.2535), 0.0074, 0.0046),
                 ((0, 0.0330, 0.2555), 0.0070, 0.0034), ((0, 0.0410, 0.2540), 0.0066, 0.0030), ((0, 0.0470, 0.2495), 0.0060, 0.0028),
                 ((0, 0.0495, 0.2460), 0.0046, 0.0020)]
    hook = []
    for i, (c, a, b) in enumerate(hook_path):
        before, after = hook_path[max(i - 1, 0)][0], hook_path[min(i + 1, len(hook_path) - 1)][0]
        dy, dz = after[1] - before[1], after[2] - before[2]
        length = math.hypot(dy, dz)
        hook.append((c, X, (0, -dz / length, dy / length), a, b, 2.6))
    body = [("board", cut(handle, bore), True),
            ("grey", loft(hook, seg=40), True),
            ("accent", lathe([(0.0078, 0.1460), (0.0106, 0.1460), (0.0114, 0.1468), (0.0122, 0.1520), (0.0078, 0.1520)]), True),
            ("board", lathe([(0.0078, 0.1520), (0.0122, 0.1520), (0.0123, 0.1586), (0.0078, 0.1586)]), True),
            ("grey", lathe([(0.0012, CONE_Z), (0.0029, CONE_Z), (0.0031, CONE_Z + 0.0005), (0.0036, SLEEVE_Z), (0.0050, 0.1450), (0.0050, 0.1600), (0.0012, 0.1600)], seg=48), True)]
    # volume display: four digits read from top to bottom
    body.append(("dark", box((0, -FRONT + 0.0006, 0.2150), (0.0084, 0.0020, 0.0300), 0.0006), True))
    for i, digit in enumerate("1000"):
        body.append(("print", front_text(digit, (0, -FRONT - 0.00046, 0.2258 - 0.0072 * i), 0.0062), False))
    body.append(("dark", front_text("100–1000 µl", (0, -FRONT - 0.00008, 0.1968), 0.0029,
                                    lambda x: FRONT * (1 - (1 - (abs(x) / 0.0133) ** 2.8) ** (1 / 2.8))), False))
    body.append(("print", text("1000", 0.01228, 0.0, 0.1494, 0.0042), False))

    button = [("board", lathe([(0, -0.0060), (0.0080, -0.0060), (0.0085, -0.0055), (0.0085, 0.0265), (0, 0.0265)], seg=48), True),
              ("accent", lathe([(0, 0.0265), (0.0092, 0.0265), (0.0098, 0.0272), (0.0098, 0.0325), (0.0088, 0.0342), (0.0070, 0.0345),
                                (0.0040, 0.0338), (0, 0.0335)], seg=48), True)]

    volume_ring = [("board", lathe([(0.0090, 0.0005), (0.0118, 0.0005), (0.0124, 0.0011), (0.0120, 0.0094), (0.0112, 0.0104), (0.0090, 0.0104)]), True)]
    for i in range(30):
        mat = "dark" if i == 22 else "board"           # one dark rib marks the ring position
        volume_ring.append((mat, box((0.0122, 0, 0.0052), (0.0016, 0.0013, 0.0078), 0.0004, Matrix.Rotation(2 * math.pi * i / 30, 4, "Z")), True))

    # thumb pad and sleeve are one part; the rail that joins them runs inside the handle
    ejector = [("grey", lathe([(0.0041, SLEEVE_Z), (0.0050, SLEEVE_Z), (0.0053, SLEEVE_Z + 0.0004), (0.0070, 0.1420), (0.0070, 0.1560), (0.0058, 0.1560), (0.0058, 0.1420)], seg=48), True),
               ("accent", box((0, -FRONT - 0.0019, 0.2505), (0.0120, 0.0026, 0.0210), 0.0008), True),
               ("accent", loft([((0, y, z), X, Z, a, b, 2.8) for y, z, a, b in (
                   (-0.0168, 0.2590, 0.0078, 0.0024), (-0.0176, 0.2590, 0.0086, 0.0032), (-0.0220, 0.2592, 0.0092, 0.0030), (-0.0280, 0.2600, 0.0090, 0.0026),
                   (-0.0320, 0.2610, 0.0078, 0.0022), (-0.0335, 0.2614, 0.0060, 0.0014))], seg=40), True)]

    tip = [("clear_pp", lathe([(0.0004, 0.0), (0.0007, 0.0), (0.0012, 0.0120), (0.0024, 0.0320), (0.0036, 0.0560), (0.0042, 0.0600), (0.0046, 0.0606), (0.0046, TIP_L),
                               (0.00375, TIP_L), (0.0032, CONE_Z - 0.0004), (0.0031, 0.0560), (0.0019, 0.0320), (0.0008, 0.0120)], seg=48), True)]
    for i in range(12):
        tip.append(("clear_pp", box((0.0046, 0, 0.0660), (0.0008, 0.0008, 0.0080), 0.0002, Matrix.Rotation(2 * math.pi * i / 12, 4, "Z")), True))
    return {"body": body, "button": button, "volume_ring": volume_ring, "ejector": ejector, "tip": tip}


# child: parent, type, origin, axis, lower, upper, inspection position
JOINTS = {
    "button": ("body", "prismatic", (0, 0, 0.2660), (0, 0, -1), 0.0, round(STROKE + BLOW_OUT, 5), round(STROKE * 0.95, 5)),
    "volume_ring": ("body", "revolute", (0, 0, DECK_Z), Z, -RING_RANGE, 0.0, RING_SHOWN),
    "ejector": ("body", "prismatic", (0, 0, 0), (0, 0, -1), 0.0, EJECT, EJECT),
    "tip": ("body", "prismatic", (0, 0, 0), (0, 0, -1), 0.0, TIP_DROP, 0.0160),
}
# name, link, origin, rpy, purpose
FRAMES = [
    ("handle_grip", "body", (0, 0, 0.2100), (0, -math.pi / 2, 0), "grasp"),
    ("finger_hook", "body", (0, 0.0370, 0.2515), (0, 0, 0), "wall_mount"),
    ("tip_cone", "body", (0, 0, CONE_Z), (math.pi, 0, 0), "tool_attachment"),
    ("button_top", "button", (0, 0, 0.0335), (0, 0, 0), "control"),
    ("volume_ring_grip", "volume_ring", (0, 0, 0.0052), (0, 0, 0), "control"),
    ("ejector_pad", "ejector", (0, -0.0265, 0.2627), (0, 0, 0), "control"),
    ("tip_volume", "tip", (0, 0, 0.0400), (0, 0, 0), "container_volume"),
    ("tip_outlet", "tip", (0, 0, 0), (math.pi, 0, 0), "dispense_outlet"),
]


def collisions():
    """Rings of boxes keep the tip, ejector sleeve and volume ring hollow."""
    return {
        "body": [("box", (0, 0, 0.2100), (0, 0, 0), (0.0270, 0.0320, 0.1040)), cyl((0, 0, 0.1525), 0.0122, 0.0130), cyl((0, 0, 0.1050), 0.0036, 0.0820),
                 ("box", (0, 0.0260, 0.2520), (0, 0, 0), (0.0150, 0.0200, 0.0090)), ("box", (0, 0.0430, 0.2520), (-0.55, 0, 0), (0.0130, 0.0160, 0.0060))],
        "button": [cyl((0, 0, 0.0103), 0.0085, 0.0325), cyl((0, 0, 0.0305), 0.0098, 0.0080)],
        "volume_ring": ring(0.0129, 0.0038, 0.0005, 0.0104),
        "ejector": ring(0.0062, 0.0020, SLEEVE_Z, 0.1450, 8) + [("box", (0, -FRONT - 0.0019, 0.2505), (0, 0, 0), (0.0120, 0.0026, 0.0210)),
                                                                ("box", (0, -0.0253, 0.2600), (0, 0, 0), (0.0180, 0.0160, 0.0060))],
        "tip": [cyl((0, 0, 0.0100), 0.0012, 0.0200)] + ring(0.0030, 0.0008, 0.0200, 0.0440, 8) + ring(0.0042, 0.0008, 0.0440, 0.0600, 8) + ring(0.0049, 0.0011, 0.0600, TIP_L, 8),
    }


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sweeps = [dict(button=b * (STROKE + BLOW_OUT), volume_ring=-v, ejector=e, tip=t) for b in (0, 0.5, 1) for v in (0, 0.07, 0.14)
              for e in (0, 0.0045, EJECT) for t in (0, 0.0045, EJECT, 0.0160, TIP_DROP) if t >= e]      # the sleeve pushes the tip ahead of it
    run(Model("adjustable_pipette", parts(), JOINTS, FRAMES, collisions(), sweeps))


if __name__ == "__main__":
    main()
