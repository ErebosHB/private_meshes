"""Simulate peeling, cutting and pitting the avocado (skipped without MuJoCo)."""
import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec('mujoco'), 'MuJoCo is not installed')
class AvocadoPeelingTests(unittest.TestCase):
    def test_avocado_peels_cuts_and_pits(self):
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/avocado_mujoco_demo.py')],
                                capture_output=True, text=True, timeout=600)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
