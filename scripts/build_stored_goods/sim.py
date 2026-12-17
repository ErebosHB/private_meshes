"""PyBullet fill and pour checks for the stored-goods cartons.

  python sim.py fill <id>   -> out/<id>/contents.json   (settled poses, carton frame)
  python sim.py pour <id>   -> out/<id>/pour.json       (closed-inverted check, pour fraction per angle,
                                                          one mid-pour snapshot for the render)
"""
import json
import math
import random
import sys
import tempfile
from pathlib import Path

import numpy as np
import pybullet as p

from specs import BY_ID, PIECES, T_COL, build_carton, piece_maxdim
from urdf_gen import carton_urdf, piece_urdf

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
DT = 1 / 480


def tmp_urdf(text):
    f = tempfile.NamedTemporaryFile("w", suffix=".urdf", delete=False, dir=HERE / "tmp")
    f.write(text)
    f.close()
    return f.name


def world():
    p.resetSimulation()
    p.setGravity(0, 0, -9.81)
    p.setPhysicsEngineParameter(fixedTimeStep=DT, numSolverIterations=60, numSubSteps=0)
    plane = p.createCollisionShape(p.GEOM_PLANE)
    p.createMultiBody(0, plane)


def joints(box):
    return [j for j in range(p.getNumJoints(box)) if p.getJointInfo(box, j)[2] == p.JOINT_REVOLUTE]


def joint_targets(spec, box, mode):
    links, _, _ = build_carton(spec)
    lj = {l.name + "_joint": l.joint for l in links if l.joint}
    out = {}
    for j in joints(box):
        name = p.getJointInfo(box, j)[1].decode()
        out[j] = {"closed": 0.0, "open": lj[name]["inspect"], "fill": lj[name]["upper"]}[mode]
    return out


def hold_joints(box, targets):
    for j, q in targets.items():
        p.resetJointState(box, j, q)
        p.setJointMotorControl2(box, j, p.POSITION_CONTROL, targetPosition=q, force=3.0, positionGain=0.5)


def step(n):
    for _ in range(n):
        p.stepSimulation()


def top_z(body):
    return p.getAABB(body)[1][2]


# --------------------------------------------------------------------------------------------- fill
def spawn_orientation(piece, rng):
    kind = piece["col"][0]
    if kind == "cylinder" and piece["kind"] == "penne":
        # long axis roughly along X: rotate Z->X then jitter
        yaw = rng.uniform(-0.35, 0.35)
        pitch = rng.uniform(-0.25, 0.25)
        roll = rng.uniform(0, 2 * math.pi)
        q1 = p.getQuaternionFromEuler([0, math.pi / 2, 0])
        q2 = p.getQuaternionFromEuler([roll, pitch, yaw])
        return p.multiplyTransforms([0, 0, 0], q2, [0, 0, 0], q1)[1]
    u1, u2, u3 = rng.random(), rng.random(), rng.random()   # uniform random rotation
    return (math.sqrt(1 - u1) * math.sin(2 * math.pi * u2), math.sqrt(1 - u1) * math.cos(2 * math.pi * u2),
            math.sqrt(u1) * math.sin(2 * math.pi * u3), math.sqrt(u1) * math.cos(2 * math.pi * u3))


