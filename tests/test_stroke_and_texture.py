"""Exercise the outline math without loading FontLab or Qt."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / 'FL8' / 'Scripts' / 'Stroke_and_Texture.py'
qt = SimpleNamespace(QtGui=SimpleNamespace(QDialog=object), QtCore=None)
with patch.dict(sys.modules, {'fontlab': SimpleNamespace(), 'PythonQt': qt}):
    lettering = SimpleNamespace(**runpy.run_path(str(SCRIPT)))


class OutlineTests(unittest.TestCase):
    def setUp(self):
        self.ring = [0j, 700, 700 + 140j, 140j]
        self.segments = [(a, b - a) for a, b in lettering.edges(self.ring)]
        self.loop = lettering.Boundary(self.ring, self.segments)
        self.loop.prepare_field(7, 800, 0, 140)

    def test_weight_moves_opposite_edges_around_same_center(self):
        for weight in (-1, 0, 1):
            points = self.loop.deform((weight, 0, 0, 0, 0, 0, 0, 0), 140, 7)
            top, bottom = points[50].imag, points[170].imag
            self.assertAlmostEqual((top + bottom) / 2, 70)
            self.assertAlmostEqual(bottom - top, 140 * (1 + .48 * weight))

    def test_counter_and_nearby_stroke(self):
        hole = [100 + 30j, 100 + 110j, 600 + 110j, 600 + 30j]
        segments = self.segments + [(a, b - a) for a, b in lettering.edges(hole)]
        self.assertEqual(lettering.clearance(350 + 30j, 1j, segments), (30, 80))
        self.assertEqual(lettering.clearance(350, -1j, segments), (30, 800))

    def test_texture_is_repeatable_and_can_be_disabled(self):
        texture = (0, 0, 0, 0, .7, .6, .5, 0)
        sample = self.loop.deform(texture, 140, 7)
        self.assertEqual(sample, self.loop.deform(texture, 140, 7))
        self.assertNotEqual(sample, self.loop.deform(texture, 140, 8))
        self.assertEqual(self.loop.deform((0,) * 8, 140, 7), self.loop.points)

    def test_fitted_outline_is_closed(self):
        values = [v / 100 for v in lettering.DEFAULTS]
        segments = lettering.fit(self.loop.deform(values, 140, 7))
        self.assertTrue(segments)
        for a, b in lettering.edges(segments):
            self.assertIn(len(a), (2, 4))
            self.assertEqual(a[-1], b[0])
