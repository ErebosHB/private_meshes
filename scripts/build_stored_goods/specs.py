"""Stored goods: carton definitions shared by the physics fill, the URDF writer and the Blender build.

Every carton is described as links made of axis-aligned boxes in the link frame:
  vis  -> (center, size, material) visual boxes, board 0.6 mm thick
  col  -> (center, size) collision boxes, 3 mm thick, outer face flush with the visual outer face,
          so the carton is exact from outside and stays hollow inside.
Coordinates are metres, Z up, front toward -Y, origin at floor level in the centre of the footprint.
"""
import math

T_VIS = 0.0006      # folding boxboard
T_COL = 0.003       # collision slab thickness (robust against tunnelling)
BOARD_DENSITY = 700.0

ADDED = "2026-11-29"


def _box_inertia(m, sx, sy, sz):
    return (m * (sy * sy + sz * sz) / 12, m * (sx * sx + sz * sz) / 12, m * (sx * sx + sy * sy) / 12)


def inertial_from_boxes(boxes, density=BOARD_DENSITY, thickness=T_VIS):
    """Mass, COM and inertia tensor (about the COM) of thin board panels given as visual boxes."""
    parts = []
    for c, s, *_ in boxes:
        m = s[0] * s[1] * s[2] * density
        if m <= 0:
            continue
        parts.append((m, c, s))
    M = sum(p[0] for p in parts)
    com = [sum(p[0] * p[1][i] for p in parts) / M for i in range(3)]
    I = [[0.0] * 3 for _ in range(3)]
    for m, c, s in parts:
        ix, iy, iz = _box_inertia(m, *s)
        d = [c[i] - com[i] for i in range(3)]
        dd = sum(v * v for v in d)
        loc = [[ix, 0, 0], [0, iy, 0], [0, 0, iz]]
        for a in range(3):
            for b in range(3):
                I[a][b] += loc[a][b] + m * ((dd if a == b else 0) - d[a] * d[b])
    return M, com, I


class Link:
    def __init__(self, name, parent=None, joint=None):
        self.name, self.parent, self.joint = name, parent, joint
        self.vis, self.col = [], []

    def panel(self, center, size, normal, mat="board", collide=True, visual=True):
        """A board panel. normal = outward unit axis, e.g. (0,-1,0) for a front wall."""
        if visual:
            self.vis.append((tuple(center), tuple(size), mat))
        if collide:
            ax = [abs(v) for v in normal].index(1)
            sgn = normal[ax]
            outer = center[ax] + sgn * size[ax] / 2
            c = list(center)
            s = list(size)
            c[ax] = outer - sgn * T_COL / 2
            s[ax] = T_COL
            self.col.append((tuple(c), tuple(s)))

    def print_box(self, center, size, mat):
        """Visual-only print / film layer."""
        self.vis.append((tuple(center), tuple(size), mat))


