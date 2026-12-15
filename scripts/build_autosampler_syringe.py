"""Build object #183, the 25 ul gas-tight autosampler syringe, in objects/laboratory/autosampler_syringe/.

    blender --background --factory-startup --python scripts/build_autosampler_syringe.py

See laboratory_model.py for the outputs and options. All dimensions are metres. The origin is the tip of the
needle, with the syringe upright. Volume and scale length set the bore: 25 ul over 60 mm.
"""
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from laboratory_model import Model, cyl, lathe, patch, ring, run, text  # noqa: E402

VOLUME, SCALE_L = 25, 0.0600   # ul, scale length
BORE_R = math.sqrt(VOLUME * 1e-9 / (math.pi * SCALE_L))
PER_UL = SCALE_L / VOLUME
NEEDLE_L, NEEDLE_R, NEEDLE_BORE = 0.0510, 0.00036, 0.000075
BARREL_R = 0.00385
ZERO_Z, GLASS_TOP = 0.0635, 0.1290
COLLAR_Z, COLLAR_TOP = 0.1285, 0.1350
BUTTON_Z, TOP_Z = 0.1365, 0.1435
Z = (0, 0, 1)


def parts():
    """{link: [(material, bmesh, has_mass)]}, each in its link frame."""
    barrel = [("glass", lathe([(NEEDLE_BORE, 0.0585), (BARREL_R, 0.0585), (BARREL_R, GLASS_TOP), (BORE_R, GLASS_TOP), (BORE_R, ZERO_Z - 0.0001), (NEEDLE_BORE, ZERO_Z - 0.0001)], seg=64), True),
              ("steel", lathe([(NEEDLE_BORE, 0.0), (NEEDLE_R - 0.00005, 0.0), (NEEDLE_R, 0.00005), (NEEDLE_R, 0.0584), (NEEDLE_BORE, 0.0584)], seg=32), True),
              ("steel", lathe([(NEEDLE_R, NEEDLE_L), (0.0009, NEEDLE_L), (0.0012, NEEDLE_L + 0.0004), (0.0016, 0.0535), (0.0036, 0.0555), (0.0040, 0.0559), (0.0040, 0.0600),
                               (0.0039, 0.0601), (BARREL_R, 0.0601), (BARREL_R, 0.0585), (NEEDLE_R, 0.0585)], seg=64), True),
              ("steel", lathe([(0.0006, GLASS_TOP), (BARREL_R, GLASS_TOP), (BARREL_R, COLLAR_Z - 0.0010), (0.0042, COLLAR_Z - 0.0010), (0.0043, COLLAR_Z), (0.0052, COLLAR_Z), (0.0055, COLLAR_Z + 0.0003),
                               (0.0055, 0.1317), (0.0052, 0.1320), (0.0042, 0.1322), (0.0040, COLLAR_TOP - 0.0003), (0.0037, COLLAR_TOP), (0.0006, COLLAR_TOP)], seg=64), True),
              ("accent", lathe([(0.0054, 0.1295), (0.00565, 0.1295), (0.00575, 0.1296), (0.00575, 0.1306), (0.00565, 0.1307), (0.0054, 0.1307)], seg=64), True)]
    r = BARREL_R + 0.00005
    barrel.append(("print", patch(r, math.radians(140), math.radians(220), 0.0602, 0.1284), False))       # white strip behind the scale
    for i in range(VOLUME + 1):
        z, major = ZERO_Z + i * PER_UL, i % 5 == 0
        h = 0.00016 if major else 0.00010
        barrel.append(("dark", patch(r, math.radians(-58 if major else -40), math.radians(-6), z - h, z + h), False))
        if major and i:
            barrel.append(("dark", text(str(i), r, math.radians(24), z, 0.0025), False))
    barrel.append(("dark", text("µl", r, math.radians(24), ZERO_Z + 22.5 * PER_UL, 0.0023), False))

    low, top = BUTTON_Z - ZERO_Z, TOP_Z - ZERO_Z
    plunger = [("ptfe", lathe([(0, 0.0), (BORE_R - 0.00004, 0.0), (BORE_R - 0.000006, 0.0001), (BORE_R - 0.000006, 0.0018), (BORE_R - 0.00004, 0.0020), (0, 0.0020)], seg=32), True),
               ("steel", lathe([(0, 0.0020), (0.00033, 0.0020), (0.00033, low + 0.0005), (0, low + 0.0005)], seg=32), True),
               # spool-shaped button, gripped by the plunger holder of the instrument
               ("steel", lathe([(0, low), (0.0040, low), (0.0043, low + 0.0003), (0.0043, low + 0.0017), (0.0040, low + 0.0020), (0.0026, low + 0.0022), (0.0026, top - 0.0022),
                                (0.0040, top - 0.0020), (0.0043, top - 0.0017), (0.0043, top - 0.0003), (0.0040, top), (0, top)], seg=64), True)]
    return {"barrel": barrel, "plunger": plunger}


# child: parent, type, origin, axis, lower, upper, inspection position
JOINTS = {"plunger": ("barrel", "prismatic", (0, 0, ZERO_Z), Z, 0.0, SCALE_L, round(20 * PER_UL, 5))}
# name, link, origin, rpy, purpose
FRAMES = [
    ("barrel_grip", "barrel", (0, 0, 0.0950), (0, -math.pi / 2, 0), "grasp"),
    ("collar_seat", "barrel", (0, 0, COLLAR_Z), (0, 0, 0), "tool_attachment"),
    ("contents_volume", "barrel", (0, 0, ZERO_Z + SCALE_L / 2), (0, 0, 0), "container_volume"),
    ("needle_tip", "barrel", (0, 0, 0), (math.pi, 0, 0), "dispense_outlet"),
    ("plunger_button", "plunger", (0, 0, (BUTTON_Z + TOP_Z) / 2 - ZERO_Z), (0, 0, 0), "control"),
]


def collisions():
    """Rings of boxes leave room for the thin plunger rod."""
    length = BUTTON_Z - ZERO_Z
    return {"barrel": [cyl((0, 0, NEEDLE_L / 2), NEEDLE_R, NEEDLE_L), cyl((0, 0, 0.0525), 0.0016, 0.0030), cyl((0, 0, 0.0587), 0.0040, 0.0094)]
            + ring(BARREL_R, 0.0031, 0.0634, COLLAR_Z, 8) + ring(0.0055, 0.0046, COLLAR_Z, 0.1320, 8) + ring(0.0041, 0.0032, 0.1320, COLLAR_TOP, 8),
            "plunger": [cyl((0, 0, length / 2), 0.0004, length), cyl((0, 0, (BUTTON_Z + TOP_Z) / 2 - ZERO_Z), 0.0043, TOP_Z - BUTTON_Z)]}


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    print("SYRINGE bore mm", round(BORE_R * 2e3, 4), "mm per ul", round(PER_UL * 1e3, 4))
    run(Model("autosampler_syringe", parts(), JOINTS, FRAMES, collisions(), [dict(plunger=SCALE_L * i / 40) for i in range(41)]))


if __name__ == "__main__":
    main()
