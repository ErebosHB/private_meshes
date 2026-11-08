"""Peel, cut and pit produce models in MuJoCo.

MuJoCo has no breakable constraints, so this helper plays that role. Every skin
tile is held to its flesh by an equality constraint; call ``Peeler.step()`` after
each ``mujoco.mj_step`` and any tile pulled more than ``release_distance``
metres off its seat on the flesh, or dragged ``release_shear`` metres along it,
for ``release_steps`` steps in a row, is let go. Pulling one tile hands the load to
its neighbour through the strip's hinges, so a strip tears off progressively.

The criterion is a distance, not a force, because MuJoCo scales constraint
forces with the mass of the bodies involved: a 0.2 g tile never reaches a
newton-sized force, however hard it is pulled. Pressing a tile into the flesh
(the fruit resting on it, a finger on it) never releases it.

    model = mujoco.MjModel.from_xml_path("objects/produce/avocado/model.xml")
    data = mujoco.MjData(model)
    peeler = Peeler(model, data, "objects/produce/avocado/mujoco_peel.json")
    while running:
        mujoco.mj_step(model, data)
        peeler.step()

The flesh is cut into slices, each a body welded to its neighbours and across the
cut to the other half; ``cut()`` separates the halves and ``slice()`` the slices,
so the flesh can be taken apart piece by piece. The pit collides with the flesh
all along; ``remove_pit()`` only frees it from its seat.

Use ``prefix`` when the model was attached with a name prefix (MjSpec.attach). With
MuJoCo 3.x attach without a prefix: it does not prefix the bodies a skin follows.
Released tiles start colliding with the flesh they came from.
"""
import json
from pathlib import Path

import mujoco
import numpy as np


class Peeler:
    def __init__(self, model, data, description, prefix="", release_distance=0.0015,
                 release_shear=0.003, release_steps=5):
        self.model, self.data = model, data
        self.release_distance = release_distance
        self.release_shear = release_shear
        # A tile tears only once it stays past a limit this many steps in a row, not on a
        # momentary jolt passed through the constraints.
        self.release_steps = release_steps
        spec = json.loads(Path(description).read_text(encoding="utf-8"))

        def eq_id(name):
            return mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_EQUALITY, prefix + name)

        def body_id(name):
            return mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, prefix + name)

        def geom_id(name):
            return mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, prefix + name)

        self.tiles = [{
            "name": t["body"], "strip": t["strip"], "index": t["index"],
            "eq": eq_id(t["equality"]), "geom": geom_id(t["geom"]),
            "flesh": body_id(t["flesh"]), "normal": np.array(t["normal"]),
        } for t in spec["tiles"]]
        for t in self.tiles:
            if min(t["eq"], t["geom"], t["flesh"]) < 0:
                raise ValueError(f"Tile {prefix}{t['name']} not found; is the prefix right?")
        constraints = spec["constraints"]
        cut, pit = constraints["cut"], constraints["pit"]
        self.cut_eqs = [eq_id(name) for name in cut.get("equalities", [cut.get("equality")])]
        self.slice_eqs = [{"eq": eq_id(w["equality"]), "side": w["side"], "slice": w["slice"]}
                          for w in constraints.get("slices", [])]
        self.skin_joins = [{"eq": eq_id(j["equality"]), "side": j["side"], "slice": j["slice"]}
                           for j in spec.get("skinJoins", [])]
        self.flesh = spec.get("flesh", {})  # flesh bodies per half, stem to base
        self.pit_eq = eq_id(pit["equality"])
        self.pit_flesh = pit["flesh"]
        self.pit_side = pit.get("side", "left" if pit["flesh"].endswith("left") else "right")
        pit_body = body_id(pit["body"])
        self.pit_geoms = [g for g in range(model.ngeom) if model.geom_bodyid[g] == pit_body]
        self.release_collision = spec["releaseCollision"]
        self._eq = np.array([t["eq"] for t in self.tiles])
        self._flesh = np.array([t["flesh"] for t in self.tiles])
        self._normals = np.array([t["normal"] for t in self.tiles])
        self._steps_pulled = np.zeros(len(self.tiles), dtype=int)

    # ------------------------------------------------------------ state

    def attached(self, tile):
        return bool(self.data.eq_active[tile["eq"]])

    @property
    def attached_tiles(self):
        return [t["name"] for t in self.tiles if self.attached(t)]

    @property
    def peeled_tiles(self):
        return [t["name"] for t in self.tiles if not self.attached(t)]

    def separations(self):
        """Per tile: how far (m) it is pulled outward off its seat, and dragged along it."""
        d = self.data
        rows = np.flatnonzero(d.efc_type[:d.nefc] == mujoco.mjtConstraint.mjCNSTR_EQUALITY)
        ids, first = np.unique(d.efc_id[rows], return_index=True)
        first_row = np.full(self.model.neq, -1)
        first_row[ids] = rows[first]
        tile_rows = first_row[self._eq]
        constrained = tile_rows >= 0
        gaps = np.zeros((len(self.tiles), 3))  # tile anchor minus flesh anchor, world frame
        gaps[constrained] = d.efc_pos[tile_rows[constrained, None] + np.arange(3)]
        normals = np.einsum("nij,nj->ni", d.xmat[self._flesh].reshape(-1, 3, 3), self._normals)
        outward = np.einsum("ni,ni->n", gaps, normals)
        shear = np.linalg.norm(gaps - outward[:, None] * normals, axis=1)
        return np.stack([outward, shear], axis=1)

    # ---------------------------------------------------------- actions

    def release_tile(self, tile):
        self.data.eq_active[tile["eq"]] = 0
        self.model.geom_conaffinity[tile["geom"]] = self.release_collision["skin"]

    def step(self):
        """Release every attached tile pulled off or dragged further than its limit."""
        outward, shear = self.separations().T
        pulled = (outward > self.release_distance) | (shear > self.release_shear)
        self._steps_pulled = np.where(pulled, self._steps_pulled + 1, 0)
        released = []
        for k in np.flatnonzero(self._steps_pulled >= self.release_steps):
            self.release_tile(self.tiles[k])
            released.append(self.tiles[k]["name"])
        return released

    def peel_strip(self, strip):
        for tile in self.tiles:
            if tile["strip"] == strip:
                self.release_tile(tile)

    def peel_all(self):
        for tile in self.tiles:
            self.release_tile(tile)

    def cut(self):
        """Separate the two flesh halves (the fruit has been cut around the pit)."""
        for eq in self.cut_eqs:
            self.data.eq_active[eq] = 0

    def slice(self, side=None, index=None):
        """Cut through the flesh and the skin after slice ``index`` (counted from the stem)
        of one half, or at every slice of a half, or of both halves when no side is given."""
        for link in self.slice_eqs + self.skin_joins:
            if side in (None, link["side"]) and index in (None, link["slice"]):
                self.data.eq_active[link["eq"]] = 0

    def remove_pit(self):
        """Free the pit from its seat in the flesh."""
        self.data.eq_active[self.pit_eq] = 0
        for g in self.pit_geoms:
            self.model.geom_conaffinity[g] = self.release_collision["pit"]