def cells(spec, piece):
    iw, idp = spec["W"] - 2 * T_COL, spec["D"] - 2 * T_COL
    if piece["kind"] == "penne":
        r, L = piece["col"][1], piece["col"][2]
        cx = (L * math.cos(0.35) + 2 * r) * 1.04
        cy = (L * math.sin(0.35) + 2 * r) * 1.08
        cz = (L * math.sin(0.25) + 2 * r) * 1.1
    else:
        cx = cy = cz = piece_maxdim(piece) * 1.04
    nx, ny = max(1, int(iw // cx)), max(1, int(idp // cy))
    xs = [(-(nx - 1) / 2 + i) * cx for i in range(nx)]
    ys = [(-(ny - 1) / 2 + i) * cy for i in range(ny)]
    return [(x, y) for x in xs for y in ys], cz


def fill(spec):
    rng = random.Random(int(spec["id"]))
    piece = PIECES[spec["piece"]]
    W, D, H = spec["W"], spec["D"], spec["H"]
    world()
    box = p.loadURDF(tmp_urdf(carton_urdf(spec, visuals=False)), useFixedBase=True)
    hold_joints(box, joint_targets(spec, box, "fill"))
    # a funnel that extends the walls upward while pieces are poured in
    ext = 0.5
    shapes, poss = [], []
    for c, s in (((0, -D / 2 + T_COL / 2, H + ext / 2), (W, T_COL, ext)), ((0, D / 2 - T_COL / 2, H + ext / 2), (W, T_COL, ext)),
                 ((-W / 2 + T_COL / 2, 0, H + ext / 2), (T_COL, D, ext)), ((W / 2 - T_COL / 2, 0, H + ext / 2), (T_COL, D, ext))):
        shapes.append(p.createCollisionShape(p.GEOM_BOX, halfExtents=[v / 2 for v in s]))
        poss.append(c)
    funnel = p.createMultiBody(0, -1, -1, [0, 0, 0], [0, 0, 0, 1],
                               linkMasses=[0] * 4, linkCollisionShapeIndices=shapes, linkVisualShapeIndices=[-1] * 4,
                               linkPositions=poss, linkOrientations=[[0, 0, 0, 1]] * 4,
                               linkInertialFramePositions=[[0, 0, 0]] * 4, linkInertialFrameOrientations=[[0, 0, 0, 1]] * 4,
                               linkParentIndices=[0] * 4, linkJointTypes=[p.JOINT_FIXED] * 4, linkJointAxis=[[0, 0, 1]] * 4)
    kind, *dims = piece["col"]
    purdf = tmp_urdf(piece_urdf(spec, visuals=False))   # same body the pour check and users load
    pieces = []

    def add(pos, orn):
        b = p.loadURDF(purdf, pos, orn)
        p.changeDynamics(b, -1, lateralFriction=0.5, rollingFriction=0.0005, spinningFriction=0.0005)
        pieces.append(b)

    if spec["fill"] == "drop":
        grid, cz = cells(spec, piece)
        floor = T_COL + cz / 2 + 0.002
        while len(pieces) < spec["count"]:
            heap = max([top_z(b) for b in pieces] + [floor - cz / 2])
            z = heap + cz / 2 + 0.004
            for (x, y) in grid:
                if len(pieces) >= spec["count"]:
                    break
                add((x + rng.uniform(-0.001, 0.001), y + rng.uniform(-0.001, 0.001), z), spawn_orientation(piece, rng))
            step(int(0.09 / DT))
        step(int(2.0 / DT))
    elif spec["fill"] == "grid":
        sx, sy, sz = dims[0]
        iw, idp = W - 2 * T_COL, D - 2 * T_COL
        nx, ny = int(iw // (sx + 0.0004)), int(idp // (sy + 0.0004))
        layers = int((H - spec["fill_clear"] - T_COL) // (sz + 0.0004)) - 1
        for k in range(layers):
            for i in range(nx):
                for j in range(ny):
                    x = (-(nx - 1) / 2 + i) * (sx + 0.0004) + rng.uniform(-0.0002, 0.0002)
                    y = (-(ny - 1) / 2 + j) * (sy + 0.0004) + rng.uniform(-0.0002, 0.0002)
                    z = T_COL + sz / 2 + 0.0002 + k * (sz + 0.0004)
                    add((x, y, z), p.getQuaternionFromEuler([0, 0, rng.uniform(-0.03, 0.03)]))
        step(int(1.0 / DT))
    elif spec["fill"] == "nests":
        r, L = dims
        per = spec["count"] // 2
        for k in range(per):
            for x in (-(r + 0.003), r + 0.003):
                add((x + rng.uniform(-0.001, 0.001), rng.uniform(-0.0005, 0.0005), T_COL + L / 2 + 0.001 + k * (L + 0.001)),
                    p.getQuaternionFromEuler([rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), rng.uniform(0, 6.28)]))
        step(int(1.0 / DT))
    p.removeBody(funnel)
    limit = H - spec["fill_clear"]
    trimmed = 0
    for b in list(pieces):
        if top_z(b) > limit:
            p.removeBody(b)
            pieces.remove(b)
            trimmed += 1
    # close the carton and let everything come to rest
    hold_joints(box, joint_targets(spec, box, "closed"))
    step(int(1.0 / DT))
    poses, vmax = [], 0.0
    for b in pieces:
        pos, orn = p.getBasePositionAndOrientation(b)
        lv = np.linalg.norm(p.getBaseVelocity(b)[0])
        vmax = max(vmax, lv)
        poses.append([round(v, 6) for v in (*pos, *orn)])
    poses.sort(key=lambda q: (round(q[2], 3), q[0], q[1]))
    tops = [top_z(b) for b in pieces]
    res = dict(piece_urdf="piece.urdf", frame=f'{spec["slug"]}_body', piece=spec["piece"],
               count=len(poses), mass_each=piece["mass"], mass_total=round(len(poses) * piece["mass"], 4),
               fill_top=round(max(tops), 4), poses_format="x y z qx qy qz qw in the carton body frame",
               poses=poses)
    print(f'{spec["id"]} fill: {len(poses)} pieces (trimmed {trimmed}), top {max(tops):.3f} of limit {limit:.3f}, '
          f'max residual speed {vmax:.4f} m/s')
    return res


# --------------------------------------------------------------------------------------------- pour
def smooth(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def carton_pose(spec, axis, angle, lift):
    """Carton origin pose for a tilt `angle` (rad) about `axis` through the carton centre, lifted by `lift`."""
    c = np.array([0, 0, spec["H"] / 2])
    q = p.getQuaternionFromAxisAngle(axis, angle)
    R = np.array(p.getMatrixFromQuaternion(q)).reshape(3, 3)
    pos = c + np.array([0, 0, lift]) + R @ (-c)
    return pos.tolist(), q


def pour_scene(spec, contents, mode):
    world()
    W = spec["W"]
    box = p.loadURDF(tmp_urdf(carton_urdf(spec, visuals=False)), useFixedBase=False)
    hold_joints(box, joint_targets(spec, box, mode))
    com = p.getDynamicsInfo(box, -1)[3]
    cid = p.createConstraint(box, -1, -1, -1, p.JOINT_FIXED, [0, 0, 0], [-v for v in com], [0, 0, 0])
    p.changeConstraint(cid, [0, 0, 0], [0, 0, 0, 1], maxForce=400)
    purdf = tmp_urdf(piece_urdf(spec, visuals=False))
    pieces = []
    for q in contents["poses"]:
        b = p.loadURDF(purdf, q[:3], q[3:])
        p.changeDynamics(b, -1, lateralFriction=0.5, rollingFriction=0.0005, spinningFriction=0.0005)
        pieces.append(b)
    return box, cid, pieces


def count_out(spec, box, pieces):
    pos, orn = p.getBasePositionAndOrientation(box)
    com = p.getDynamicsInfo(box, -1)[3]
    # base pose is the COM frame: shift back to the link origin
    lpos, lorn = p.multiplyTransforms(pos, orn, [-v for v in com], [0, 0, 0, 1])
    ipos, iorn = p.invertTransform(lpos, lorn)
    W, D, H = spec["W"], spec["D"], spec["H"]
    out = 0
    for b in pieces:
        bp = p.getBasePositionAndOrientation(b)[0]
        x, y, z = p.multiplyTransforms(ipos, iorn, bp, [0, 0, 0, 1])[0]
        if not (abs(x) < W / 2 + 0.002 and abs(y) < D / 2 + 0.002 and -0.002 < z < spec["H"] + 0.004):
            out += 1
    return out


def run_tilt(spec, contents, angle_deg, mode, lift, t_tilt=1.5, t_hold=2.5, snap=None):
    box, cid, pieces = pour_scene(spec, contents, mode)
    _, _, pour = build_carton(spec)
    axis, sign = pour["axis"], pour["sign"]
    target = math.radians(angle_deg) * sign
    t_lift = 0.4
    n = int((t_lift + t_tilt + t_hold) / DT)
    series, snaps = [], []
    for i in range(n):
        t = i * DT
        a = target * smooth((t - t_lift) / t_tilt)
        pos, q = carton_pose(spec, axis, a, lift * smooth(t / t_lift))
        com = p.getDynamicsInfo(box, -1)[3]
        p.changeConstraint(cid, pos, q, maxForce=400)
        p.stepSimulation()
        if i % int(0.05 / DT) == 0:
            o = count_out(spec, box, pieces)
            series.append((round(t, 2), o))
            if snap is not None and t > t_lift + t_tilt * 0.5:
                snaps.append((t, o, snapshot(spec, box, pieces)))
    out = count_out(spec, box, pieces)
    return out, series, snaps


def snapshot(spec, box, pieces):
    pos, orn = p.getBasePositionAndOrientation(box)
    com = p.getDynamicsInfo(box, -1)[3]
    lpos, lorn = p.multiplyTransforms(pos, orn, [-v for v in com], [0, 0, 0, 1])
    js = {p.getJointInfo(box, j)[1].decode(): round(p.getJointState(box, j)[0], 4) for j in joints(box)}
    return dict(carton=[round(v, 6) for v in (*lpos, *lorn)], joints=js,
                pieces=[[round(v, 6) for v in (*p.getBasePositionAndOrientation(b)[0], *p.getBasePositionAndOrientation(b)[1])]
                        for b in pieces])


def pour(spec, contents):
    n = contents["count"]
    lift = 0.1 if spec["H"] > 0.2 else 0.07
    res = dict(lift=lift, pieces=n)
    # 1) closed carton turned upside down: nothing may come out
    out, series, _ = run_tilt(spec, contents, 180, "closed", lift, t_tilt=2.0, t_hold=1.5)
    res["closed_inverted_out"] = out
    print(f'{spec["id"]} closed, inverted 180 deg: {out}/{n} out')
    # 2) open carton held at each angle
    res["open"] = []
    for ang in spec["pour_angles"]:
        snap = ang == spec["render_angle"]
        out, series, snaps = run_tilt(spec, contents, ang, "open", lift, snap=snap)
        res["open"].append(dict(angle=ang, out=out, fraction=round(out / n, 3), series=series))
        print(f'{spec["id"]} open, held at {ang:3d} deg: {out}/{n} out ({100 * out / n:.0f}%)')
        if snap and snaps:
            # mid-pour frame: about 40% out, while pieces are still falling
            best = min(snaps, key=lambda s: abs(s[1] / n - 0.4))
            res["snapshot"] = dict(angle=ang, t=round(best[0], 2), out=best[1], **best[2])
    return res


if __name__ == "__main__":
    cmd, ids = sys.argv[1], sys.argv[2:]
    (HERE / "tmp").mkdir(exist_ok=True)
    p.connect(p.DIRECT)
    for i in ids:
        spec = BY_ID[i]
        d = OUT / i
        d.mkdir(parents=True, exist_ok=True)
        if cmd == "fill":
            res = fill(spec)
            (d / "contents.json").write_text(json.dumps(res, indent=1))
        elif cmd == "pour":
            contents = json.loads((d / "contents.json").read_text())
            res = pour(spec, contents)
            (d / "pour.json").write_text(json.dumps(res))
