"""Build object #174, the bottle-top dispenser, in objects/laboratory/bottle_top_dispenser/.

    blender --background --factory-startup --python scripts/build_bottle_top_dispenser.py

See laboratory_model.py for the outputs and options. All dimensions are metres. The volume scale
follows from the cylinder bore: the piston rises 1 ml per 1 ml / (pi * BORE_R**2), and the volume
slider moves down by the same distance.
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from laboratory_model import (ALONG_NEG_X, ALONG_NEG_Y, Model, ball, bottle_profile, box, cone_ring, cut, cyl,  # noqa: E402
                              lathe, patch, ring, run, text)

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


def parts():
    """{link: [(material, bmesh, has_mass)]}, each in its link frame."""
    body = []
    body.append(("glass", lathe(bottle_profile(), seg=96), True))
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


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sweeps = [dict(piston_head=s * STROKE, volume_slider=v * SLIDE, recirculation_valve=k * 1.57, nozzle=k * 0.7, nozzle_cap=s * 2.6)
              for s in (0, 0.25, 0.5, 0.75, 1) for v in (0, 0.5, 1) for k in (0, 0.5, 1)
              if s * STROKE <= (V_MIN + v * (V_MAX - V_MIN)) * PER_ML + 1e-6]     # the slider limits the stroke
    contacts = {frozenset(("valve_block", "nozzle")),       # ball seated in the arm
                frozenset(("nozzle", "nozzle_cap"))}        # hinge lug
    run(Model("bottle_top_dispenser", parts(), JOINTS, FRAMES, collisions(), sweeps, contacts))


if __name__ == "__main__":
    main()
