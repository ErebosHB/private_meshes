"""Build object #180, the 120 ml sample cup with a screw cap, in objects/laboratory/sample_cup/.

    blender --background --factory-startup --python scripts/build_sample_cup.py

See laboratory_model.py for the outputs and options. All dimensions are metres. The cap works like the one of #175.
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from laboratory_model import Model, box, cone_ring, cyl, lathe, patch, profile_radius, ring, run, text, thread  # noqa: E402
from laboratory_model import tip_level as fill_level, tip_volume as fill_volume  # noqa: E402

RIM_Z = 0.0698                 # top of the cup
CAP_Z, CAP_H = 0.0568, 0.0150  # lower edge and height of the closed cap: 71.8 mm overall
CAP_R = 0.03125
PITCH, TURNS = 0.0045, 1.25
CAP_LIFT = 0.0400
Z = (0, 0, 1)

# (r, z) of the tapered wall, and of the space inside from the floor up
OUTER = [(0.0259, 0.0010), (0.0272, 0.0540), (0.0274, RIM_Z)]
INNER = [(0.0229, 0.0022), (0.0247, 0.0035), (0.0261, 0.0560), (0.0262, RIM_Z)]


def mark(phi0, phi1, z0, z1, off=0.00008):
    """Printed or moulded mark on the tapered wall; angles in degrees."""
    return patch(profile_radius(OUTER, z0) + off, math.radians(phi0), math.radians(phi1), z0, z1, profile_radius(OUTER, z1) + off)


def parts():
    """{link: [(material, bmesh, has_mass)]}, each in its link frame."""
    wall = [(0, 0.0010), (0.0228, 0.0010), (0.0236, 0.0), (0.0252, 0.0), *OUTER[:2], (0.0290, 0.0545), (0.0294, 0.0549), (0.0294, 0.0556), (0.0290, 0.0560), (0.0273, 0.0562),
            (0.0274, RIM_Z - 0.0004), (0.0271, RIM_Z), (0.0265, RIM_Z), (0.0262, RIM_Z - 0.0004)]
    body = [("milky_pp", lathe(wall + INNER[-2::-1] + [(0, INNER[0][1])], seg=96), True),
            ("milky_pp", thread(0.0274, 0.0285, 0.0595, PITCH, TURNS, 0.0020), True)]
    for ml in range(10, 101, 10):
        z = fill_level(ml * 1000, INNER)
        major = ml % 20 == 0
        body.append(("grey", mark(42, 60 if major else 51, z - 0.00022, z + 0.00022), False))
        if major:
            body.append(("grey", text(f"{ml} ml" if ml == 100 else str(ml), profile_radius(OUTER, z) + 0.00018, math.radians(76 if ml == 100 else 69), z, 0.0040), False))
    body.append(("print", mark(-38, 30, 0.0140, 0.0400), False))
    for z in (0.0140, 0.0400):
        body.append(("grey", mark(-38, 30, z - 0.00015, z + 0.00015, 0.00012), False))
    for z in (0.0220, 0.0300):
        body.append(("grey", mark(-33, 25, z - 0.00008, z + 0.00008, 0.00012), False))

    inside = CAP_H - 0.0014
    cap = [("accent", lathe([(0, CAP_H - 0.0005), (0.0262, CAP_H - 0.0005), (0.0268, CAP_H), (0.0299, CAP_H), (0.0307, CAP_H - 0.0008), (0.0307, 0.0012), (CAP_R, 0.0008),
                             (CAP_R, 0.0002), (CAP_R - 0.0002, 0.0), (0.0292, 0.0), (0.0292, inside), (0, inside)], seg=96), True),
           # sealing lip in the bore of the cup
           ("accent", lathe([(0.0247, inside - 0.0030), (0.0254, inside - 0.0030), (0.0258, inside + 0.0002), (0.0247, inside + 0.0002)], seg=96), True)]
    for i in range(72):
        cap.append(("accent", box((CAP_R - 0.00055, 0, 0.0073), (0.0011, 0.0011, 0.0125), 0.0003, Matrix.Rotation(2 * math.pi * i / 72, 4, "Z")), True))
    # a small disc hidden inside the cap top gives the lifting carriage a mass of its own
    carriage = [("accent", lathe([(0, inside + 0.0002), (0.0150, inside + 0.0002), (0.0150, inside + 0.0007), (0, inside + 0.0007)], seg=48), True)]
    return {"body": body, "cap_carriage": carriage, "cap": cap}


# child: parent, type, origin, axis, lower, upper, inspection position
JOINTS = {
    "cap_carriage": ("body", "prismatic", (0, 0, CAP_Z), Z, 0.0, CAP_LIFT, 0.0300),
    "cap": ("cap_carriage", "continuous", (0, 0, 0), Z, None, None, 0.0),
}
# name, link, origin, rpy, purpose
FRAMES = [
    ("contents_volume", "body", (0, 0, 0.0300), (0, 0, 0), "container_volume"),
    ("cup_grip", "body", (0, 0, 0.0300), (0, -math.pi / 2, 0), "grasp"),
    ("pour_edge", "body", (0, -0.0268, RIM_Z), (0, 0, 0), "pour_edge"),
    ("cap_seat", "body", (0, 0, CAP_Z), (0, 0, 0), "tool_attachment"),
    ("cap_grip", "cap", (0, 0, 0.0075), (0, 0, 0), "grasp"),
]


def collisions():
    """Rings of boxes keep the cup and the cap hollow."""
    return {
        "body": [cyl((0, 0, 0.0011), 0.0254, 0.0022)] + cone_ring(0.0257, 0.0022, 0.0272, 0.0562, 0.0014, 16) + ring(0.0280, 0.0018, 0.0562, RIM_Z, 16),
        "cap_carriage": [],
        "cap": ring(CAP_R - 0.0002, 0.0018, 0.0, CAP_H - 0.0014, 16) + [cyl((0, 0, CAP_H - 0.0007), 0.0310, 0.0014)],
    }


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    print("CUP ml to the rim", round(fill_volume(RIM_Z, INNER) / 1000), {ml: round(fill_level(ml * 1000, INNER) * 1e3, 1) for ml in (50, 100, 120)})
    sweeps = [dict(cap_carriage=CAP_LIFT * i / 20, cap=q) for i in range(21) for q in (0, 0.4, 2.0)]
    run(Model("sample_cup", parts(), JOINTS, FRAMES, collisions(), sweeps, {frozenset(("cap_carriage", "cap"))}))     # the carriage is embedded in the cap


if __name__ == "__main__":
    main()
