"""Build object #175, the screw-cap laboratory bottle, in objects/laboratory/laboratory_bottle/.

    blender --background --factory-startup --python scripts/build_laboratory_bottle.py

See laboratory_model.py for the outputs and options. All dimensions are metres. The glass is the
bottle of #174 (bottle-top dispenser) with its neck thread showing.
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from laboratory_model import Model, bottle_profile, box, cone_ring, cyl, lathe, patch, ring, run, text, thread  # noqa: E402

RIM_Z = 0.2250                 # top of the glass
CAP_Z = 0.2040                 # lower edge of the closed cap
CAP_H = 0.0260                 # 230 mm overall with the cap on
RING_Z = 0.2194                # lower edge of the pouring ring on the neck
PITCH = 0.0040                 # thread pitch: cap lift per turn
CAP_LIFT, RING_LIFT = 0.0600, 0.0300
Z = (0, 0, 1)


def graduation_z(ml):
    """Liquid level for a volume, from the straight part of the inner wall."""
    return 0.0060 + ml * 1e-6 / (math.pi * 0.0475 ** 2)


def parts():
    """{link: [(material, bmesh, has_mass)]}, each in its link frame."""
    body = [("glass", lathe(bottle_profile(), seg=96), True),
            ("glass", thread(0.0205, 0.0222, 0.2062, PITCH, 2.25, 0.0026), True)]
    r = 0.05062
    for ml in range(100, 1000, 100):
        z = graduation_z(ml)
        body.append(("dark", patch(r, math.radians(34), math.radians(54), z - 0.0003, z + 0.0003), False))
        body.append(("dark", text(str(ml), r, math.radians(61), z, 0.0056), False))
    body.append(("dark", text("ml", r, math.radians(61), graduation_z(960), 0.0050), False))
    body.append(("dark", text("1000 ml", r, math.radians(3), 0.0985, 0.0066), False))
    body.append(("print", patch(r, math.radians(-17), math.radians(23), 0.0500, 0.0920), False))
    for z in (0.0500, 0.0920):
        body.append(("dark", patch(r + 0.00004, math.radians(-17), math.radians(23), z - 0.0002, z + 0.0002), False))

    # the sleeve grips the outside of the rim, the flange covers it and ends in a drip lip
    top = RIM_Z - RING_Z
    pouring_ring = [("accent", lathe([(0.0208, 0.0), (0.0214, 0.0), (0.0217, 0.0004), (0.0217, top + 0.0007), (0.0220, top + 0.0017),
                                      (0.0217, top + 0.0022), (0.0205, top + 0.0017), (0.0170, top + 0.0011), (0.0156, top + 0.0006),
                                      (0.0153, top + 0.0003), (0.0158, top + 0.0002), (0.0208, top + 0.0002)], seg=96), True)]

    inside = CAP_H - 0.0020
    cap = [("accent", lathe([(0, CAP_H - 0.0006), (0.0195, CAP_H - 0.0006), (0.0203, CAP_H), (0.0244, CAP_H), (0.0254, CAP_H - 0.0010),
                             (0.0258, 0.0052), (0.0268, 0.0044), (0.0268, 0.0004), (0.0264, 0.0), (0.0228, 0.0), (0.0228, inside),
                             (0, inside)], seg=96), True),
           # integrated lip seal, pressing on the bore of the pouring ring
           ("accent", lathe([(0.0136, inside - 0.0012), (0.0144, inside - 0.0012), (0.0148, inside + 0.0002), (0.0136, inside + 0.0002)], seg=96), True)]
    for i in range(40):
        cap.append(("accent", box((0.0259, 0, 0.0145), (0.0016, 0.0020, 0.0190), 0.0005, Matrix.Rotation(2 * math.pi * i / 40, 4, "Z")), True))
    # a small disc hidden inside the cap top gives the lifting carriage a mass of its own
    carriage = [("accent", lathe([(0, inside + 0.0003), (0.0120, inside + 0.0003), (0.0120, inside + 0.0011), (0, inside + 0.0011)], seg=48), True)]
    return {"body": body, "pouring_ring": pouring_ring, "cap_carriage": carriage, "cap": cap}


# child: parent, type, origin, axis, lower, upper, inspection position
JOINTS = {
    "pouring_ring": ("body", "prismatic", (0, 0, RING_Z), Z, 0.0, RING_LIFT, 0.0160),
    "cap_carriage": ("body", "prismatic", (0, 0, CAP_Z), Z, 0.0, CAP_LIFT, 0.0500),
    "cap": ("cap_carriage", "continuous", (0, 0, 0), Z, None, None, 0.0),
}
# name, link, origin, rpy, purpose
FRAMES = [
    ("contents_volume", "body", (0, 0, 0.0800), (0, 0, 0), "container_volume"),
    ("bottle_grip", "body", (0, 0, 0.0850), (0, -math.pi / 2, 0), "grasp"),
    ("neck_thread", "body", (0, 0, RIM_Z), (0, 0, 0), "tool_attachment"),
    ("cap_grip", "cap", (0, 0, 0.0140), (0, 0, 0), "grasp"),
    ("pouring_ring_grip", "pouring_ring", (0, 0, 0.0040), (0, 0, 0), "grasp"),
    ("pour_edge", "pouring_ring", (0, -0.0220, RIM_Z - RING_Z + 0.0017), (0, 0, 0), "pour_edge"),
]


def collisions():
    """Rings of boxes keep the bottle, its neck, the pouring ring and the cap hollow."""
    return {
        "body": [cyl((0, 0, 0.0030), 0.0505, 0.0060)] + ring(0.0505, 0.0030, 0.0060, 0.1520)
        + cone_ring(0.0500, 0.1520, 0.0250, 0.1800, 0.0030) + ring(0.0250, 0.0050, 0.1800, 0.2030, 8) + ring(0.0205, 0.0045, 0.2030, RIM_Z),
        "pouring_ring": ring(0.0218, 0.0010, 0.0, 0.0056) + ring(0.0218, 0.0060, 0.0057, 0.0074),
        "cap_carriage": [],
        "cap": ring(0.0264, 0.0034, 0.0, 0.0238) + [cyl((0, 0, 0.0250), 0.0262, 0.0020)],
    }


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sweeps = [dict(cap_carriage=c, pouring_ring=p, cap=q) for c in (0, 0.004, 0.012, 0.024, 0.030, CAP_LIFT)
              for p in (0, 0.004, 0.012, 0.024, RING_LIFT) for q in (0, 0.4) if p <= c]      # the cap comes off before the ring
    contacts = {frozenset(("cap_carriage", "cap"))}          # the carriage is embedded in the cap
    run(Model("laboratory_bottle", parts(), JOINTS, FRAMES, collisions(), sweeps, contacts))


if __name__ == "__main__":
    main()
