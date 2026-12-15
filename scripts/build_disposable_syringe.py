"""Build object #181, the 5 ml two-part syringe, in objects/laboratory/disposable_syringe/.

    blender --background --factory-startup --python scripts/build_disposable_syringe.py

See laboratory_model.py for the outputs and options. All dimensions are metres. As with the pipettes, the origin
is the outlet, with the syringe upright. The bore sets the plunger travel per millilitre.
"""
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from laboratory_model import Model, box, cut, cyl, lathe, loft, patch, ring, run, text  # noqa: E402

BORE_R, BARREL_R = 0.006225, 0.00685
PER_ML = 1e-6 / (math.pi * BORE_R ** 2)                  # plunger travel for 1 ml
LUER_L, LUER_R = 0.0090, 0.00197                         # male slip cone, 6 % taper
ZERO_Z = 0.0116                                          # front edge of the pushed-in plunger: 0 ml
FLANGE_Z, FLANGE_T = 0.0738, 0.0016                      # top and thickness of the finger flange
LENGTH = 0.0870                                          # overall, plunger pushed in
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def parts():
    """{link: [(material, bmesh, has_mass)]}, each in its link frame."""
    luer_base = LUER_R + 0.03 * LUER_L
    barrel = lathe([(0.0011, 0.0), (LUER_R - 0.0002, 0.0), (LUER_R, 0.0002), (luer_base, LUER_L), (0.0058, LUER_L), (0.0066, LUER_L + 0.0003), (BARREL_R, LUER_L + 0.0011),
                    (BARREL_R, FLANGE_Z), (BORE_R + 0.0003, FLANGE_Z), (BORE_R, FLANGE_Z - 0.0004),
                    (BORE_R, 0.0708), (BORE_R - 0.00018, 0.0704), (BORE_R - 0.00018, 0.0700), (BORE_R, 0.0696),      # retaining ring
                    (BORE_R, ZERO_Z), (0.0011, ZERO_Z - 0.0012)], seg=96)
    flange = loft([((0, 0, z), X, Y, a, b, 2.6) for z, a, b in (
        (FLANGE_Z - FLANGE_T, 0.0121, 0.0079), (FLANGE_Z - FLANGE_T + 0.0003, 0.0125, 0.0083), (FLANGE_Z - 0.0003, 0.0125, 0.0083), (FLANGE_Z, 0.0121, 0.0079))], seg=96)
    flange = cut(flange, lathe([(0, 0.0700), (BARREL_R - 0.00002, 0.0700), (BARREL_R - 0.00002, 0.0760), (0, 0.0760)], seg=96))
    body = [("clear_pp", barrel, True), ("clear_pp", flange, True)]
    r = BARREL_R + 0.00006
    for i in range(31):
        z, major = ZERO_Z + i / 5 * PER_ML, i % 5 == 0
        h = 0.00016 if major else 0.00010
        body.append(("dark", patch(r, math.radians(-52 if major else -30), math.radians(12), z - h, z + h), False))
        if major and i:
            body.append(("dark", text(str(i // 5), r, math.radians(30), z, 0.0036), False))
    body.append(("dark", text("ml", r, math.radians(30), ZERO_Z + 6 * PER_ML + 0.0038, 0.0030), False))

    top = LENGTH - ZERO_Z
    plunger = [("accent", lathe([(0, -0.00108), (0.0009, -0.00108), (0.00612, 0.0001), (0.00618, 0.0002), (0.00618, 0.0008), (0.00580, 0.0011), (0.00580, 0.0044),
                                 (0.00618, 0.0048), (0.00618, 0.0055), (0.00570, 0.0060), (0, 0.0060)], seg=96), True),
               ("accent", lathe([(0, top - 0.0018), (0.0069, top - 0.0018), (0.0073, top - 0.0014), (0.0073, top - 0.0004), (0.0069, top), (0, top)], seg=96), True),
               ("accent", lathe([(0, 0.0560), (0.0056, 0.0560), (0.0058, 0.0562), (0.0058, 0.0570), (0.0056, 0.0572), (0, 0.0572)], seg=96), True)]
    for size in ((0.0112, 0.0013), (0.0013, 0.0112)):       # cross-shaped rod
        plunger.append(("accent", box((0, 0, (0.0058 + top - 0.0016) / 2), (*size, top - 0.0016 - 0.0058), 0.0002), True))
    return {"barrel": body, "plunger": plunger}


# child: parent, type, origin, axis, lower, upper, inspection position
JOINTS = {"plunger": ("barrel", "prismatic", (0, 0, ZERO_Z), Z, 0.0, round(6 * PER_ML, 5), round(5 * PER_ML, 5))}
# name, link, origin, rpy, purpose
FRAMES = [
    ("barrel_grip", "barrel", (0, 0, 0.0400), (0, -math.pi / 2, 0), "grasp"),
    ("finger_flange", "barrel", (0, 0, FLANGE_Z - FLANGE_T), (0, 0, 0), "grasp"),
    ("contents_volume", "barrel", (0, 0, ZERO_Z + 3 * PER_ML), (0, 0, 0), "container_volume"),
    ("luer_cone", "barrel", (0, 0, 0), (math.pi, 0, 0), "tool_attachment"),
    ("outlet", "barrel", (0, 0, 0), (math.pi, 0, 0), "dispense_outlet"),
    ("thumb_rest", "plunger", (0, 0, LENGTH - ZERO_Z), (0, 0, 0), "control"),
    ("plunger_grip", "plunger", (0, 0, LENGTH - ZERO_Z - 0.0018), (0, 0, 0), "grasp"),
]


def collisions():
    """A ring of boxes keeps the barrel hollow. The plunger is slightly slimmer than the bore."""
    front = ZERO_Z - 0.0012
    body = [cyl((0, 0, LUER_L / 2), 0.0021, LUER_L), cyl((0, 0, (LUER_L + front) / 2), 0.0066, front - LUER_L)] + ring(BARREL_R, 0.0005, front, FLANGE_Z, 16)
    for s in (-1, 1):
        body.append(("box", (s * 0.0097, 0, FLANGE_Z - FLANGE_T / 2), (0, 0, 0), (0.0056, 0.0130, FLANGE_T)))
    top = LENGTH - ZERO_Z
    rod = top - 0.0018 - 0.0060
    return {"barrel": body,
            "plunger": [cyl((0, 0, 0.0030), 0.0061, 0.0060), cyl((0, 0, top - 0.0009), 0.0073, 0.0018)]
            + [("box", (0, 0, 0.0060 + rod / 2), (0, 0, 0), (*size, rod)) for size in ((0.0112, 0.0013), (0.0013, 0.0112))]}


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    print("SYRINGE mm per ml", round(PER_ML * 1e3, 4))
    run(Model("disposable_syringe", parts(), JOINTS, FRAMES, collisions(), [dict(plunger=6 * PER_ML * i / 40) for i in range(41)]))


if __name__ == "__main__":
    main()
