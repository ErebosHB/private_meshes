"""Build object #177, the rack of 96 pipette tips, in objects/laboratory/pipette_tip_rack/.

    blender --background --factory-startup --python scripts/build_pipette_tip_rack.py

See laboratory_model.py for the outputs and options. All dimensions are metres. The tips are loose
bodies (piece.urdf, contents.json) and are the same tip as the one fitted to #176.
"""
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from laboratory_model import (TIP_HOLE_R, TIP_L, TIP_SHOULDER, Model, Pieces, box, cut, front_text, lathe, pipette_tip,  # noqa: E402
                              pipette_tip_collisions, rounded_box, run, top_text)

PITCH, ROWS, COLUMNS = 0.0090, "ABCDEFGH", 12
HX, HY = 0.0610, 0.0420        # half width and depth of the box
DECK_Z = 0.0640                # top of the tray; the tips hang in it
TOP_Z = 0.0790
HINGE = (0, 0.0440, 0.0643)
TIP_Z = DECK_Z - TIP_SHOULDER + 0.0001
ACROSS_X = Matrix.Rotation(math.pi / 2, 4, "Y")            # local Z -> X


def hole(row, column):
    """Centre of a hole: A1 is at the back left, rows run to the front, columns to the right."""
    return ((column - (COLUMNS - 1) / 2) * PITCH, ((len(ROWS) - 1) / 2 - row) * PITCH)


HOLES = {f"{name}{c + 1}": hole(r, c) for r, name in enumerate(ROWS) for c in range(COLUMNS)}


def barrel(x, length, y, z):
    return lathe([(0, -length / 2), (0.0017, -length / 2), (0.0017, length / 2), (0, length / 2)], Matrix.Translation((x, y, z)) @ ACROSS_X, seg=24)


def parts():
    """{link: [(material, bmesh, has_mass)]}, each in its link frame."""
    base = rounded_box([(HX - 0.0015, HY - 0.0015, 0.0045, 0.0), (HX, HY, 0.0060, 0.0015), (HX, HY, 0.0060, DECK_Z), (HX - 0.0014, HY - 0.0014, 0.0046, DECK_Z),
                        (HX - 0.0014, HY - 0.0014, 0.0046, 0.0020), (HX - 0.0019, HY - 0.0019, 0.0041, 0.0015)])
    holes = bmesh.new()
    for x, y in HOLES.values():
        bmesh.ops.create_cone(holes, cap_ends=True, segments=32, radius1=TIP_HOLE_R, radius2=TIP_HOLE_R, depth=0.0060, matrix=Matrix.Translation((x, y, DECK_Z - 0.0010)))
    tray = cut(rounded_box([(HX - 0.0016, HY - 0.0016, 0.0044, DECK_Z - 0.0020), (HX - 0.0016, HY - 0.0016, 0.0044, DECK_Z)]), holes)
    body = [("board", base, True), ("accent", tray, True)]
    for x in (-0.0300, 0.0300):
        body.append(("board", barrel(x, 0.0140, HINGE[1], HINGE[2]), True))
        body.append(("board", box((x, 0.0427, 0.0620), (0.0130, 0.0020, 0.0040), 0.0003), True))
    for r, name in enumerate(ROWS):
        body.append(("print", top_text(name, (-0.0561, hole(r, 0)[1], DECK_Z + 0.00006), 0.0038), False))
    for c in range(COLUMNS):
        body.append(("print", top_text(str(c + 1), (hole(0, c)[0], 0.0380, DECK_Z + 0.00006), 0.0030), False))
    body.append(("dark", front_text("50–1000 µl", (0.0310, -HY - 0.00006, 0.0330), 0.0070), False))
    body.append(("accent", box((-0.0180, -HY - 0.0001, 0.0320), (0.0560, 0.0006, 0.0240), 0.0002), True))
    body.append(("print", box((-0.0180, -HY - 0.0004, 0.0320), (0.0520, 0.0004, 0.0200), 0.0001), False))

    # everything below is given in the closed position, then moved into the hinge frame
    lid = [("clear_pp", rounded_box([(HX - 0.0018, HY - 0.0018, 0.0042, TOP_Z), (HX, HY, 0.0060, TOP_Z - 0.0016), (HX, HY, 0.0060, HINGE[2]), (HX - 0.0012, HY - 0.0012, 0.0048, HINGE[2]),
                                     (HX - 0.0012, HY - 0.0012, 0.0048, TOP_Z - 0.0018), (HX - 0.0020, HY - 0.0020, 0.0040, TOP_Z - 0.0012)]), True),
           ("clear_pp", barrel(0, 0.0420, HINGE[1], HINGE[2]), True),
           ("clear_pp", box((0, 0.0428, 0.0657), (0.0400, 0.0020, 0.0020), 0.0003), True),
           ("accent", box((0, -HY - 0.0010, 0.0668), (0.0240, 0.0022, 0.0036), 0.0004), True),
           ("accent", box((0, -HY - 0.0012, 0.0625), (0.0240, 0.0016, 0.0090), 0.0005), True)]
    for _, bm, _ in lid:
        bmesh.ops.translate(bm, verts=bm.verts, vec=[-v for v in HINGE])
    return {"body": body, "lid": lid}


