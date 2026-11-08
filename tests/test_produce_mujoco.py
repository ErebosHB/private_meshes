"""Simulate handling, peeling, cutting and pitting the avocado (skipped without MuJoCo)."""
import importlib.util
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AVOCADO = ROOT / 'objects/produce/avocado'


@unittest.skipUnless(importlib.util.find_spec('mujoco'), 'MuJoCo is not installed')
class AvocadoCuttingTests(unittest.TestCase):
    """Cuts at random spots, checked on the model at rest (no long simulation)."""

    @classmethod
    def setUpClass(cls):
        import mujoco
        import numpy as np
        sys.path.insert(0, str(ROOT / 'scripts'))
        from produce_peeling import Peeler
        cls.np, cls.mujoco = np, mujoco
        cls.model = mujoco.MjModel.from_xml_path(str(AVOCADO / 'model.xml'))
        cls.data = mujoco.MjData(cls.model)
        cls.peeler = Peeler(cls.model, cls.data, AVOCADO / 'mujoco_peel.json')
        cls.flesh = {c['body']: c for c in json.loads((AVOCADO / 'mujoco_peel.json').read_text())['flesh']}

    def setUp(self):
        self.mujoco.mj_resetData(self.model, self.data)
        self.peeler.reset()
        self.mujoco.mj_forward(self.model, self.data)

    def test_slices_fall_on_the_nearest_slab_boundary(self):
        rng = self.np.random.default_rng(1)
        bounds = self.peeler.slab_bounds  # stem first
        # Random spots within a quarter slab of a boundary: halfway between two, which side a
        # chunk falls on is up to its centre of mass.
        k = rng.integers(1, len(bounds) - 1, 10)
        thickness = self.np.minimum(bounds[k - 1] - bounds[k], bounds[k] - bounds[k + 1])
        for height in bounds[k] + rng.uniform(-0.25, 0.25, 10) * thickness:
            self.setUp()
            self.peeler.slice(height)
            pieces = self.peeler.pieces()
            self.assertEqual(len(pieces), 2, height)
            # Every chunk lies wholly on one side of the boundary nearest to the cut.
            interior = bounds[1:-1]
            boundary = interior[self.np.argmin(abs(interior - height))]
            for piece in pieces:
                tops = {self.flesh[c]['position'][2] > boundary for c in piece}
                self.assertEqual(len(tops), 1, (height, boundary))

    def test_lengthwise_cuts_fall_on_the_nearest_wedge_boundary(self):
        rng = self.np.random.default_rng(2)
        sectors = max(c['sector'] for c in self.flesh.values()) + 1
        width = 2 * math.pi / sectors
        # Random knife angles within 10 degrees of a wedge boundary (see above).
        for angle in rng.integers(0, sectors // 2, 10) * width + rng.uniform(-1, 1, 10) * math.radians(10):
            self.setUp()
            self.peeler.halve(angle)
            pieces = self.peeler.pieces()
            self.assertEqual(len(pieces), 2, angle)
            self.assertEqual(len(pieces[0]), len(pieces[1]), angle)
            # Each half is a run of sectors bounded by the edge nearest the knife.
            for piece in pieces:
                self.assertEqual(len({self.flesh[c]['sector'] for c in piece}), sectors // 2)

    def test_pieces_collide_with_each_other_but_not_themselves(self):
        self.peeler.slice(0.05)
        top, bottom = self.peeler.pieces()
        geom = self.model.geom_contype

        def bits(chunk):
            return {int(geom[g]) for g in self.peeler._flesh_geoms[self.peeler.flesh_names.index(chunk)]}

        self.assertEqual(len({b for c in top for b in bits(c)}), 1)
        a, b = bits(top[0]).pop(), bits(bottom[0]).pop()
        self.assertNotEqual(a, b)
        chunk = self.peeler._flesh_geoms[self.peeler.flesh_names.index(top[0])][0]
        self.assertFalse(self.model.geom_conaffinity[chunk] & a)
        self.assertTrue(self.model.geom_conaffinity[chunk] & b)

    def test_reset_puts_the_fruit_back_together(self):
        self.peeler.halve()
        self.peeler.release_tile(self.peeler.tile_names[300])
        self.mujoco.mj_resetData(self.model, self.data)
        self.peeler.reset()
        self.assertEqual(len(self.peeler.pieces()), 1)
        self.assertEqual(self.peeler.peeled_tiles, [])
        self.assertTrue(self.np.all(self.model.dof_armature == 0))


@unittest.skipUnless(importlib.util.find_spec('mujoco'), 'MuJoCo is not installed')
class AvocadoSimulationTests(unittest.TestCase):
    def test_avocado_handles_peels_cuts_and_pits(self):
        for seed in (0, 1):
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/avocado_mujoco_demo.py'), '--seed', str(seed)],
                                    capture_output=True, text=True, timeout=900)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
