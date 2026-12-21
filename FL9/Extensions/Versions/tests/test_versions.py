import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fl9_versions_store import Versions, snapshot
from fl9_versions_diff import changes, details, differences


class VersionsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / '작업 Test.vfc'
        self.source.write_bytes(b'original')
        self.store = Versions(self.source)
        names = ['가', 'H', 'h', 'H.alt', 'H_alt', 'a/b']
        self.glyphs = [dict(name=n, layers=[dict(name='Regular', advanceWidth=600),
                                            dict(name='Bold', advanceWidth=700)]) for n in names]
        self.doc = dict(version=8, font=dict(glyphs=self.glyphs, upm=1000))
        self.paths = {}

    def record(self, message='새 버전'):
        return self.store.commit(message, snapshot(self.doc, self.paths.get))

    def test_working_comparison_is_read_only(self):
        def working(base):
            return changes(self.store, base, working=snapshot(self.doc, self.paths.get))
        self.assertEqual([], self.store.timeline())
        self.assertEqual(7, len(working(None)))
        self.assertFalse(self.store.root.exists())
        base = self.record()
        self.assertEqual([], working(base))
        self.glyphs[0]['layers'][1]['advanceWidth'] = 723
        self.paths['H.alt'] = {'Regular': {'width': 600, 'points': [[0, 1, 2]]}}
        rows = working(base)
        self.assertEqual([('가', '수정'), ('H.alt', '윤곽만')], [r[:2] for r in rows])
        layer, old, new, _, _ = details(self.store, rows[0])[0]
        self.assertEqual('Bold', layer)
        self.assertEqual(['자폭   700 → 723'], list(differences(old, new)))
        self.assertEqual(base, self.store.timeline()[0][0])
        self.assertEqual(b'original', self.source.read_bytes())

    def test_parent_comparison_and_font_data(self):
        first = self.record()
        removed = self.glyphs.pop()
        self.glyphs.append(dict(name='new', layers=removed['layers']))
        self.doc['font']['upm'] = 2048
        second = self.record()
        self.glyphs[0]['layers'][0]['advanceWidth'] = 800
        last = self.record()
        self.assertEqual([last, second, first], [r[0] for r in self.store.timeline()])
        self.assertEqual(7, len(changes(self.store, None, first)))
        rows = changes(self.store, first, second)
        self.assertEqual({'new': '추가', 'a/b': '삭제', None: '폰트 정보'},
                         {r.name: r.state for r in rows})
        for row in rows:
            _, old, new, _, _ = details(self.store, row)[0]
            if row.name is None:
                self.assertIn('font  upm   1000 → 2048', list(differences(old, new)))
            else:
                self.assertEqual(row.state == '추가', not old)
                self.assertEqual(row.state == '삭제', not new)
        self.assertEqual(['가'], [r.name for r in changes(self.store, second, last)])

    def test_glyph_log_and_original(self):
        self.assertEqual([], self.store.glyph_versions('H'))
        self.assertFalse(self.store.root.exists())
        first = self.record()
        self.glyphs[0]['layers'][0]['advanceWidth'] = 713
        second = self.record('폭 변경')
        self.glyphs[2]['unicode'] = '0068'
        self.record()
        self.assertEqual([second, first], [v[0] for v in self.store.glyph_versions('가')])
        self.assertEqual('폭 변경', self.store.glyph_versions('가')[0][2])
        self.assertEqual(600, self.store.glyph(first, '가')['glyph']['layers'][0]['advanceWidth'])
        self.assertEqual(self.glyphs[0], self.store.glyph(second, '가')['glyph'])
        self.assertEqual(b'original', self.source.read_bytes())
        self.assertEqual(1, len(self.store.glyph_versions('H')))
        self.store.git('fsck', '--strict')

    def test_noise_and_dependencies(self):
        self.record()
        self.doc['workspace'] = dict(tabs=['가'])
        self.glyphs[0]['lastModified'] = 'now'
        self.assertIsNone(self.record())
        self.paths['가'] = {'Regular': {'points': [[0,1,2]]}}
        self.record()
        self.assertEqual(2, len(self.store.glyph_versions('가')))
        self.assertEqual(1, len(self.store.glyph_versions('H.alt')))

    def test_reassembly_and_names(self):
        rev = self.record()
        doc = json.loads(self.store.git('show', rev + ':font.json'))
        doc['font']['glyphs'] = [self.store.glyph(rev, n)['glyph'] for n in doc.pop('glyphOrder')]
        self.assertEqual(self.doc, doc)

    def test_duplicate_and_failure_do_not_publish(self):
        rev = self.record()
        self.glyphs.append(copy.deepcopy(self.glyphs[0]))
        with self.assertRaises(ValueError):
            self.record()
        with self.assertRaises(ValueError):
            self.record(' ')
        self.assertEqual(rev, self.store.glyph_versions('H')[0][0])

    def test_protect_existing_repo(self):
        self.store.repo.mkdir(parents=True)
        with self.assertRaises(ValueError):
            Versions(self.source)

    def legacy_repo(self):
        first = self.record()
        self.store.legacy.parent.mkdir()
        self.store.marker.rename(self.store.repo / Versions.LEGACY_MARKER)
        self.store.repo.rename(self.store.legacy)
        self.store = Versions(self.source)
        return first

    def test_migrate_only_changed_font(self):
        first = self.legacy_repo()
        other = self.store.root / 'other.vfc.git'
        other.mkdir()
        self.assertEqual(first, self.store.timeline()[0][0])
        self.assertIsNone(self.record())
        self.assertTrue(self.store.legacy.is_dir())
        self.glyphs[0]['layers'][0]['advanceWidth'] = 704
        second = self.record()
        self.assertEqual(self.source.parent / '.versions', self.store.root)
        self.assertTrue(other.is_dir())
        self.assertFalse(self.store.legacy.exists())
        self.assertTrue(self.store.marker.is_file())
        self.assertEqual([second, first], [r[0] for r in Versions(self.source).timeline()])
        self.assertEqual(first, self.store.git('rev-parse', 'main^').decode().strip())
        self.assertEqual(b'original', self.source.read_bytes())
        self.store.git('fsck', '--strict')

    def test_duplicate_repo_blocks_migration(self):
        self.legacy_repo()
        self.store.destination.mkdir()
        with self.assertRaises(ValueError):
            self.record()
        self.assertTrue(self.store.legacy.is_dir())
        self.assertEqual([], list(self.store.destination.iterdir()))

    def test_failed_import_returns_legacy_repo(self):
        first = self.legacy_repo()
        git = self.store.git
        def failing_git(*args, **kwargs):
            if args[0] == 'fast-import':
                raise RuntimeError('import failed')
            return git(*args, **kwargs)
        self.glyphs[0]['unicode'] = 123
        with patch.object(self.store, 'git', failing_git), self.assertRaises(RuntimeError):
            self.record()
        self.assertTrue(self.store.legacy.is_dir())
        self.assertFalse(self.store.destination.exists())
        self.assertEqual(first, self.store.timeline()[0][0])

    def test_delete_and_readd(self):
        first = self.record()
        glyph = self.glyphs.pop()
        self.record()
        self.glyphs.append(glyph)
        last = self.record()
        self.assertEqual([last, first], [v[0] for v in self.store.glyph_versions(glyph['name'])])
