"""Peel, cut and pit the avocado in MuJoCo at random spots, and check that it behaves.

    python3 scripts/avocado_mujoco_demo.py [--model objects/produce/avocado] [--seed 0] [--frames out_dir]

The avocado lies on a table, the half holding the pit down. A parallel gripper
squeezes it, lifts it, holds it and sets it down again. Then the fruit is held by
its upper half, and a gripper grabs a random skin tile on top of the fruit and
pulls it up and back toward the base or the stem, peeling a strip off from there.
Then the
fruit is halved, the upper half lifted away and laid down, the pit lifted out of
its cavity (it collides with the flesh throughout), and the lower half sliced
across at a random height and the stem-side piece carried away. --seed picks the
tile, the direction and the height; --frames saves a picture of each stage.

Exits non-zero if the fruit falls apart at rest, slips out of the parallel
gripper, gives way under its fingers or loses skin to them, the skin does not peel
where it was pulled, skin comes off elsewhere, the halves or the slice do not come
apart, or the pit does not come free.
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import mujoco
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from produce_peeling import Peeler  # noqa: E402

PREFIX = "fruit/"
SQUEEZE = 10.0  # N, the parallel gripper's grip force


def lying_quat(pit_side):
    """On its side, long axis along world x, stem toward +x; the half holding the pit down."""
    quat = np.array([math.cos(math.pi / 4), 0, math.sin(math.pi / 4), 0])
    if pit_side == "left":  # the left half (x < 0) would face up: turn it over
        mujoco.mju_mulQuat(quat, quat.copy(), np.array([0.0, 0, 0, 1]))
    return quat


def build_scene(model_dir: Path, pit_side):
    spec = mujoco.MjSpec()
    spec.visual.global_.offwidth, spec.visual.global_.offheight = 960, 720
    world = spec.worldbody
    world.add_geom(type=mujoco.mjtGeom.mjGEOM_PLANE, size=[0.5, 0.5, 0.01], rgba=[0.75, 0.75, 0.73, 1])
    world.add_light(pos=[0.1, -0.2, 0.6], dir=[-0.1, 0.3, -1], diffuse=[0.8, 0.8, 0.8])
    world.add_light(pos=[-0.3, 0.2, 0.5], dir=[0.5, -0.3, -1], diffuse=[0.3, 0.3, 0.3])
    world.add_camera(name="view", pos=[0.0, -0.28, 0.2], xyaxes=[1, 0, 0, 0, 0.58, 0.81])
    world.add_camera(name="close", pos=[0.03, -0.11, 0.13], xyaxes=[0.965, 0.263, 0, -0.164, 0.603, 0.781])

    fruit = mujoco.MjSpec.from_file(str(model_dir / "model.xml"))
    spec.option.timestep = fruit.option.timestep
    spec.option.integrator = fruit.option.integrator
    # Elliptic friction cones with a high impedance ratio, as usual for grasping in MuJoCo:
    # with the default pyramidal cones a held object creeps out of the fingers.
    spec.option.cone = mujoco.mjtCone.mjCONE_ELLIPTIC
    spec.option.impratio = 10
    frame = world.add_frame(pos=[-0.055, 0, 0.036], quat=lying_quat(pit_side))
    spec.attach(fruit, prefix=PREFIX, frame=frame)

    # A parallel gripper, open around the middle of the fruit: a 0.5 kg base on a vertical
    # slide and two 50 g fingers on horizontal slides, all position-controlled.
    base = world.add_body(name="parallel", pos=[0, 0, 0.034])
    base.add_joint(name="parallel_lift", type=mujoco.mjtJoint.mjJNT_SLIDE, axis=[0, 0, 1], damping=50)
    base.add_geom(type=mujoco.mjtGeom.mjGEOM_SPHERE, size=[0.002], mass=0.5, contype=0, conaffinity=0, rgba=[0, 0, 0, 0])
    spec.add_actuator(name="parallel_lift", target="parallel_lift",
                      trntype=mujoco.mjtTrn.mjTRN_JOINT).set_to_position(kp=5000)
    for side, sign in (("left", 1), ("right", -1)):
        finger = base.add_body(name=f"finger_{side}", pos=[0, sign * 0.05, 0])
        finger.add_joint(name=f"finger_{side}", type=mujoco.mjtJoint.mjJNT_SLIDE, axis=[0, -sign, 0],
                         range=[0, 0.06], damping=5)
        finger.add_geom(type=mujoco.mjtGeom.mjGEOM_BOX, size=[0.012, 0.004, 0.012], mass=0.05,
                        friction=[1.0, 0.01, 0.001], rgba=[0.55, 0.57, 0.6, 1])
        actuator = spec.add_actuator(name=f"finger_{side}", target=f"finger_{side}", trntype=mujoco.mjtTrn.mjTRN_JOINT)
        actuator.set_to_position(kp=400)
        actuator.forcelimited, actuator.forcerange = True, [-SQUEEZE, SQUEEZE]

    # A gripper and a holder: each a 50 g hand that a soft weld drags after a mocap target, the
    # way a robot's controller drives its fingers, and that grips with a stiff weld. (A mocap
    # welded straight to a 0.05 g skin tile would either pull with almost no force or, stiff,
    # fight the tile's links without ever giving way.)
    for name in ("gripper", "holder"):
        world.add_body(name=f"{name}_target", mocap=True, pos=[0, 0.2, 0.3])
        hand = world.add_body(name=name, pos=[0, 0.2, 0.3], gravcomp=1)
        hand.add_freejoint()
        hand.add_geom(type=mujoco.mjtGeom.mjGEOM_SPHERE, size=[0.003], mass=0.05, contype=0, conaffinity=0,
                      rgba=[0.2, 0.4, 0.9, 1 if name == "gripper" else 0])
        for weld_name, body1, body2, active, solref in ((f"{name}_drive", f"{name}_target", name, True, [0.02, 1]),
                                                       (name, name, PREFIX + "avocado_pit", False, [0.004, 1])):
            weld = spec.add_equality(type=mujoco.mjtEq.mjEQ_WELD, name=weld_name, name1=body1, name2=body2,
                                     objtype=mujoco.mjtObj.mjOBJ_BODY, active=active, solref=solref)
            # Zero anchor and identity relative pose: the bodies are welded where they are put
            # at activation (MjSpec's default anchor is not zero).
            weld.data[0:10] = [0, 0, 0, 0, 0, 0, 1, 0, 0, 0]
    return spec


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=Path(__file__).resolve().parents[1] / "objects/produce/avocado")
    parser.add_argument("--seed", type=int, default=0, help="picks the tile to peel, the direction and the slice")
    parser.add_argument("--frames", type=Path, help="write rendered key frames here")
    args = parser.parse_args()
    rng = np.random.default_rng(args.seed)

    description = json.loads((args.model / "mujoco_peel.json").read_text())
    pit_side = description["pit"]["side"]
    upper_side = "right" if pit_side == "left" else "left"
    model = build_scene(args.model, pit_side).compile()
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

    def snapshot(tag, camera="view"):
        if renderer is None:
            return
        from PIL import Image
        renderer.update_scene(data, camera=camera)
        Image.fromarray(renderer.render()).save(args.frames / f"{tag}.png")

    simulated = [0.0, 0.0]  # simulated seconds, wall-clock seconds

    def run(seconds, mocap=None):
        released = []
        start = time.perf_counter()
        for i in range(int(round(seconds / model.opt.timestep))):
            if mocap:
                mocap(i * model.opt.timestep)
            mujoco.mj_step(model, data)
            released += peeler.step()
            if data.warning[mujoco.mjtWarning.mjWARN_BADQACC].number:
                raise SystemExit(f"simulation unstable at t={data.time:.3f}")
        simulated[0] += seconds
        simulated[1] += time.perf_counter() - start
        return released

    def take(hand, body_id):
        """Put a hand and its target on a body and weld the hand to it there."""
        mocap_id = model.body_mocapid[body(f"{hand}_target")]
        joint = model.body_jntadr[body(hand)]
        qpos, qvel = model.jnt_qposadr[joint], model.jnt_dofadr[joint]
        data.qpos[qpos:qpos + 3], data.qpos[qpos + 3:qpos + 7] = data.xpos[body_id], data.xquat[body_id]
        data.qvel[qvel:qvel + 6] = 0
        data.mocap_pos[mocap_id], data.mocap_quat[mocap_id] = data.xpos[body_id], data.xquat[body_id]
        model.eq_obj2id[equality(hand)] = body_id
        data.eq_active[equality(hand)] = 1
        mujoco.mj_forward(model, data)

    def let_go(hand):
        data.eq_active[equality(hand)] = 0

    def move(hand, offsets, seconds):
        """Move a hand's target through offsets from where it is, at constant speed."""
        mocap_id = model.body_mocapid[body(f"{hand}_target")]
        path = np.array([data.mocap_pos[mocap_id].copy()] + [data.mocap_pos[mocap_id] + o for o in offsets])
        times = np.linspace(0, seconds, len(path))
        return run(seconds, lambda t: data.mocap_pos.__setitem__(
            mocap_id, [np.interp(t, times, path[:, a]) for a in range(3)]))

    failures = []
    flesh = {c["body"]: c for c in description["flesh"]}
    length = description["slabBounds"][0]
    mujoco.mj_forward(model, data)
    snapshot("0_rest")

    # 1. Rest on the table: nothing may come off under gravity and contact.
    released = run(1.5)
    if released:
        failures.append(f"tiles released at rest: {released}")
    print(f"rest: {len(peeler.attached_tiles)} of {len(peeler.tile_names)} tiles attached, "
          f"{len(peeler.pieces())} piece(s) of flesh")

    # 2. Squeeze the fruit in the parallel gripper, lift it 3 cm, hold it and set it down.
    fruit_bodies = np.array([b for b in range(model.nbody) if model.body(b).name.startswith(PREFIX)])
    fruit_mass = model.body_mass[fruit_bodies].sum()
    fingers = [model.actuator(f"finger_{side}").id for side in ("left", "right")]
    finger_bodies = {body(f"finger_{side}") for side in ("left", "right")}
    lift = model.actuator("parallel_lift").id

    def fruit_height():
        return (data.xipos[fruit_bodies, 2] * model.body_mass[fruit_bodies]).sum() / fruit_mass

    def ramp(actuators, start, end, seconds):
        return run(seconds, lambda t: data.ctrl.__setitem__(actuators, start + (end - start) * min(1, t / seconds)))

    def finger_depth():
        n = data.ncon
        touching = [data.contact.dist[c] for c in range(n)
                    if {model.geom_bodyid[data.contact.geom1[c]], model.geom_bodyid[data.contact.geom2[c]]} & finger_bodies]
        return -min(touching, default=0.0)

    resting = fruit_height()
    released = ramp(fingers, 0.0, 0.06, 1.2)  # close at 5 cm/s; the force limit sets the squeeze
    released += ramp([lift], 0.0, 0.03, 0.6)
    depth = []
    for _ in range(4):
        released += run(0.1)
        depth.append(finger_depth())
    lifted = fruit_height() - resting
    snapshot("1_grasp")
    released += ramp([lift], 0.03, 0.0, 0.6)
    released += ramp(fingers, 0.06, 0.0, 0.4)
    released += ramp([lift], 0.0, 0.15, 0.5)
    # Put the gripper away: out of sight and out of reach.
    for b in finger_bodies:
        geoms = np.flatnonzero(model.geom_bodyid == b)
        model.geom_group[geoms], model.geom_contype[geoms], model.geom_conaffinity[geoms] = 5, 0, 0
        model.body_contype[b] = model.body_conaffinity[b] = 0
    print(f"grasp: squeezed with {SQUEEZE:g} N and lifted {lifted * 1000:.0f} of 30 mm; the fingers sank "
          f"{max(depth) * 1000:.2f} mm into the skin and tore off {len(released)} tiles")
    if lifted < 0.025:
        failures.append(f"the fruit slipped out of the gripper: lifted {lifted * 1000:.0f} of 30 mm")
    if max(depth) > 0.001:
        failures.append(f"the skin gave way {max(depth) * 1000:.1f} mm under the fingers")
    if released:
        failures.append(f"the gripper tore off skin: {released}")

    # 3. Hold the upper half; grab a random tile on top, away from the ends, and peel.
    middle = len(description["slabBounds"]) // 2
    held = next(n for n, c in flesh.items() if c["side"] == upper_side and c["slab"] == middle)
    take("holder", body(PREFIX + held))
    rows = max(t["row"] for t in description["tiles"]) + 1
    candidates = []
    for t in description["tiles"]:
        seat = body(PREFIX + t["flesh"])
        up = (data.xmat[seat].reshape(3, 3) @ t["normal"])[2]
        if flesh[t["flesh"]]["side"] == upper_side and up > 0.85 and rows // 5 <= t["row"] < rows - rows // 5:
            candidates.append(t)
    tile = candidates[rng.integers(len(candidates))]
    grab = tile["body"]
    toward = rng.choice(["base", "stem"])
    tile_body = body(PREFIX + grab)
    start = data.xpos[tile_body].copy()
    take("gripper", tile_body)
    seat = body(PREFIX + tile["flesh"])
    outward = data.xmat[seat].reshape(3, 3) @ tile["normal"]
    axis = data.xmat[seat].reshape(3, 3)[:, 2]  # the fruit's long axis, base to stem
    along = -axis if toward == "base" else axis
    # Lift the tile off the skin, then draw it back over the fruit, steeply enough to peel
    # rather than drag the skin along.
    waypoints = [0.015 * outward, 0.035 * outward + 0.02 * along, 0.05 * outward + 0.05 * along,
                 0.05 * outward + 0.09 * along]
    released = []
    mocap_id = model.body_mocapid[body("gripper_target")]
    for k, (offset, seconds) in enumerate(zip(waypoints, [0.5, 0.8, 1.0, 1.0])):
        released += move("gripper", [start + offset - data.mocap_pos[mocap_id]], seconds)
        snapshot(f"{k + 2}_peel", camera="close")
    let_go("gripper")
    released += run(0.3)
    # All skin that came off must have come off with the grabbed tile (pieces of the strip
    # may have snapped off it).
    reached = set(peeler.peeled_with(grab))
    stray = sorted(set(peeler.peeled_tiles) - reached)
    columns = {peeler.tile_info(n)["column"] for n in reached}
    info = peeler.tile_info(grab)
    print(f"peel: grabbed {grab} (row {info['row']}, column {info['column']}) and pulled toward the {toward}: "
          f"{len(reached)} tiles in {len(columns)} column(s) came off with it, "
          f"{len(peeler.linked(grab))} still hang on it, {len(stray)} came off elsewhere")
    if len(reached) < 5:
        failures.append(f"the skin did not peel at {grab}: only {sorted(reached)}")
    if stray:
        failures.append(f"peeling tore off other skin: {stray}")

    # 4. Halve the fruit and set the upper half down beside the lower one.
    peeler.halve()
    halves = peeler.pieces()
    sides = [{flesh[c]["side"] for c in piece} for piece in halves]
    print(f"halve: {len(halves)} pieces of {[len(p) for p in halves]} chunks")
    if len(halves) != 2 or any(len(s) != 1 for s in sides):
        failures.append(f"halving did not give two halves: {sides}")
    # The cut plane runs through the fruit's axis; lay the cut face down 3 mm above the table.
    axis_point = data.xpos[body(PREFIX + held)] + data.xmat[body(PREFIX + held)].reshape(3, 3) @ (
        np.array([0.0, 0.0, flesh[held]["position"][2]]) - flesh[held]["position"])
    down = 0.003 - axis_point[2]
    # Part the halves along the normal of the cut first, so the upper half clears the pit.
    away = data.xmat[body(PREFIX + held)].reshape(3, 3)[:, 0] * (-1 if upper_side == "left" else 1)
    released = move("holder", [0.02 * away], 0.4)
    released += move("holder", [[0, 0, 0.04], [0, 0.09, 0.04]], 1.0)
    released += move("holder", [[0, 0, down - 0.05]], 0.8)
    released += run(0.2)
    let_go("holder")
    released += run(0.3)
    snapshot("6_halved")

    # 5. Lift the pit out of its cavity in the lower half.
    pit = body(PREFIX + "avocado_pit")
    pit_seat = body(PREFIX + peeler.pit_flesh)

    def pit_in_seat_frame():
        return data.xmat[pit_seat].reshape(3, 3).T @ (data.xpos[pit] - data.xpos[pit_seat])

    before = pit_in_seat_frame()
    peeler.remove_pit()
    take("gripper", pit)
    released += move("gripper", [[0, 0, 0.05], [0, -0.07, 0.05]], 1.0)
    let_go("gripper")
    released += run(0.3)
    snapshot("7_pit")
    moved = np.linalg.norm(pit_in_seat_frame() - before)
    print(f"pit: moved {moved * 1000:.0f} mm out of its seat in {peeler.pit_flesh}")
    if moved < 0.02:
        failures.append("pit did not come free")

    # 6. Slice the lower half across at a random height and carry the stem-side piece away.
    height = float(rng.uniform(0.3, 0.75) * length)
    peeler.slice(height, body=peeler.pit_flesh)
    lower = [p for p in peeler.pieces() if flesh[p[0]]["side"] == pit_side]
    stem_piece = next((p for p in lower if any(flesh[c]["slab"] == 0 for c in p)), None)
    rest_piece = next((p for p in lower if p is not stem_piece), None)
    if len(lower) != 2 or stem_piece is None or rest_piece is None:
        failures.append(f"slicing at {height * 1000:.0f} mm did not give two pieces: {[len(p) for p in lower]}")
    else:
        cut_at = description["slabBounds"][max(flesh[c]["slab"] for c in stem_piece) + 1]
        print(f"slice: asked for {height * 1000:.0f} mm above the base, cut at {cut_at * 1000:.0f} mm "
              f"(the nearest slab boundary); the stem piece has {len(stem_piece)} chunks")
        grip = max(stem_piece, key=lambda c: flesh[c]["massKg"])
        other = max(rest_piece, key=lambda c: flesh[c]["massKg"])
        lifted_before = data.xipos[body(PREFIX + grip)].copy()
        stayed_before = data.xipos[body(PREFIX + other)].copy()
        take("gripper", body(PREFIX + other))  # steady the rest of the half
        take("holder", body(PREFIX + grip))
        # Draw it off along the fruit's axis first, away from the rest, then lift it.
        axis = data.xmat[body(PREFIX + grip)].reshape(3, 3)[:, 2]
        released += move("holder", [0.02 * axis + [0, 0, 0.002], 0.04 * axis + [0, 0, 0.03]], 1.2)
        snapshot("8_slice")
        lifted = np.linalg.norm(data.xipos[body(PREFIX + grip)] - lifted_before)
        stayed = np.linalg.norm(data.xipos[body(PREFIX + other)] - stayed_before)
        print(f"slice: the stem piece moved {lifted * 1000:.0f} mm, the rest {stayed * 1000:.0f} mm")
        if lifted < 0.03 or stayed > 0.005:
            failures.append("the slice did not come off on its own")
        let_go("gripper")
    late = sorted(set(released) - set(peeler.peeled_with(grab)))
    if late:
        failures.append(f"cutting and handling tore off skin: {late}")

    print(f"speed: {simulated[0] / simulated[1]:.2f} x real time ({model.nv} degrees of freedom)")
    for f in failures:
        print("FAIL:", f)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
