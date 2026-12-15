"""Build object #178, a refill rack of 96 long pipette tips in a reusable base, in objects/laboratory/refill_tip_rack/.

    blender --background --factory-startup --python scripts/build_refill_tip_rack.py

See laboratory_model.py for the outputs and options. All dimensions are metres. The tips are loose bodies
(piece.urdf, contents.json). refill.urdf is the insert on its own, as a free body for swapping an empty one.
"""
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from laboratory_model import (ROOT, TIP_HOLE_R, Model, Pieces, box, cut, cyl, front_text, grid_bars, inertia, link_xml,  # noqa: E402
                              pipette_tip, ring, rounded_box, run, tip_level, tip_volume, top_text)

SLUG = "refill_tip_rack"
PITCH, ROWS, COLUMNS = 0.0090, "ABCDEFGH", 12

# 1250 ul tip, (r, z) from the outlet up
L, SHOULDER = 0.1020, 0.0901
OUTER = [(0.0007, 0.0), (0.00135, 0.0160), (0.00265, 0.0480), (0.00355, 0.0800), (0.00365, 0.0895), (0.0042, 0.0910), (0.0042, L)]
INNER = [(0.0004, 0.0), (0.0009, 0.0160), (0.0022, 0.0480), (0.0031, 0.0800), (0.0032, 0.0895), (0.0037, 0.0915), (0.0038, L)]
MARKS = (100, 250, 500, 1000)

# base: microplate footprint, open at the top, finger notches in the short sides
BX, BY, WALL, FLOOR = 0.06388, 0.04274, 0.0020, 0.0020
RIM = 0.0867
NOTCH_W, NOTCH_Z = 0.0200, 0.0690        # half width, lower edge
# insert, in its own frame: origin at the bottom of the skirt, which is also the height at which it stands alone
SEAT = 0.0030
FLANGE, FLANGE_T, FX, FY = RIM - SEAT + 0.0001, 0.0008, 0.0630, 0.0420
DECK = 0.0927
TIP_Z = DECK - SHOULDER + 0.0001
LIFT = 0.1000


def hole(row, column):
    """Centre of a hole: A1 is at the back left, rows run to the front, columns to the right."""
    return ((column - (COLUMNS - 1) / 2) * PITCH, ((len(ROWS) - 1) / 2 - row) * PITCH)


HOLES = {f"{name}{c + 1}": hole(r, c) for r, name in enumerate(ROWS) for c in range(COLUMNS)}


def parts():
    """{link: [(material, bmesh, has_mass)]}, each in its link frame."""
    ix, iy = BX - WALL, BY - WALL
    shell = rounded_box([(BX - 0.0012, BY - 0.0012, 0.0050, 0.0), (BX, BY, 0.0060, 0.0012), (BX, BY, 0.0060, RIM - 0.0006), (BX - 0.0006, BY - 0.0006, 0.0054, RIM),
                         (ix + 0.0004, iy + 0.0004, 0.0044, RIM), (ix, iy, 0.0040, RIM - 0.0004), (ix, iy, 0.0040, FLOOR)])
    shell = cut(shell, box((0, 0, (NOTCH_Z + 0.1) / 2), (0.2000, 2 * NOTCH_W, 0.1 - NOTCH_Z), 0.0040))
    base = [("board", shell, True),
            ("accent", box((-0.0180, -BY - 0.0001, 0.0400), (0.0560, 0.0006, 0.0240), 0.0002), True),
            ("print", box((-0.0180, -BY - 0.0004, 0.0400), (0.0520, 0.0004, 0.0200), 0.0001), False),
            ("dark", front_text("1250 µl", (0.0330, -BY - 0.00006, 0.0410), 0.0080), False)]
    for s in (-1, 1):       # grip pads below the notches
        base.append(("accent", box((s * (BX - 0.0003), 0, NOTCH_Z - 0.0060), (0.0008, 0.0320, 0.0050), 0.0003), True))

    tray = rounded_box([(0.0548, 0.0371, 0.0040, DECK - 0.0010), (0.0554, 0.0376, 0.0044, FLANGE + 0.0002), (0.0563, 0.0391, 0.0050, FLANGE - 0.0006), (0.0549, 0.0374, 0.0040, 0.0),
                        (0.0555, 0.0380, 0.0046, 0.0), (0.0570, 0.0398, 0.0056, FLANGE), (FX, FY, 0.0055, FLANGE), (FX, FY, 0.0055, FLANGE + FLANGE_T),
                        (0.0562, 0.0384, 0.0052, FLANGE + FLANGE_T), (0.0558, 0.0381, 0.0050, DECK - 0.0006), (0.0553, 0.0376, 0.0045, DECK)])
    holes = bmesh.new()
    for x, y in HOLES.values():
        bmesh.ops.create_cone(holes, cap_ends=True, segments=32, radius1=TIP_HOLE_R, radius2=TIP_HOLE_R, depth=0.0040, matrix=Matrix.Translation((x, y, DECK - 0.0005)))
    insert = [("clear_pet", cut(tray, holes), True)]
    z = FLANGE + FLANGE_T + 0.00006
    for r, name in enumerate(ROWS):
        insert.append(("dark", top_text(name, (-0.0597, hole(r, 0)[1], z), 0.0038), False))
    for c in range(COLUMNS):
        insert.append(("dark", top_text(str(c + 1), (hole(0, c)[0], 0.0402, z), 0.0026), False))
    return {"base": base, "insert": insert}