def build_carton(spec):
    """Return (links, frames) for a spec. Joint dict: type, xyz, axis, lower, upper, inspect."""
    slug, W, D, H = spec["slug"], spec["W"], spec["D"], spec["H"]
    t = T_VIS
    body = Link(f"{slug}_body")
    hw = H - t                        # wall height, lid / top panel sits on top
    body.panel((0, 0, t / 2), (W, D, t), (0, 0, -1))
    # front wall, optionally with a film window
    win = spec.get("window")
    if win:
        wx0, wx1, wz0, wz1 = win          # window in front-face coordinates
        y = -D / 2 + t / 2
        # collision: one full wall
        body.panel((0, y, hw / 2), (W, t, hw), (0, -1, 0), visual=False)
        # visuals around the opening
        body.panel(((-W / 2 + wx0) / 2, y, hw / 2), (wx0 + W / 2, t, hw), (0, -1, 0), collide=False)
        body.panel(((W / 2 + wx1) / 2, y, hw / 2), (W / 2 - wx1, t, hw), (0, -1, 0), collide=False)
        body.panel(((wx0 + wx1) / 2, y, wz0 / 2), (wx1 - wx0, t, wz0), (0, -1, 0), collide=False)
        body.panel(((wx0 + wx1) / 2, y, (wz1 + hw) / 2), (wx1 - wx0, t, hw - wz1), (0, -1, 0), collide=False)
        body.print_box(((wx0 + wx1) / 2, y + t * 0.2, (wz0 + wz1) / 2), (wx1 - wx0, t * 0.3, wz1 - wz0), "film")
    else:
        body.panel((0, -D / 2 + t / 2, hw / 2), (W, t, hw), (0, -1, 0))
    body.panel((0, D / 2 - t / 2, hw / 2), (W, t, hw), (0, 1, 0))
    body.panel((-W / 2 + t / 2, 0, hw / 2), (t, D - 2 * t, hw), (-1, 0, 0))
    body.panel((W / 2 - t / 2, 0, hw / 2), (t, D - 2 * t, hw), (1, 0, 0))
    for c, s, m in spec.get("prints", []):
        body.print_box(c, s, m)

    links = [body]
    frames = []
    closure = spec["closure"]
    inner = (W - 2 * T_COL, D - 2 * T_COL)

    def lid_link(name, tongue=0.0, skirt=0.0):
        """Lid hinged on the back top edge, opening up and backwards (axis -X)."""
        lid = Link(f"{slug}_{name}", body.name,
                   dict(type="revolute", xyz=(0, D / 2, H), axis=(-1, 0, 0), lower=0.0,
                        upper=spec.get("lid_upper", 2.6), inspect=spec.get("lid_inspect", 2.2)))
        lid.panel((0, -D / 2, -t / 2), (W, D, t), (0, 0, 1))
        if tongue:
            # tuck tongue folds down just inside the front wall
            ty = -D + T_COL + 0.0005 + t / 2
            lid.panel((0, ty, -t - tongue / 2), (W - 2 * T_COL - 0.002, t, tongue), (0, -1, 0))
        if skirt:
            # short skirt that overlaps the outside of the front wall
            lid.panel((0, -D - t / 2, -skirt / 2), (W + 2 * t, t, skirt), (0, -1, 0))
        frames.append((f"{slug}_{name}_grip", lid.name, (0, -D + 0.004, -0.002), "grasp"))
        return lid

    if closure == "tuck_lid_dust_flaps":
        lid = lid_link("lid", tongue=spec["tongue"])
        links.append(lid)
        L = spec["dust_flap"]
        for side, sx, axis in (("left", -1, (0, -1, 0)), ("right", 1, (0, 1, 0))):
            f = Link(f"{slug}_{side}_dust_flap", body.name,
                     dict(type="revolute", xyz=(sx * (W / 2 - t), 0, H - t), axis=axis, lower=0.0,
                          upper=1.92, inspect=1.4))
            f.panel((-sx * L / 2, 0, -t / 2), (L, D - 2 * t - 0.002, t), (0, 0, 1))
            links.append(f)
        pour = dict(axis=(1, 0, 0), sign=1.0, edge=(0, -D / 2, H), opening="top")
    elif closure == "tuck_lid":
        lid = lid_link("lid", tongue=spec.get("tongue", 0.0), skirt=spec.get("skirt", 0.0))
        links.append(lid)
        pour = dict(axis=(1, 0, 0), sign=1.0, edge=(0, -D / 2, H), opening="top")
    elif closure == "pour_flap":
        Lp = spec["pour_len"]
        # fixed top panel over the rest of the box
        body.panel((-Lp / 2, 0, H - t / 2), (W - Lp, D, t), (0, 0, 1))
        f = Link(f"{slug}_pour_flap", body.name,
                 dict(type="revolute", xyz=(W / 2, 0, H), axis=(0, 1, 0), lower=0.0, upper=1.92,
                      inspect=spec.get("flap_inspect", 1.4)))
        f.panel((-Lp / 2, 0, -t / 2), (Lp, D, t), (0, 0, 1))
        links.append(f)
        frames.append((f"{slug}_pour_flap_grip", f.name, (-Lp + 0.004, 0, -0.002), "grasp"))
        pour = dict(axis=(0, 1, 0), sign=1.0, edge=(W / 2, 0, H), opening="flap")
    else:
        raise ValueError(closure)

    # body frames
    zin0, zin1 = T_COL, H - T_COL
    frames.insert(0, (f"{slug}_contents_volume", body.name, (0, 0, (zin0 + zin1) / 2), "container_volume"))
    frames.insert(1, (f"{slug}_body_grip", body.name, (0, 0, H * 0.55), "grasp"))
    frames.append((f"{slug}_pour_edge", body.name, pour["edge"], "pour_edge"))
    return links, frames, pour


# ---------------------------------------------------------------------------------------------
# Pieces. "col" is one URDF primitive; visual meshes are built in Blender from "kind".

PIECES = {
    "cereal_pillow": dict(kind="pillow", col=("box", (0.022, 0.018, 0.009)), mass=0.0011, mat="cereal",
                          label="cereal pillow"),
    "penne": dict(kind="penne", col=("cylinder", 0.0048, 0.036), mass=0.0011, mat="pasta", label="penne"),
    "noodle_nest": dict(kind="nest", col=("cylinder", 0.0305, 0.026), mass=0.031, mat="pasta",
                        label="egg noodle nest"),
    "sugar_cube": dict(kind="cube", col=("box", (0.015, 0.015, 0.011)), mass=0.0027, mat="sugar",
                       label="sugar cube"),
}


def piece_inertia(p):
    m = p["mass"]
    kind, *dims = p["col"]
    if kind == "box":
        return _box_inertia(m, *dims[0])
    r, L = dims
    ixx = m * (3 * r * r + L * L) / 12
    return (ixx, ixx, m * r * r / 2)


