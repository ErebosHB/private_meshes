"""Peel, cut and pit produce models in MuJoCo.

Every part of the fruit is a free body, and equality constraints hold the parts
together: each skin tile is welded to the flesh chunk under it, neighbouring
flesh chunks to each other and the pit into its seat. MuJoCo has no breakable
constraints, so this helper switches them. Call ``Peeler.step()`` after each
``mujoco.mj_step``:

- Peeling. A tile comes off when the weld holding it is loaded past its
  strength for ``release_steps`` steps in a row: pulled outward at an edge with
  more than ``peel_stress`` (Pa) times the tile's area, or dragged along the
  flesh with more than ``shear_stress`` times it. Grab any tile and pull, and the
  peel starts there. Pressing a tile into the flesh (the fruit resting on it, a
  finger on it) never releases it.
- Tearing. Neighbouring tiles are linked by hinges along their shared edge (a
  point connection at each end) that switch on once one of the two has come off,
  so a peeled tile pulls its neighbours along. A link loaded with more than
  ``tear_strength`` (N/m) times its edge length and its toughness tears. Links
  between columns are weaker than the skin's hold on the flesh and links along a
  column (stem to base) stronger, so a peel runs from stem to base in a strip, as
  on a real avocado.
- Cutting. ``cut(point, normal)`` lays a knife plane through the fruit and
  releases every flesh weld and skin link between parts on opposite sides of it.
  The flesh is cut into slabs across its length and wedges around it, so a cut
  falls on the slab or wedge boundary next to the plane: anywhere along the
  fruit, and lengthwise through the axis at any multiple of the wedge angle.
  ``halve()`` and ``slice(height)`` are shortcuts. Each separate piece then
  collides with the others.

The criteria are forces: in equilibrium they are what a robot applies, whatever
the masses of the parts. (How far a part gives under a force is not: MuJoCo's
soft constraints yield in proportion to force over mass.)

The Peeler changes the model as the fruit comes apart (contact bits, and armature
on peeled tiles). After ``mujoco.mj_resetData``, call ``Peeler.reset()``.

    model = mujoco.MjModel.from_xml_path("objects/produce/avocado/model.xml")
    data = mujoco.MjData(model)
    peeler = Peeler(model, data, "objects/produce/avocado/mujoco_peel.json")
    while running:
        mujoco.mj_step(model, data)
        peeler.step()

Use ``prefix`` when the model was attached with a name prefix (MjSpec.attach).
"""
import json
from pathlib import Path

import mujoco
import numpy as np


_EQUALITY = int(mujoco.mjtConstraint.mjCNSTR_EQUALITY)  # numpy compares a pybind enum element by element


