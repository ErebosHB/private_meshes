"""Tip this carton in PyBullet and count how many loose pieces pour out.

    pip install pybullet
    python simulate_pour.py                 # open, held at 120 degrees
    python simulate_pour.py --angle 60      # open, held at 60 degrees
    python simulate_pour.py --closed        # closed, turned upside down: nothing should come out
    python simulate_pour.py --gui           # watch it

Reads model.urdf, piece.urdf and contents.json from this folder. PyBullet cannot read GLB meshes, so the
visual elements are left out of the copies it loads; collision, masses and joints are used unchanged.
"""
import argparse
import json
import math
import re
import tempfile
from pathlib import Path

import pybullet as p

HERE = Path(__file__).resolve().parent


def no_visuals(path):
    text = re.sub(r"<visual>.*?</visual>", "", (HERE / path).read_text(), flags=re.S)
    f = tempfile.NamedTemporaryFile("w", suffix=".urdf", delete=False)
    f.write(text)
    f.close()
    return f.name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--angle", type=float, default=120.0, help="tilt in degrees while open")
    ap.add_argument("--closed", action="store_true", help="keep the carton closed and turn it over")
    ap.add_argument("--gui", action="store_true")
    ap.add_argument("--hold", type=float, default=2.5, help="seconds held at the angle")
    a = ap.parse_args()
    c = json.loads((HERE / "contents.json").read_text())
    angle = 180.0 if a.closed else a.angle

    p.connect(p.GUI if a.gui else p.DIRECT)
    dt = 1 / 480
    p.setGravity(0, 0, -9.81)
    p.setPhysicsEngineParameter(fixedTimeStep=dt, numSolverIterations=60)
    p.createMultiBody(0, p.createCollisionShape(p.GEOM_PLANE))
    box = p.loadURDF(no_visuals("model.urdf"))
    for j in range(p.getNumJoints(box)):
        name = p.getJointInfo(box, j)[1].decode()
        if name in c["open_joints"]:
            q = 0.0 if a.closed else c["open_joints"][name]
            p.resetJointState(box, j, q)
            p.setJointMotorControl2(box, j, p.POSITION_CONTROL, targetPosition=q, force=3.0, positionGain=0.5)
    com = p.getDynamicsInfo(box, -1)[3]
    cid = p.createConstraint(box, -1, -1, -1, p.JOINT_FIXED, [0, 0, 0], [-v for v in com], [0, 0, 0])
    piece = no_visuals(c["piece_urdf"])
    pieces = [p.loadURDF(piece, q[:3], q[3:]) for q in c["poses"]]
    for b in pieces:
        p.changeDynamics(b, -1, lateralFriction=0.5, rollingFriction=0.0005, spinningFriction=0.0005)

    H, lift, axis = c["height"], c["lift"], c["pour_axis"]
    smooth = lambda u: (lambda v: v * v * (3 - 2 * v))(min(max(u, 0.0), 1.0))
    t_lift, t_tilt = 0.4, 2.0 if a.closed else 1.5
    steps = int((t_lift + t_tilt + a.hold) / dt)
    for i in range(steps):
        t = i * dt
        q = p.getQuaternionFromAxisAngle(axis, math.radians(angle) * smooth((t - t_lift) / t_tilt))
        # rotate about the carton centre, lifted clear of the floor
        off = p.rotateVector(q, [0, 0, -H / 2])
        pos = [off[0], off[1], H / 2 + lift * smooth(t / t_lift) + off[2]]
        p.changeConstraint(cid, pos, q, maxForce=400)
        p.stepSimulation()

    pos, orn = p.getBasePositionAndOrientation(box)
    lpos, lorn = p.multiplyTransforms(pos, orn, [-v for v in com], [0, 0, 0, 1])
    ipos, iorn = p.invertTransform(lpos, lorn)
    W, D = c["width"], c["depth"]
    out = 0
    for b in pieces:
        x, y, z = p.multiplyTransforms(ipos, iorn, p.getBasePositionAndOrientation(b)[0], [0, 0, 0, 1])[0]
        out += not (abs(x) < W / 2 + 0.002 and abs(y) < D / 2 + 0.002 and -0.002 < z < H + 0.004)
    state = "closed" if a.closed else "open"
    print(f"{state}, held at {angle:.0f} deg for {a.hold:.1f} s: {out} of {len(pieces)} pieces poured out")


if __name__ == "__main__":
    main()