# child: parent, type, origin, axis, lower, upper, inspection position
JOINTS = {"insert": ("base", "prismatic", (0, 0, SEAT), (0, 0, 1), 0.0, LIFT, 0.0550)}
# name, link, origin, rpy, purpose
FRAMES = [
    ("base_grip", "base", (0, 0, 0.0400), (0, 0, 0), "grasp"),
    ("insert_seat", "base", (0, 0, SEAT), (0, 0, 0), "insert_seat"),
    ("insert_grip", "insert", (0, 0, FLANGE), (0, 0, 0), "grasp"),
    ("tips_volume", "insert", (0, 0, 0.0450), (0, 0, 0), "container_volume"),
    ("tip_a1", "insert", (*HOLES["A1"], TIP_Z), (0, 0, 0), "tip_pickup"),
]


def collisions():
    base = [("box", (0, 0, FLOOR / 2), (0, 0, 0), (2 * BX, 2 * BY, FLOOR))]
    side = BY - NOTCH_W
    for s in (-1, 1):
        base.append(("box", (0, s * (BY - WALL / 2), RIM / 2), (0, 0, 0), (2 * BX, WALL, RIM)))
        base.append(("box", (s * (BX - WALL / 2), 0, NOTCH_Z / 2), (0, 0, 0), (WALL, 2 * BY, NOTCH_Z)))
        for t in (-1, 1):
            base.append(("box", (s * (BX - WALL / 2), t * (NOTCH_W + side / 2), (NOTCH_Z + RIM) / 2), (0, 0, 0), (WALL, side, RIM - NOTCH_Z)))
    # square openings narrower than the round holes give the tip collar a ledge, as in #177
    insert = grid_bars(len(ROWS), COLUMNS, PITCH, 0.0033, 0.0555, 0.0378, DECK - 0.0010, DECK)
    tx, ty = math.atan2(0.0015, FLANGE), math.atan2(0.0018, FLANGE)       # draft of the skirt
    z, h = FLANGE + FLANGE_T / 2, DECK - FLANGE
    for s in (-1, 1):
        insert.append(("box", (s * 0.05595, 0, FLANGE / 2), (0, s * tx, 0), (0.0006, 0.0760, FLANGE)))
        insert.append(("box", (0, s * 0.0386, FLANGE / 2), (-s * ty, 0, 0), (0.1110, 0.0006, FLANGE)))
        insert.append(("box", (s * 0.0557, 0, FLANGE + h / 2), (0, 0, 0), (0.0006, 0.0762, h)))
        insert.append(("box", (0, s * 0.0379, FLANGE + h / 2), (0, 0, 0), (0.1116, 0.0006, h)))
        insert.append(("box", (s * (FX + 0.0560) / 2, 0, z), (0, 0, 0), (FX - 0.0560, 2 * FY, FLANGE_T)))
        insert.append(("box", (0, s * (FY + 0.0382) / 2, z), (0, 0, 0), (2 * FX, FY - 0.0382, FLANGE_T)))
    return {"base": base, "insert": insert}


def tip_collisions():
    """Slimmer than the tip below the shoulder, see pipette_tip_collisions."""
    return ([cyl((0, 0, 0.0160), 0.0011, 0.0320)] + ring(0.0020, 0.0006, 0.0320, 0.0620, 8) + ring(0.0029, 0.0006, 0.0620, 0.0892, 8)
            + ring(0.0040, 0.0004, SHOULDER - 0.0001, L, 8))


def write_refill(model, folder):
    """The insert as a free body, with the same frames as in model.urdf."""
    out = ['<?xml version="1.0"?>', f'<robot name="{SLUG}_refill">', *link_xml(f"{SLUG}_insert", inertia(model.parts["insert"]), model.collisions["insert"])]
    full = (folder / "model.urdf").read_text(encoding="utf-8").splitlines()
    for name, link, *_ in model.frames:
        if link == "insert":
            out += [line for line in full if f'"{SLUG}_{name}"' in line or f'"{SLUG}_{name}_fixed"' in line]
    (folder / "refill.urdf").write_text("\n".join(out + ["</robot>"]) + "\n", encoding="utf-8")
    path = folder / "contents.json"
    head, names = path.read_text(encoding="utf-8").split(' "names":', 1)
    path.write_text(head + f' "refill_urdf": "refill.urdf",\n "refill_origin": {json.dumps([0, 0, SEAT])},\n "names":' + names, encoding="utf-8")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    print("TIP ul to 89.5 mm", round(tip_volume(0.0895, INNER)), {ul: round(tip_level(ul, INNER) * 1e3, 1) for ul in (*MARKS, 1250)})
    tips = Pieces("pipette tip", pipette_tip(32, 8, OUTER, INNER, MARKS), tip_collisions(),
                  [[x, y, SEAT + TIP_Z, 0, 0, 0, 1] for x, y in HOLES.values()], list(HOLES), carrier="insert")
    model = Model(SLUG, parts(), JOINTS, FRAMES, collisions(), [dict(insert=LIFT * i / 20) for i in range(21)], pieces=tips)
    run(model)
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    write_refill(model, Path(args[args.index("--out") + 1]) if "--out" in args else ROOT / "objects" / "laboratory" / SLUG)


if __name__ == "__main__":
    main()