# child: parent, type, origin, axis, lower, upper, inspection position
JOINTS = {"lid": ("body", "revolute", HINGE, (-1, 0, 0), 0.0, 1.92, 1.75)}
# name, link, origin, rpy, purpose
FRAMES = [
    ("box_grip", "body", (0, 0, 0.0320), (0, 0, 0), "grasp"),
    ("tips_volume", "body", (0, 0, 0.0330), (0, 0, 0), "container_volume"),
    ("tip_a1", "body", (*HOLES["A1"], TIP_Z), (0, 0, 0), "tip_pickup"),
    ("lid_tab", "lid", (0, -HY - 0.0020 - HINGE[1], 0.0600 - HINGE[2]), (0, 0, 0), "grasp"),
    ("lid_top", "lid", (0, -HINGE[1], TOP_Z - HINGE[2]), (0, 0, 0), "place_surface"),
]


def collisions():
    """The tray is a grid of bars, so every hole stays open for its tip. The square openings are narrower
    than the round holes to give the tip collar a ledge (see pipette_tip_collisions)."""
    half = 0.0033
    body = [("box", (0, 0, 0.00075), (0, 0, 0), (2 * HX, 2 * HY, 0.0015))]
    for s in (-1, 1):
        body.append(("box", (0, s * (HY - 0.0007), DECK_Z / 2), (0, 0, 0), (2 * HX, 0.0014, DECK_Z)))
        body.append(("box", (s * (HX - 0.0007), 0, DECK_Z / 2), (0, 0, 0), (0.0014, 2 * HY, DECK_Z)))
    for n, limit, axis in ((len(ROWS), HY - 0.0014, 1), (COLUMNS, HX - 0.0014, 0)):
        first = -(n - 1) / 2 * PITCH
        edges = [(-limit, first - half)] + [(first + k * PITCH + half, first + (k + 1) * PITCH - half) for k in range(n - 1)] + [(-first + half, limit)]
        for a, b in edges:
            c, size = [0, 0, DECK_Z - 0.0010], [2 * (HX - 0.0014), 2 * (HY - 0.0014), 0.0020]
            c[axis], size[axis] = (a + b) / 2, b - a
            body.append(("box", tuple(c), (0, 0, 0), tuple(size)))
    lid = [("box", (0, 0, TOP_Z - 0.0006), (0, 0, 0), (2 * HX, 2 * HY, 0.0012)), ("box", (0, -HY - 0.0012, 0.0633), (0, 0, 0), (0.0240, 0.0016, 0.0106))]
    z, h = (HINGE[2] + TOP_Z) / 2, TOP_Z - HINGE[2]
    for s in (-1, 1):
        lid.append(("box", (0, s * (HY - 0.0006), z), (0, 0, 0), (2 * HX, 0.0012, h)))
        lid.append(("box", (s * (HX - 0.0006), 0, z), (0, 0, 0), (0.0012, 2 * HY, h)))
    lid = [(kind, tuple(a - b for a, b in zip(c, HINGE)), rpy, size) for kind, c, rpy, size in lid]
    return {"body": body, "lid": lid}


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tips = Pieces("pipette tip", pipette_tip(seg=32, ribs=8), pipette_tip_collisions(), [[x, y, TIP_Z, 0, 0, 0, 1] for x, y in HOLES.values()], list(HOLES))
    sweeps = [dict(lid=1.92 * i / 16) for i in range(17)]
    run(Model("pipette_tip_rack", parts(), JOINTS, FRAMES, collisions(), sweeps, pieces=tips))


if __name__ == "__main__":
    main()