class Peeler:
    def __init__(self, model, data, description, prefix="", peel_stress=5000.0, shear_stress=1e6,
                 tear_strength=10.0, release_steps=5, armature=(2e-3, 2e-8)):
        self.model, self.data = model, data
        # Peeled tiles that still hang on links get this armature (kg, kg m^2) on their free
        # joints: inertia without weight. A 0.05 g tile carrying a peel force of a few tenths
        # of a newton is otherwise thrown far within one time step whenever a neighbouring
        # link tears, and the simulation blows up. It only slows how fast a hanging strip
        # swings; how it hangs, and every force, stay the same.
        self.armature = armature
        self.peel_stress, self.shear_stress, self.tear_strength = peel_stress, shear_stress, tear_strength
        # A tile comes off, or a link tears, only once it stays past its limit this many
        # steps in a row, not on a momentary jolt passed through the constraints.
        self.release_steps = release_steps
        spec = json.loads(Path(description).read_text(encoding="utf-8"))
        if spec.get("format") != 2:
            raise ValueError(f"{description} is from an older generator; regenerate the model")

        def ids(kind, names):
            out = np.array([mujoco.mj_name2id(model, kind, prefix + n) for n in names], dtype=int)
            if (out < 0).any():
                missing = [n for n, i in zip(names, out) if i < 0][:3]
                raise ValueError(f"{[prefix + n for n in missing]} not found in the model; is the prefix right?")
            return out

        body, geom, eq = mujoco.mjtObj.mjOBJ_BODY, mujoco.mjtObj.mjOBJ_GEOM, mujoco.mjtObj.mjOBJ_EQUALITY
        bits = spec["bits"]
        self._bit_world, self._bit_skin, self._bit_pit = bits["world"], bits["skin"], bits["pit"]
        self._piece_bits = np.array(bits["flesh"], dtype=np.int64)
        self._flesh_all = int(self._piece_bits.sum())

        flesh = spec["flesh"]
        self.flesh_names = [c["body"] for c in flesh]
        index = {n: i for i, n in enumerate(self.flesh_names)}
        self._flesh_body = ids(body, self.flesh_names)
        self._flesh_geoms = [ids(geom, c["geoms"]) for c in flesh]
        self.slab_bounds = np.array(spec["slabBounds"])  # heights, stem first
        welds = spec["fleshWelds"]
        self._weld_eq = ids(eq, [w["equality"] for w in welds])
        self._weld_a = np.array([index[w["bodies"][0]] for w in welds])
        self._weld_b = np.array([index[w["bodies"][1]] for w in welds])
        self._weld_cut = np.zeros(len(welds), dtype=bool)

        tiles = spec["tiles"]
        self.tile_names = [t["body"] for t in tiles]
        tile_index = {n: i for i, n in enumerate(self.tile_names)}
        self._tile_body = ids(body, self.tile_names)
        self._tile_dof = model.body_dofadr[self._tile_body][:, None] + np.arange(6)
        self._tile_geom = ids(geom, [t["geom"] for t in tiles])
        # While a tile is on, the fruit collides through a copy of it on the flesh chunk under
        # it (much heavier than the tile, so contacts stay firm); its own shape switches on
        # when it comes off.
        self._tile_shell = ids(geom, [t["shell"] for t in tiles])
        self._shell_owner = np.full(model.ngeom, -1)
        self._shell_owner[self._tile_shell] = np.arange(len(tiles))
        self._tile_eq = ids(eq, [t["equality"] for t in tiles])
        self._tile_flesh = np.array([index[t["flesh"]] for t in tiles])
        self._tile_row = np.array([t["row"] for t in tiles])
        self._tile_column = np.array([t["column"] for t in tiles])
        tile_pos = np.array([t["position"] for t in tiles])
        flesh_pos = np.array([c["position"] for c in flesh])
        probes = np.array([t["probes"] for t in tiles])
        self._probe_tile = probes - tile_pos[:, None]
        self._probe_flesh = probes - flesh_pos[self._tile_flesh][:, None]
        self._normal = np.array([t["normal"] for t in tiles])
        # Size of each tile from the midpoints of its edges (stem, base, then the two sides).
        height = np.linalg.norm(probes[:, 1] - probes[:, 0], axis=1)
        width = np.linalg.norm(probes[:, 3] - probes[:, 2], axis=1)
        self._tile_area = height * width
        # From the tile's centre to the midpoints of its edges, along the skin.
        reach = probes - tile_pos[:, None]
        reach -= np.einsum("npi,ni->np", reach, self._normal)[..., None] * self._normal[:, None]
        self._edge_lever = np.maximum(np.linalg.norm(reach, axis=-1), 1e-4)
        self._edge_out = np.cross(reach / self._edge_lever[..., None], self._normal[:, None])
        self._released = np.zeros(len(tiles), dtype=bool)
        self._pulled = np.zeros(len(tiles), dtype=int)

        links = spec["links"]
        # Two point connections per link, at the ends of the tiles' shared edge: a hinge.
        self._link_eq = ids(eq, [n for k in links for n in k["equalities"]]).reshape(-1, 2)
        self._link_a = np.array([tile_index[k["tiles"][0]] for k in links])
        self._link_b = np.array([tile_index[k["tiles"][1]] for k in links])
        self._link_along = np.array([k["kind"] == "along" for k in links])
        self._link_toughness = np.array([k["toughness"] for k in links])
        ends = np.array([k["ends"] for k in links])
        self._edge_length = np.maximum(np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1), 1e-4)
        self._link_on = np.zeros(len(links), dtype=bool)
        self._link_was_on = np.zeros(len(links), dtype=bool)
        self._link_torn = np.zeros(len(links), dtype=bool)
        self._link_cut = np.zeros(len(links), dtype=bool)
        self._stretched = np.zeros(len(links), dtype=int)

        pit = spec["pit"]
        self._pit_eq = ids(eq, [pit["equality"]])[0]
        self._pit_body = ids(body, [pit["body"]])[0]
        self._pit_geoms = ids(geom, pit["geoms"])
        self.pit_flesh = pit["flesh"]
        self.pit_side = pit["side"]

        # Rest positions of every body in the fruit frame, to place cuts in it.
        self._rest = {n: np.array(p) for n, p in zip(self.flesh_names, flesh_pos)}
        self._rest.update(zip(self.tile_names, tile_pos))
        self._rest[pit["body"]] = np.array(pit["position"])
        self._body_of = dict(zip(self.flesh_names, self._flesh_body))
        self._body_of.update(zip(self.tile_names, self._tile_body))
        self._body_of[pit["body"]] = self._pit_body
        self._tile_index = tile_index
        self._index = index
        self._pit_name = pit["body"]

        managed = np.concatenate([*self._flesh_geoms, self._tile_shell, self._tile_geom, self._pit_geoms])
        self._managed_geoms = managed
        self._managed_bodies = np.unique(model.geom_bodyid[managed])
        self.reset()

    def reset(self):
        """Put the fruit back together: every tile on, no link torn, nothing cut. Call it after
        mujoco.mj_resetData, which puts the bodies and the constraints back."""
        for flags in (self._released, self._link_on, self._link_was_on, self._link_torn, self._link_cut,
                      self._weld_cut):
            flags[:] = False
        self._pulled[:] = 0
        self._stretched[:] = 0
        self.data.eq_active[self._link_eq.ravel()] = 0
        self._switch_links()
        self._update_collisions()

    # ------------------------------------------------------------ state

    def attached(self, tile):
        return not self._released[self._tile_index[tile]]

    @property
    def attached_tiles(self):
        return [n for n, r in zip(self.tile_names, self._released) if not r]

    @property
    def peeled_tiles(self):
        return [n for n, r in zip(self.tile_names, self._released) if r]

    def tile_info(self, tile):
        """Row (from the stem), column, flesh chunk and whether the tile is still attached."""
        i = self._tile_index[tile]
        return {"row": int(self._tile_row[i]), "column": int(self._tile_column[i]),
                "flesh": self.flesh_names[self._tile_flesh[i]], "attached": not self._released[i]}

    def linked(self, tile):
        """Tiles a tile is still joined to (links neither torn nor cut)."""
        i = self._tile_index[tile]
        whole = ~(self._link_torn | self._link_cut)
        out = list(self._link_b[whole & (self._link_a == i)]) + list(self._link_a[whole & (self._link_b == i)])
        return [self.tile_names[k] for k in out]

    def peeled_with(self, tile):
        """The peeled tiles that came off together with a tile: joined to it through peeled
        tiles by links, including links that have torn since (a strip that snapped)."""
        i = self._tile_index[tile]
        if not self._released[i]:
            return []
        both = self._link_was_on & self._released[self._link_a] & self._released[self._link_b]
        neighbours = {}
        for a, b in zip(self._link_a[both], self._link_b[both]):
            neighbours.setdefault(a, []).append(b)
            neighbours.setdefault(b, []).append(a)
        reached, frontier = {i}, [i]
        while frontier:
            for k in neighbours.get(frontier.pop(), []):
                if k not in reached:
                    reached.add(k)
                    frontier.append(k)
        return [self.tile_names[k] for k in sorted(reached)]

    def pieces(self):
        """The flesh chunks of each separate piece of flesh, largest first."""
        labels = self._piece_labels()
        groups = [[self.flesh_names[i] for i in np.flatnonzero(labels == p)] for p in np.unique(labels)]
        return sorted(groups, key=len, reverse=True)

    def piece_of(self, name):
        """The flesh chunks of the piece a chunk, a tile or the pit belongs to."""
        chunk = self._chunk_of(name)
        labels = self._piece_labels()
        return [self.flesh_names[i] for i in np.flatnonzero(labels == labels[chunk])]

    def _chunk_of(self, name):
        if name in self._index:
            return self._index[name]
        if name in self._tile_index:
            return self._tile_flesh[self._tile_index[name]]
        if name == self._pit_name:
            return self._index[self.pit_flesh]
        raise KeyError(name)

    def _piece_labels(self):
        """Connected components of the flesh chunks over the welds not cut."""
        parent = np.arange(len(self.flesh_names))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for a, b in zip(self._weld_a[~self._weld_cut], self._weld_b[~self._weld_cut]):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[max(ra, rb)] = min(ra, rb)
        return np.array([find(i) for i in range(len(parent))])

    def _constraint_forces(self, eqs, rows):
        """The first rows of the constraint force of each equality in eqs (zero where it is
        off): for a weld or a connect, the force on its first body in world coordinates."""
        d = self.data
        eq_rows = np.flatnonzero(d.efc_type[:d.nefc] == _EQUALITY)
        ids, first = np.unique(d.efc_id[eq_rows], return_index=True)
        first_row = np.full(self.model.neq, -1)
        first_row[ids] = eq_rows[first]
        row = first_row[eqs]
        on = row >= 0
        out = np.zeros((*np.shape(eqs), rows))
        out[on] = d.efc_force[row[on][:, None] + np.arange(rows)]
        return out

    def _wrenches(self, eqs):
        """Force (N) and torque (N m) each weld in eqs applies to its first body (world)."""
        wrench = self._constraint_forces(eqs, 6)
        return wrench[:, :3], 0.5 * wrench[:, 3:]  # MuJoCo's rotational weld rows carry twice the torque

    def loads(self):
        """Per tile, the load on the weld holding it to the flesh (N): pulling it outward at
        its most loaded edge, and dragging it along the flesh. Peeled tiles give 0.

        The edge load treats the tile as held at the midpoints of two opposite edges: the
        outward pull plus the moment tipping it toward an edge over the distance to that
        edge. A force lifting one edge alone shows there twice, so a tile peels from an
        edge at half the force it takes to lift it whole; pressing an edge down loads the
        opposite edge with nothing."""
        force, torque = self._wrenches(self._tile_eq)
        rot = self.data.xmat[self._flesh_body[self._tile_flesh]].reshape(-1, 3, 3)
        normal = np.einsum("nij,nj->ni", rot, self._normal)
        # The weld's force on the tile holds it in place: a pull outward shows as an inward
        # force, and a moment lifting an edge as a torque turning it back.
        pull = -np.einsum("ni,ni->n", force, normal)
        lever = np.einsum("nij,npj->npi", rot, self._edge_out)
        tip = -np.einsum("ni,npi->np", torque, lever) / self._edge_lever
        edge = (pull[:, None] + tip).max(axis=1)
        drag = force + pull[:, None] * normal
        drag += self._shell_drag()
        shear = np.linalg.norm(drag, axis=1)
        out = np.stack([edge, shear], axis=1)
        out[self._released] = 0
        return out

    def _shell_drag(self):
        """Per tile, the friction of contacts on its shell along the flesh (N, world)."""
        d = self.data
        drag = np.zeros((len(self.tile_names), 3))
        if not d.ncon:
            return drag
        g1, g2 = d.contact.geom1[:d.ncon], d.contact.geom2[:d.ncon]
        hit = np.flatnonzero((self._shell_owner[g1] >= 0) | (self._shell_owner[g2] >= 0))
        local = np.zeros(6)
        for c in hit:
            mujoco.mj_contactForce(self.model, d, c, local)
            # The friction: the force's tangential part in the contact frame, which geom1 exerts
            # on geom2. (Measured against the tile's normal instead, a hard squeeze arriving a
            # few degrees off it would count as drag.)
            frame = d.contact.frame[c].reshape(3, 3)
            friction = local[1] * frame[1] + local[2] * frame[2]
            for geom, sign in ((g1[c], -1.0), (g2[c], 1.0)):
                k = self._shell_owner[geom]
                if k >= 0:
                    drag[k] += sign * friction
        return drag

    def tension(self):
        """Per link, the load (N) trying to tear it: twice the larger of the forces at the two
        ends of the shared edge, so a tear that starts at one end takes less force than
        pulling the tiles straight apart. Folding along the edge loads neither end."""
        force = np.linalg.norm(self._constraint_forces(self._link_eq, 3), axis=-1)
        out = 2 * force.max(axis=1)
        out[~self._link_on] = 0
        return out

    # ---------------------------------------------------------- actions

    def step(self):
        """Peel every tile pulled off its seat and tear every link stretched past its limit;
        returns the names of the tiles that came off."""
        edge, shear = self.loads().T
        pulled = ~self._released & ((edge > self.peel_stress * self._tile_area)
                                    | (shear > self.shear_stress * self._tile_area))
        self._pulled = np.where(pulled, self._pulled + 1, 0)
        released = np.flatnonzero(self._pulled >= self.release_steps)
        limit = self.tear_strength * self._edge_length * self._link_toughness
        stretched = self._link_on & (self.tension() > limit)
        self._stretched = np.where(stretched, self._stretched + 1, 0)
        torn = self._stretched >= self.release_steps
        if torn.any():
            self._link_torn |= torn
            self._stretched[torn] = 0
        if len(released):
            self._release(released)
        elif torn.any():
            self._switch_links()
        return [self.tile_names[k] for k in released]

    def release_tile(self, tile):
        self._release([self._tile_index[tile]])

    def peel_all(self):
        self._release(np.arange(len(self.tile_names)))

    def _release(self, k):
        k = np.asarray(k, dtype=int)
        self._released[k] = True
        self._pulled[k] = 0
        self.data.eq_active[self._tile_eq[k]] = 0
        self._switch_links()
        self._update_collisions()

    def _switch_links(self):
        want = ~(self._link_torn | self._link_cut) & (self._released[self._link_a] | self._released[self._link_b])
        changed = want != self._link_on
        self.data.eq_active[self._link_eq[changed].ravel()] = np.repeat(want[changed], 2)
        self._link_on = want
        self._link_was_on |= want
        hanging = np.zeros(len(self.tile_names), dtype=bool)
        hanging[self._link_a[want]] = True
        hanging[self._link_b[want]] = True
        hanging &= self._released
        self.model.dof_armature[self._tile_dof[:, :3]] = np.where(hanging, self.armature[0], 0.0)[:, None]
        self.model.dof_armature[self._tile_dof[:, 3:]] = np.where(hanging, self.armature[1], 0.0)[:, None]

    def cut(self, point=None, normal=None, body=None):
        """Cut with a knife plane through point with the given normal.

        Without body, point and normal are in world coordinates and every piece of flesh
        the plane separates is cut. With body (the name of a flesh chunk, a skin tile or
        the pit), they are in the fruit's own frame as that body carries it (metres, Z
        along the long axis from the base) and only the piece holding that body is cut.
        Without point and normal, the fruit is halved through its axis, across x.
        Returns the number of flesh welds cut."""
        if point is None and normal is None:
            return self.halve(body=body)
        point, normal = np.asarray(point, float), np.asarray(normal, float)
        d = self.data
        if body is not None:
            b = self._body_of[body]
            rot = d.xmat[b].reshape(3, 3)
            point = d.xpos[b] + rot @ (point - self._rest[body])
            normal = rot @ normal
            labels = self._piece_labels()
            inside = labels == labels[self._chunk_of(body)]
        else:
            inside = np.ones(len(self.flesh_names), dtype=bool)
        side = (d.xipos[self._flesh_body] - point) @ normal > 0
        welds = ~self._weld_cut & inside[self._weld_a] & (side[self._weld_a] != side[self._weld_b])
        self._weld_cut |= welds
        d.eq_active[self._weld_eq[welds]] = 0
        ca, cb = self._tile_flesh[self._link_a], self._tile_flesh[self._link_b]
        self._link_cut |= inside[ca] & (side[ca] != side[cb])
        self._switch_links()
        self._update_collisions()
        return int(welds.sum())

    def halve(self, angle=0.0, body=None):
        """Cut lengthwise through the fruit's axis. angle (radians) turns the knife about the
        axis from the plane x = 0, the one the URDF halves are cut along; the cut lands on the
        nearest boundary between flesh wedges. With body, only its piece is cut."""
        return self._cut_fruit_frame([0.0, 0.0, 0.0], [np.cos(angle), np.sin(angle), 0.0], body)

    def slice(self, height, body=None):
        """Cut across the long axis at height metres above the base; the cut lands on the
        nearest boundary between flesh slabs. With body, only its piece is cut."""
        return self._cut_fruit_frame([0.0, 0.0, height], [0.0, 0.0, 1.0], body)

    def _cut_fruit_frame(self, point, normal, body):
        if body is not None:
            return self.cut(point, normal, body=body)
        # Every piece, with the plane where the first flesh chunk carries the fruit frame.
        reference = self.flesh_names[0]
        b = self._body_of[reference]
        rot = self.data.xmat[b].reshape(3, 3)
        world_point = self.data.xpos[b] + rot @ (np.asarray(point, float) - self._rest[reference])
        return self.cut(world_point, rot @ np.asarray(normal, float))

    def remove_pit(self):
        """Free the pit from its seat in the flesh; it still collides with the flesh."""
        self.data.eq_active[self._pit_eq] = 0

    # -------------------------------------------------------- collisions

    def _update_collisions(self):
        """Give every piece of flesh its own contact bit, so pieces collide with each other but
        not with themselves. The skin collides with the world and with other pieces: through
        the shells on the flesh while on, through the tiles themselves (with all flesh) once
        peeled. MuJoCo filters contacts by the OR of a body's geom bits first, so the body
        bits are updated too."""
        m = self.model
        labels = self._piece_labels()
        first = {}
        for i, label in enumerate(labels):
            first.setdefault(label, len(first))
        piece_bit = self._piece_bits[[first[label] % len(self._piece_bits) for label in labels]]
        world, pit, everything = self._bit_world, self._bit_pit, self._flesh_all
        for chunk, geoms in enumerate(self._flesh_geoms):
            bit = int(piece_bit[chunk])
            m.geom_contype[geoms] = bit
            m.geom_conaffinity[geoms] = world | pit | (everything & ~bit)
        own = piece_bit[self._tile_flesh]
        on = ~self._released
        m.geom_contype[self._tile_shell] = np.where(on, self._bit_skin, 0)
        m.geom_conaffinity[self._tile_shell] = np.where(on, world | (everything & ~own), 0)
        m.geom_contype[self._tile_geom] = np.where(on, 0, self._bit_skin)
        m.geom_conaffinity[self._tile_geom] = np.where(on, 0, world | everything)
        geoms, bodies = self._managed_geoms, self._managed_bodies
        m.body_contype[bodies] = 0
        m.body_conaffinity[bodies] = 0
        np.bitwise_or.at(m.body_contype, m.geom_bodyid[geoms], m.geom_contype[geoms])
        np.bitwise_or.at(m.body_conaffinity, m.geom_bodyid[geoms], m.geom_conaffinity[geoms])
