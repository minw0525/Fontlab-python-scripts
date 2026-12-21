from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fl9_versions_backup import backup_name, prepare


class BackupTest(unittest.TestCase):
    def setUp(self):
        self.layer = dict(name='Bold', flags=19, active=True, advanceWidth=600,
                          anchors=[dict(name='top', point='300 720')],
                          elements=[dict(elementData=dict(contours=[
                              dict(nodes=['60 0', '60 700 {r:24}', '130 700'])]))])
        self.data = dict(glyph=dict(name='가', layers=[dict(name='Regular'), self.layer]),
                         outlines={'Bold': dict(width=800, points=[])})

    def test_preserve_native_master(self):
        original = deepcopy(self.data)
        raw, sources = prepare(self.data, '가', 'Bold')
        self.assertFalse(sources)
        self.assertEqual(self.data, original)
        self.assertEqual(raw, {k: v for k, v in dict(self.layer, flags=4, advanceWidth=800).items()
                               if k != 'active'})

    def test_repeat_backup(self):
        stem = 'Bold backup a123456'
        self.assertEqual(backup_name('Bold', 'a123456789', []), stem)
        self.assertEqual(backup_name('Bold', 'a123456789', [stem.lower(), stem + ' (2)']),
                         stem + ' (3)')

    def test_components_use_explicit_sources_without_flattening(self):
        self.layer.update(autoRecipe='H+I', metricsWidth='=H', elements=[
            dict(elementData=dict(component=dict(glyphName='H'))),
            dict(component=dict(glyphName='I', layerName='Regular'), transform=dict(xOffset=600))])
        original = deepcopy(self.data)
        raw, sources = prepare(self.data, '가', 'Bold')
        self.assertEqual(sources, [('H', 'Bold'), ('I', 'Regular')])
        self.assertEqual(raw['elements'][0]['elementData']['component']['layerName'], 'Bold')
        self.assertEqual(raw['elements'][1], self.layer['elements'][1])
        self.assertEqual(self.data, original)
        self.assertNotIn('autoRecipe', raw)
        self.assertNotIn('metricsWidth', raw)

    def test_segment_skin_keeps_filter_and_body(self):
        part = dict(kind='segment', glyph='I', fit=True, align='center', layer='Bold')
        group = dict(includes=self.layer['elements'],
                     builder=dict(builderSkin=dict(skinShapes=dict(edge=part))))
        self.layer['elements'] = [dict(elementData=dict(composite=group))]
        raw, sources = prepare(self.data, '가', 'Bold')
        self.assertEqual(sources, [('I', 'Bold')])
        self.assertEqual(self.layer['elements'], raw['elements'])
        part['layer'] = 'Regular'
        with self.assertRaises(ValueError):
            prepare(self.data, '가', 'Bold')

    def test_mismatches_and_incomplete_data(self):
        for glyph, master in [('H', 'Bold'), ('가', 'Light'), ('가', 'Regular')]:
            with self.assertRaises(ValueError):
                prepare(self.data, glyph, master)
        self.layer['elements'] = [dict(elementData=dict(imageId=12))]
        with self.assertRaises(ValueError):
            prepare(self.data, '가', 'Bold')
        self.layer['elements'] = [dict(elementData='reference')]
        with self.assertRaises(ValueError):
            prepare(self.data, '가', 'Bold')
