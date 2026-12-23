"""Exercise the outline math without loading FontLab or Qt."""
import json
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
    def test_manual_seed_changes_only_one_group_even_with_both_locks_on(self):
        dialog = object.__new__(lettering.LetteringDialog)
        dialog.seeds = (7, 7)
        dialog.serial = 7
        dialog.schedule = Mock()
        dialog.settings = lambda: lettering.Settings(seeds=dialog.seeds)
        dialog.locks_state = lambda: (True, True)
        dialog.vary(0)
        self.assertEqual(dialog.seeds, (8, 7))
        dialog.vary(1)
        self.assertEqual(dialog.seeds, (8, 9))
        self.assertEqual(dialog.schedule.call_count, 2)
        dialog.locks_state = lambda: (True, False)
        self.assertEqual([dialog.next_variant().seeds for _ in range(6)],
                         [(8, i) for i in range(10, 16)])
        dialog.locks_state = lambda: (False, True)
        self.assertEqual(dialog.next_variant().seeds, (16, 9))
        self.assertEqual(dialog.seeds, (8, 9))

    def test_manual_buttons_ignore_locks_but_respect_effects_and_generation(self):
        dialog = object.__new__(lettering.LetteringDialog)
        dialog.letter, dialog.preview = object(), None
        dialog.seed_buttons = [Mock(), Mock()]
        dialog.seed_labels = [Mock(), Mock()]
        dialog.seeds, dialog.cards = (7, 7), []
        dialog.count, dialog.strip = Mock(), Mock()
        dialog.strip.currentColumn.return_value = -1
        dialog.batch_button, dialog.add_button = Mock(), Mock()
        dialog.remove_button, dialog.apply_button = Mock(), Mock()
        dialog.locks_state = lambda: (True, True)
        for enabled, remaining, expected in [
                ((True, True), 0, (True, True)),
                ((False, True), 0, (False, True)),
                ((True, True), 6, (False, False))]:
            dialog.settings = Mock(return_value=lettering.Settings(enabled=enabled))
            dialog.remaining = remaining
            dialog.update_buttons()
            for button, active in zip(dialog.seed_buttons, expected):
                button.setEnabled.assert_called_with(active)
            dialog.batch_button.setEnabled.assert_called_with(False)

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
        dialog.font_ref = 1
        dialog.letter = SimpleNamespace(signature=[1, 2, 3])
        dialog.load = Mock()
        signature = Mock(return_value=[1, 2, 3])
        with patch.dict(dialog.sync_source.__globals__, current=lambda: (),
                        inspect_layer=signature, active_package=lambda: SimpleNamespace(id=1)):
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
        self.assertEqual(lettering.Preferences.decode(state.to_lib()), state)

    def test_invalid_preferences_use_defaults(self):
        invalid = lettering.Preferences(effect=lettering.Settings(enabled=(1, False)))
        for text in (None, '', '{}', 'null', 'malformed', invalid.to_lib(),
                     lettering.Preferences(serial=-1).to_lib()):
            self.assertEqual(lettering.Preferences.decode(text), lettering.Preferences())

    def test_vfj_integral_numbers_become_ints(self):
        data = lettering.Preferences().to_lib()
        data['effect']['values'] = [-56.0, 75.0, 72.0, 44.0, 40.0, 57.0, 55.0, 48.0]
        data['effect']['seeds'] = [7.0, 8.0]
        data['serial'] = 8.0
        state = lettering.Preferences.decode(data)
        self.assertEqual(state.effect.values[0], -56)
        self.assertTrue(all(type(v) is int for v in state.effect.values + state.effect.seeds))
        self.assertIs(type(state.serial), int)
        data['effect']['values'][0] = -56.5
        self.assertEqual(lettering.Preferences.decode(data), lettering.Preferences())

    def test_renamed_font_uses_embedded_values_without_local_preferences(self):
        state = lettering.Preferences(nodes=True, serial=15)
        package = SimpleNamespace(packageLib={'com.Minwoo.JitterGlyphs': {'focus': 5}},
                                  changed=Mock(), path='before.vfc')
        lettering.write_preferences(package, state)
        package.changed.assert_called_once_with()
        self.assertEqual(package.packageLib['com.Minwoo.JitterGlyphs'], {'focus': 5})
        copy = SimpleNamespace(packageLib=json.loads(json.dumps(package.packageLib)),
                               path=str(Path.cwd() / 'moved.vfj'))
        self.assertEqual(lettering.read_preferences(copy), state)

    def test_legacy_is_read_only_and_never_overrides_an_embedded_preset(self):
        path = str(Path.cwd() / 'Sample.vfj')
        package = SimpleNamespace(packageLib={}, path=path)
        state = lettering.Preferences(overlay=True)
        store = Mock()
        store.value.return_value = json.dumps(state.to_lib())
        core = SimpleNamespace(QSettings=lambda: store)
        with patch.dict(lettering.read_preferences.__globals__, QtCore=core):
            self.assertEqual(lettering.read_preferences(package), state)
            self.assertEqual(package.packageLib, {})
            package.packageLib[lettering.LIB_KEY] = lettering.Preferences().to_lib()
            self.assertEqual(lettering.read_preferences(package), lettering.Preferences())
        store.value.assert_called_once_with(lettering.legacy_font_key(path), '')
        store.setValue.assert_not_called()

    def test_input_writes_immediately_and_only_to_the_bound_font(self):
        dialog = object.__new__(lettering.LetteringDialog)
        package = SimpleNamespace(id=4, packageLib={}, changed=Mock())
        dialog.font_ref = package.id
        dialog.saved_state = lettering.Preferences()
        dialog.preferences = Mock(return_value=lettering.Preferences(mask=True))
        with patch.dict(dialog.save_preferences.__globals__, active_package=lambda: package):
            dialog.restoring = True
            dialog.save_preferences()
            self.assertEqual(package.packageLib, {})
            dialog.restoring = False
            dialog.save_preferences()
            self.assertEqual(lettering.read_preferences(package), dialog.preferences())
            dialog.save_preferences()
            dialog.save_preferences(on_apply=True)
            package.id = 5
            dialog.preferences.return_value = lettering.Preferences(nodes=True)
            dialog.save_preferences()
        package.changed.assert_called_once_with()

    def test_font_switch_restores_without_writing(self):
        dialog = object.__new__(lettering.LetteringDialog)
        dialog.font_ref = 1
        dialog.restore = Mock()
        dialog.show_nodes, dialog.overlay, dialog.save_mask = Mock(), Mock(), Mock()
        state = lettering.Preferences(mask=True, locks=(False, True))
        package = SimpleNamespace(id=2, packageLib={lettering.LIB_KEY: state.to_lib()})
        dialog.switch_font(package)
        dialog.restore.assert_called_once_with(state.effect, state.locks)
        dialog.save_mask.setChecked.assert_called_once_with(True)
        self.assertEqual(dialog.font_ref, 2)
        self.assertEqual(dialog.saved_state, state)
