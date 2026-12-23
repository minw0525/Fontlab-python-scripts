"""Exercise the outline math without loading FontLab or Qt."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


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

    def test_straight_segments_and_simplified_fit(self):
        values = [v / 100 for v in lettering.DEFAULTS]
        points = self.loop.deform(values, 140, 7)
        lines = lettering.fit(points, lines_only=True)
        simple = lettering.fit(points, tolerance=5.5, lines_only=True)
        self.assertTrue(all(len(segment) == 2 for segment in lines))
        self.assertLess(len(simple), len(lines))
        self.assertEqual(lines[-1][-1], lines[0][0])

    def test_handle_display_counts_each_on_curve_node_once(self):
        contour = [(0j, 10j, 10+10j, 10), (10, 0j)]
        self.assertEqual(lettering.result_nodes([[contour]]),
                         [[(0j, True), (10j, False), (10+10j, False), (10, True)]])


class CandidateTests(unittest.TestCase):
    def test_each_lock_keeps_its_own_seed(self):
        original = lettering.Settings(seeds=(2, 3), collapse=True, simplify=True)
        for locks, seeds in [((False, False), (11, 11)), ((True, False), (2, 11)),
                             ((False, True), (11, 3)), ((True, True), (2, 3))]:
            with self.subTest(locks=locks):
                self.assertEqual(original.variant(locks, 11), original._replace(seeds=seeds))
        self.assertEqual(original.seeds, (2, 3))

    def test_six_variants_keep_hidden_values(self):
        saved = lettering.Settings(enabled=(False, True))
        batch = [saved.variant((False, False), i) for i in range(8, 14)]
        self.assertEqual(len(set(batch)), 6)
        for card in batch:
            self.assertEqual(card.controls()[:4], (0,) * 4)
            self.assertEqual(card.seeds[0], 7)
            self.assertEqual(card._replace(enabled=(True, True)).controls(), lettering.DEFAULTS)

    def test_nonrandom_effects_only_cannot_generate_duplicates(self):
        settings = lettering.Settings(values=(75, 20, 0, 0, 0, 40, 30, 60))
        self.assertFalse(any(settings.variable((False, False))))
        self.assertEqual(settings.variant((False, False), 91), settings)


class DialogTests(unittest.TestCase):
    def test_close_does_not_receive_clicked_flag(self):
        button = Mock()
        closed = []
        core = SimpleNamespace(Qt=SimpleNamespace(TabFocus=1))
        with patch.dict(lettering.LetteringDialog.button.__globals__, QtCore=core), \
                patch.object(qt.QtGui, 'QPushButton', return_value=button, create=True):
            lettering.LetteringDialog.button('닫기', lambda: closed.append(True))
        button.clicked.connect.call_args.args[0](False)
        self.assertEqual(closed, [True])

    def test_space_is_consumed_before_child_buttons(self):
        dialog = object.__new__(lettering.LetteringDialog)
        dialog.peeking = False
        dialog.paint_preview = Mock()
        target = Mock()
        core = SimpleNamespace(QEvent=SimpleNamespace(KeyPress=6, KeyRelease=7),
                               Qt=SimpleNamespace(Key_Space=32))
        event = Mock()
        event.key.return_value = 32
        with patch.dict(dialog.eventFilter.__globals__, QtCore=core):
            for kind, repeat, held in [(6, False, True), (7, True, True),
                                       (6, True, True), (7, False, False)]:
                event.type.return_value = kind
                event.isAutoRepeat.return_value = repeat
                self.assertTrue(dialog.eventFilter(target, event))
                self.assertEqual(dialog.peeking, held)
        self.assertEqual(dialog.paint_preview.call_count, 2)
        target.click.assert_not_called()

    def test_source_events_only_reload_a_changed_visible_preview(self):
        dialog = object.__new__(lettering.LetteringDialog)
        dialog.visible = True
        dialog.font_ref = (1, "font")
        dialog.letter = SimpleNamespace(signature=[1, 2, 3])
        dialog.load = Mock()
        signature = Mock(return_value=[1, 2, 3])
        with patch.dict(dialog.sync_source.__globals__, current=lambda: (),
                        inspect_layer=signature, font_identity=lambda: dialog.font_ref):
            dialog.sync_source()
            dialog.load.assert_not_called()
            signature.return_value = [1, 2, 4]
            dialog.sync_source()
            dialog.visible = False
            dialog.sync_source()
        dialog.load.assert_called_once_with()
        self.assertEqual(signature.call_count, 2)


class PreferenceTests(unittest.TestCase):
    def test_round_trip_keeps_disabled_group_and_seeds(self):
        state = lettering.Preferences(
            effect=lettering.Settings((-100, 1, 2, 3, 4, 5, 6, 100),
                                      (False, True), (51, 13), True, True),
            locks=(True, False), nodes=True, overlay=True, mask=True, serial=77)
        self.assertEqual(lettering.Preferences.decode(state.encode()), state)

    def test_invalid_preferences_use_defaults(self):
        invalid = lettering.Preferences(effect=lettering.Settings(enabled=(1, False)))
        for text in (None, '', '{}', 'null', 'malformed', invalid.encode(),
                     lettering.Preferences(serial=-1).encode()):
            self.assertEqual(lettering.Preferences.decode(text), lettering.Preferences())

    def test_file_identity_uses_the_full_path(self):
        a = Path.cwd() / 'A' / 'Sample.vfj'
        b = Path.cwd() / 'B' / 'Sample.vfj'
        self.assertNotEqual(lettering.font_key(a), lettering.font_key(b))
        self.assertEqual(lettering.font_key(a), lettering.font_key(a.parent / '..' / 'A' / a.name))
        self.assertIsNone(lettering.font_key('Untitled'))

    def test_switch_flushes_pending_edits_before_loading_next_font(self):
        dialog = object.__new__(lettering.LetteringDialog)
        dialog.font_ref = (1, 'first')
        dialog.preference_timer = Mock()
        dialog.saved_state = lettering.Preferences()
        edited = lettering.Preferences(nodes=True, serial=20)
        dialog.preferences = Mock(return_value=edited)
        dialog.restore = Mock()
        dialog.locks = (Mock(), Mock())
        dialog.show_nodes, dialog.overlay, dialog.save_mask = Mock(), Mock(), Mock()
        dialog.store = Mock()
        dialog.store.value.return_value = lettering.Preferences(mask=True).encode()
        dialog.store.status.return_value = 0
        core = SimpleNamespace(QSettings=SimpleNamespace(NoError=0))
        with patch.dict(dialog.switch_font.__globals__, QtCore=core):
            dialog.switch_font((2, 'second'))
        dialog.store.setValue.assert_called_once_with('first', edited.encode())
        dialog.store.sync.assert_called_once_with()
        dialog.store.value.assert_called_once_with('second', '')
        dialog.save_mask.setChecked.assert_called_once_with(True)
        self.assertEqual(dialog.font_ref, (2, 'second'))
