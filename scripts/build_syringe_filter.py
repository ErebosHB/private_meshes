"""Build object #182, the 25 mm syringe filter, in objects/laboratory/syringe_filter/.

    blender --background --factory-startup --python scripts/build_syringe_filter.py

See laboratory_model.py for the outputs and options. All dimensions are metres. The filter is rigid. Its origin is
the outlet, upright, and its inlet takes the Luer cone of the syringe #181.
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from laboratory_model import Model, box, cyl, lathe, ring, run, text  # noqa: E402

LUER_R, TAPER = 0.00197, 0.03  # male slip cone: radius at the tip, slope (6 % on the diameter)
MOUTH_Z, SEAT = 0.0270, 0.0060 # top of the inlet, depth to which a male cone goes in
MOUTH_R = LUER_R + TAPER * SEAT + 0.00002
BAND_R = 0.0153


def parts():
    """{link: [(material, bmesh, has_mass)]}, each in its link frame."""
    housing = lathe([(0.0011, 0.0), (LUER_R - 0.0002, 0.0), (LUER_R, 0.0002), (LUER_R + TAPER * 0.0080, 0.0080), (0.0036, 0.0083), (0.0046, 0.0092), (0.0060, 0.0100),
                     (0.0142, 0.0112), (0.0148, 0.0117), (0.0148, 0.0163), (0.0142, 0.0168), (0.0060, 0.0180), (0.0042, 0.0186), (0.0034, 0.0196),
                     (0.0033, MOUTH_Z - 0.0002), (0.0031, MOUTH_Z), (MOUTH_R + 0.0002, MOUTH_Z), (MOUTH_R, MOUTH_Z - 0.0002), (MOUTH_R - TAPER * 0.0080, MOUTH_Z - 0.0080),
                     (0.0011, MOUTH_Z - 0.0082), (0.0011, 0.0160), (0.0125, 0.0147), (0.0127, 0.0145), (0.0127, 0.0135), (0.0125, 0.0133), (0.0011, 0.0120)], seg=96)
    body = [("milky_pp", housing, True),
            ("ptfe", lathe([(0, 0.01390), (0.01255, 0.01390), (0.01255, 0.01405), (0, 0.01405)], seg=96), True),
            ("accent", lathe([(0.0146, 0.0119), (0.0150, 0.0119), (BAND_R, 0.0122), (BAND_R, 0.0158), (0.0150, 0.0161), (0.0146, 0.0161)], seg=96), True),
            ("print", text("0.22 µm  PVDF", BAND_R + 0.00005, 0.0, 0.01395, 0.0027), False)]
    for a in (0, math.pi):      # the two lugs of a lock connector
        body.append(("milky_pp", box((0.0034, 0, MOUTH_Z - 0.0008), (0.0010, 0.0034, 0.0012), 0.0002, Matrix.Rotation(a, 4, "Z")), True))
    for i in range(12):         # stiffening ribs under the housing
        body.append(("milky_pp", box((0.0092, 0, 0.0102), (0.0086, 0.0006, 0.0014), 0.0002, Matrix.Rotation(2 * math.pi * i / 12, 4, "Z")), True))
    return {"housing": body}


# name, link, origin, rpy, purpose
FRAMES = [
    ("housing_grip", "housing", (0, 0, 0.0140), (0, 0, 0), "grasp"),
    ("syringe_seat", "housing", (0, 0, MOUTH_Z - SEAT), (0, 0, 0), "tool_attachment"),
    ("outlet", "housing", (0, 0, 0), (math.pi, 0, 0), "dispense_outlet"),
]


def collisions():
    """The inlet is a ring of boxes, open for the cone of a syringe."""
    return {"housing": [cyl((0, 0, 0.0040), 0.0021, 0.0080), cyl((0, 0, 0.0100), 0.0130, 0.0040), cyl((0, 0, 0.0140), BAND_R, 0.0050), cyl((0, 0, 0.0175), 0.0060, 0.0030)]
            + ring(0.0033, 0.0011, 0.0190, MOUTH_Z, 8)}


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    run(Model("syringe_filter", parts(), {}, FRAMES, collisions(), [{}]))


if __name__ == "__main__":
    main()