def piece_maxdim(p):
    kind, *dims = p["col"]
    if kind == "box":
        return max(dims[0])
    r, L = dims
    return math.hypot(2 * r, L)


# ---------------------------------------------------------------------------------------------
# The four cartons.

def _front_band(W, D, z0, z1, mat="accent"):
    return ((0, -D / 2 - 0.00012, (z0 + z1) / 2), (W * 0.999, 0.0002, z1 - z0), mat)


def _front_rect(x0, x1, z0, z1, D, mat):
    return (((x0 + x1) / 2, -D / 2 - 0.00022, (z0 + z1) / 2), (x1 - x0, 0.0002, z1 - z0), mat)


def _side_band(W, D, z0, z1, side, mat="accent"):
    x = side * (W / 2 + 0.00012)
    return ((x, 0, (z0 + z1) / 2), (0.0002, D * 0.999, z1 - z0), mat)


SPECS = []

# 170 cereal box: tall carton, tuck lid on the back edge, two dust flaps
W, D, H = 0.195, 0.07, 0.29
SPECS.append(dict(
    id="170", slug="cereal_box_tuck_top", name="Cereal Box, Tuck Top",
    type="cereal box", W=W, D=D, H=H, closure="tuck_lid_dust_flaps", tongue=0.022, dust_flap=0.03,
    piece="cereal_pillow", count=340, fill_clear=0.034, fill="drop",
    prints=[_front_band(W, D, 0.03, 0.12), _front_rect(-0.07, 0.07, 0.165, 0.245, D, "dark"),
            _side_band(W, D, 0.03, 0.12, -1), _side_band(W, D, 0.03, 0.12, 1)],
    desc="Tall breakfast-cereal carton with a tuck-in lid and two dust flaps; {count} cereal pillows inside "
         "are loose bodies that pour out of the open top when the box is tipped forward.",
    pour_angles=[30, 60, 90, 120, 150], render_angle=120,
))

# 171 penne box: closed top with a pour flap at the right end, film window on the front
W, D, H = 0.165, 0.07, 0.245
SPECS.append(dict(
    id="171", slug="penne_box_pour_flap", name="Pasta Box with Pour Flap, Penne",
    type="pasta box", W=W, D=D, H=H, closure="pour_flap", pour_len=0.07,
    piece="penne", count=430, fill_clear=0.012, fill="drop",
    window=(-0.045, 0.045, 0.06, 0.17),
    prints=[_front_band(W, D, 0.012, 0.045), _front_rect(-0.06, 0.06, 0.19, 0.225, D, "dark"),
            _side_band(W, D, 0.012, 0.045, -1), _side_band(W, D, 0.012, 0.045, 1)],
    desc="Short-pasta carton with a glued top and a pour flap over its right end, plus a film window; "
         "{count} penne inside are loose bodies that pour through the flap when the box is tipped right.",
    pour_angles=[30, 60, 90, 120, 150], render_angle=120,
))

# 172 noodle nest box: low carton of egg-noodle nests, tuck lid, film window
W, D, H = 0.15, 0.072, 0.142
SPECS.append(dict(
    id="172", slug="noodle_nest_box", name="Egg Noodle Nest Box, Tuck Lid",
    type="noodle box", W=W, D=D, H=H, closure="tuck_lid", tongue=0.016,
    piece="noodle_nest", count=8, fill_clear=0.02, fill="nests",
    window=(-0.05, 0.05, 0.035, 0.105),
    prints=[_front_band(W, D, 0.008, 0.028), _front_rect(-0.05, 0.05, 0.112, 0.128, D, "dark"),
            _side_band(W, D, 0.008, 0.028, -1), _side_band(W, D, 0.008, 0.028, 1)],
    desc="Carton of dried egg-noodle nests with a tuck-in lid and a film window; the {count} nests are "
         "loose bodies that tumble out when the open box is tipped forward.",
    pour_angles=[30, 60, 90, 120, 150], render_angle=120,
))

# 173 sugar cube box: small carton, flip lid with a skirt over the front wall
W, D, H = 0.11, 0.07, 0.112
SPECS.append(dict(
    id="173", slug="sugar_cube_box_flip_lid", name="Sugar Cube Box, Flip Lid",
    type="sugar cube box", W=W, D=D, H=H, closure="tuck_lid", skirt=0.018,
    piece="sugar_cube", count=0, fill_clear=0.006, fill="grid",
    prints=[_front_band(W, D, 0.02, 0.055), _side_band(W, D, 0.02, 0.055, -1), _side_band(W, D, 0.02, 0.055, 1)],
    desc="Small sugar carton with a flip lid whose skirt closes over the front wall; {count} sugar cubes "
         "packed in layers are loose bodies that slide out when the open box is tipped forward.",
    pour_angles=[30, 60, 90, 120, 150], render_angle=120,
))

BY_ID = {s["id"]: s for s in SPECS}
