"""Peel, cut and pit the avocado in MuJoCo, and check that it behaves.

    python3 scripts/avocado_mujoco_demo.py [--model objects/produce/avocado] [--frames out_dir]

The avocado lies on a table, the half holding the pit down, and is held by its
upper half. A gripper grabs the skin tile at the stem end of the strip facing up
and pulls it back toward the base, tearing the strip off tile by tile; the rest of
the skin stays on. Then the fruit is cut, the upper half lifted away, the pit
lifted out of its cavity (it collides with the flesh throughout) and the stem
slice of the lower half cut off and lifted away. --frames saves a picture of each
stage. Exits non-zero if the fruit falls apart at rest, the strip does not peel,
other skin tears off, the pit does not come free or the slice does not come off.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import mujoco
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from produce_peeling import Peeler  # noqa: E402

# No prefix: MuJoCo 3.x does not prefix the bone names of skins when attaching.
PREFIX = ""


def lying_quat(model_dir: Path):
    """On its side, long axis along world x, stem toward +x; the half holding the pit down."""
    quat = np.array([math.cos(math.pi / 4), 0, math.sin(math.pi / 4), 0])
    pit = json.loads((model_dir / "mujoco_peel.json").read_text())["constraints"]["pit"]
    if pit["side"] == "left":  # the left half (x < 0) would face up: turn it over
        mujoco.mju_mulQuat(quat, quat.copy(), np.array([0.0, 0, 0, 1]))
    return quat


def build_scene(model_dir: Path):
    spec = mujoco.MjSpec()
    spec.visual.global_.offwidth, spec.visual.global_.offheight = 960, 720
    world = spec.worldbody
    world.add_geom(type=mujoco.mjtGeom.mjGEOM_PLANE, size=[0.5, 0.5, 0.01], rgba=[0.75, 0.75, 0.73, 1])
    world.add_light(pos=[0.1, -0.2, 0.6], dir=[-0.1, 0.3, -1], diffuse=[0.8, 0.8, 0.8])
    world.add_light(pos=[-0.3, 0.2, 0.5], dir=[0.5, -0.3, -1], diffuse=[0.3, 0.3, 0.3])
    world.add_camera(name="view", pos=[0.0, -0.28, 0.2], xyaxes=[1, 0, 0, 0, 0.58, 0.81])

    fruit = mujoco.MjSpec.from_file(str(model_dir / "model.xml"))
    spec.option.timestep = fruit.option.timestep
    spec.option.integrator = fruit.option.integrator
    frame = world.add_frame(pos=[-0.055, 0, 0.034], quat=lying_quat(model_dir))
    spec.attach(fruit, prefix=PREFIX, frame=frame)

    gripper = world.add_body(name="gripper", mocap=True, pos=[0, 0, 0.3])
    gripper.add_geom(type=mujoco.mjtGeom.mjGEOM_SPHERE, size=[0.004], contype=0, conaffinity=0,
                     rgba=[0.2, 0.4, 0.9, 1])
    holder = world.add_body(name="holder", mocap=True)
    holder.add_geom(type=mujoco.mjtGeom.mjGEOM_SPHERE, size=[0.001], contype=0, conaffinity=0, rgba=[0, 0, 0, 0])
    return spec


def tile_world_pos(model, data, name):
    return data.xipos[mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, PREFIX + name)].copy()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=Path(__file__).resolve().parents[1] / "objects/produce/avocado")
    parser.add_argument("--frames", type=Path, help="write rendered key frames here")
    parser.add_argument("--strip", help="strip to peel, e.g. left_s3 (default: the one facing up)")
    args = parser.parse_args()

    if args.strip is None:
        probe = build_scene(args.model).compile()
        probe_data = mujoco.MjData(probe)
        mujoco.mj_forward(probe, probe_data)
        tiles = Peeler(probe, probe_data, args.model / "mujoco_peel.json", prefix=PREFIX).tiles
        pit = json.loads((args.model / "mujoco_peel.json").read_text())["constraints"]["pit"]
        upper = "right" if pit["side"] == "left" else "left"
        # A strip of the held upper half: pulling one of the free lower half drags it along.
        top = max((t for t in tiles if t["index"] == 0 and t["strip"].startswith(upper)),
                  key=lambda t: (probe_data.xmat[t["flesh"]].reshape(3, 3) @ t["normal"])[2])
        args.strip = top["strip"]
    spec = build_scene(args.model)
    description = json.loads((args.model / "mujoco_peel.json").read_text())
    pit_side = description["constraints"]["pit"]["side"]
    upper_side = "right" if pit_side == "left" else "left"
    held = description["flesh"][upper_side][1]
    side, strip = args.strip.split("_")
    grab = f"avocado_skin_{side}_{strip}_t0"
    for name, body1, body2 in (("grip", "gripper", grab), ("hold", "holder", held)):
        weld = spec.add_equality(type=mujoco.mjtEq.mjEQ_WELD, name=name, name1=body1, name2=PREFIX + body2,
                                 objtype=mujoco.mjtObj.mjOBJ_BODY, active=False, solref=[0.004, 1])
        # Zero anchor and identity relative pose: the bodies are welded where the mocap is put
        # at activation (MjSpec's default anchor is not zero).
        weld.data[0:10] = [0, 0, 0, 0, 0, 0, 1, 0, 0, 0]
    model = spec.compile()
    data = mujoco.MjData(model)
    peeler = Peeler(model, data, args.model / "mujoco_peel.json", prefix=PREFIX)
    renderer = None
    if args.frames:
        args.frames.mkdir(parents=True, exist_ok=True)
        renderer = mujoco.Renderer(model, 720, 960)

    def body(name):
        return mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, name)

    def equality(name):
        return mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_EQUALITY, name)

    def snapshot(tag):
        if renderer is None:
            return
        from PIL import Image
        renderer.update_scene(data, camera="view")
        Image.fromarray(renderer.render()).save(args.frames / f"{tag}.png")

    def run(seconds, mocap=None):
        released = []
        for i in range(int(seconds / model.opt.timestep)):
            if mocap:
                mocap(i * model.opt.timestep)
            mujoco.mj_step(model, data)
            released += peeler.step()
            if data.warning[mujoco.mjtWarning.mjWARN_BADQACC].number:
                raise SystemExit(f"simulation unstable at t={data.time:.3f}")
        return released

    def take(mocap, constraint, body_id):
        """Put a mocap body on a body and weld them together there."""
        mocap_id = model.body_mocapid[body(mocap)]
        model.eq_obj2id[equality(constraint)] = body_id
        data.mocap_pos[mocap_id], data.mocap_quat[mocap_id] = data.xpos[body_id], data.xquat[body_id]
        data.eq_active[equality(constraint)] = 1

    def move(mocap, offsets, seconds):
        """Move a mocap body through offsets from where it is, at constant speed."""
        mocap_id = model.body_mocapid[body(mocap)]
        path = np.array([data.mocap_pos[mocap_id].copy()] + [data.mocap_pos[mocap_id] + o for o in offsets])
        times = np.linspace(0, seconds, len(path))
        return run(seconds, lambda t: data.mocap_pos.__setitem__(
            mocap_id, [np.interp(t, times, path[:, a]) for a in range(3)]))

    failures = []
    mujoco.mj_forward(model, data)
    snapshot("0_rest")

    # 1. Rest on the table: nothing may tear off under gravity and contact.
    released = run(1.5)
    if released:
        failures.append(f"tiles released at rest: {released}")
    print(f"rest: {len(peeler.attached_tiles)} of {len(peeler.tiles)} tiles attached")

    # 2. Hold the upper half, grab the stem-end tile, pull it out and back over the fruit.
    take("holder", "hold", body(PREFIX + held))
    tile_body = body(PREFIX + grab)
    start = data.xpos[tile_body].copy()
    take("gripper", "grip", tile_body)
    flesh = body(PREFIX + held)
    rot = data.xmat[flesh].reshape(3, 3)
    tile = next(t for t in peeler.tiles if t["name"] == grab)
    outward = data.xmat[tile["flesh"]].reshape(3, 3) @ tile["normal"]
    to_base = -rot[:, 2]  # the fruit's long axis points from base to stem
    # Lift the tile off the skin, then draw it back over the fruit toward the base.
    waypoints = [0.02 * outward, 0.04 * outward + 0.06 * to_base,
                 0.05 * outward + 0.14 * to_base, 0.2 * to_base - [0, 0, 0.02]]
    released = []
    for k, (offset, seconds) in enumerate(zip(waypoints, [0.5, 1.0, 1.5, 1.0])):
        mocap_id = model.body_mocapid[body("gripper")]
        released += move("gripper", [start + offset - data.mocap_pos[mocap_id]], seconds)
        snapshot(f"{k + 1}_peel")
    strip_released = [n for n in released if args.strip in n]
    others = [n for n in released if args.strip not in n]
    strip_size = sum(t["strip"] == args.strip for t in peeler.tiles)
    print(f"peel: {len(strip_released)} of {strip_size} tiles of {args.strip} torn off, "
          f"{len(others)} from other strips")
    if len(strip_released) < 0.75 * strip_size:
        failures.append(f"strip {args.strip} did not peel: only {strip_released}")
    if others:
        failures.append(f"peeling tore off other skin: {others}")
    data.eq_active[equality("grip")] = 0

    # 3. Cut the fruit and set the upper half down beside the lower one; the skin stays on.
    peeler.cut()
    # The cut plane runs through the half's origin; lay the cut face down 3 mm above the table.
    down = 0.003 - data.xpos[body(PREFIX + held)][2]
    # Part the halves along the normal of the cut first, so the upper half clears the pit.
    away = data.xmat[body(PREFIX + held)].reshape(3, 3)[:, 0] * (-1 if upper_side == "left" else 1)
    released = move("holder", [0.02 * away], 0.4)
    released += move("holder", [[0, 0, 0.04], [0, 0.09, 0.04]], 1.0)
    released += move("holder", [[0, 0, down - 0.05]], 0.8)
    released += run(0.2)
    data.eq_active[equality("hold")] = 0
    released += run(0.3)
    snapshot("5_cut")

    # 4. Lift the pit out of its cavity in the lower half.
    pit = body(PREFIX + "avocado_pit")
    seat = body(PREFIX + peeler.pit_flesh)

    def pit_in_seat_frame():
        return data.xmat[seat].reshape(3, 3).T @ (data.xpos[pit] - data.xpos[seat])

    before = pit_in_seat_frame()
    peeler.remove_pit()
    take("gripper", "grip", pit)
    released += move("gripper", [[0, 0, 0.05], [0, -0.07, 0.05]], 1.0)
    data.eq_active[equality("grip")] = 0
    released += run(0.3)
    snapshot("6_pit")
    moved = np.linalg.norm(pit_in_seat_frame() - before)
    print(f"pit: moved {moved * 1000:.0f} mm out of its seat in {peeler.pit_flesh}")
    if moved < 0.02:
        failures.append("pit did not come free")

    # 5. Slice the lower half and lift its stem slice away; the other slices stay.
    peeler.slice(pit_side)
    stem_slice, next_slice = (body(PREFIX + n) for n in description["flesh"][pit_side][:2])
    next_before = data.xipos[next_slice].copy()
    stem_before = data.xipos[stem_slice].copy()
    take("holder", "hold", stem_slice)
    # Draw it off along the fruit's axis first, away from its neighbour, then lift it.
    released += move("holder", [[0.02, 0, 0.002], [0.04, 0, 0.03]], 1.2)
    snapshot("7_slice")
    others = [n for n in released if args.strip not in n]
    if others:
        failures.append(f"cutting tore off other skin: {others}")
    lifted = np.linalg.norm(data.xipos[stem_slice] - stem_before)
    stayed = np.linalg.norm(data.xipos[next_slice] - next_before)
    print(f"slice: the stem slice moved {lifted * 1000:.0f} mm, its neighbour {stayed * 1000:.0f} mm")
    if lifted < 0.03 or stayed > 0.01:
        failures.append("the stem slice did not come off on its own")

    for f in failures:
        print("FAIL:", f)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
