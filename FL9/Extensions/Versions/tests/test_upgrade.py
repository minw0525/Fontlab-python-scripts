from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from versions_upgrade import OLD_MODULE, OLD_TITLE, retired_files


class LauncherUpgradeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.launcher = self.folder / 'Versions.vfpy'
        self.payload = (ROOT / self.launcher.name).read_bytes()
        self.previous = (self.payload.replace(b'fl9_versions', OLD_MODULE.encode())
                         .replace(b'show_versions', b'show_history'))

    def test_renamed_launcher_after_editing_menu_title(self):
        cache = self.launcher.with_suffix('.vfpyc')
        cache.touch()
        for data in (self.previous.rstrip(), self.previous.replace(b'\n', b'\r\n'),
                     b'\xef\xbb\xbf' + self.previous, self.previous.replace(b'Versions', b'Versions ')):
            with self.subTest(header=data[:20]):
                self.launcher.write_bytes(data)
                self.assertEqual([cache], retired_files(self.launcher, self.payload, self.folder))

    def test_previous_release_is_independent_of_new_launcher_edits(self):
        self.launcher.write_bytes(self.previous)
        updated = self.payload + b'# Updated launcher\n'
        self.assertEqual([], retired_files(self.launcher, updated, self.folder))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            retired_files(self.launcher, self.previous, self.folder)

    def test_protect_custom_script(self):
        old = self.folder / (OLD_TITLE + '.vfpy')
        old.write_bytes(self.previous + b'print("custom")\n')
        self.assertEqual([], retired_files(self.launcher, self.payload, self.folder))
        self.launcher.write_bytes(old.read_bytes())
        with self.assertRaises(ValueError):
            retired_files(self.launcher, self.payload, self.folder)
