"""Language persistence and UI-only workflows. No audio devices or real settings."""
from pathlib import Path
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'teknik'))
import UserEQ
from Locale import Language


class LanguageChecks(unittest.TestCase):
    def test_persistence_is_separate_from_audio(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'interface.json'
            audio = Path(temp) / 'settings-v4.json'
            document = {'schema': 5, 'current': UserEQ.defaults(), 'presets': {}}
            UserEQ.save(audio, document)
            before = audio.read_bytes()
            language = Language(path)
            language.set('en')
            self.assertEqual(Language(path).code, 'en')
            self.assertEqual(audio.read_bytes(), before)
            self.assertEqual(language.t('Start'), 'Start')
            self.assertEqual(language.t('Başlat'), 'Start')

    def test_failed_save_keeps_language(self):
        with tempfile.TemporaryDirectory() as temp:
            language = Language(Path(temp) / 'interface.json')
            with patch.object(UserEQ, 'atomic_json', side_effect=OSError('Read only')):
                with self.assertRaises(OSError):
                    language.set('en')
            self.assertEqual(language.code, 'en')
            with self.assertRaises(ValueError):
                language.set('tr')

    def test_invalid_preference_falls_back_to_english(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'interface.json'
            for raw in ['{', '{"language":"tr"}', '{"language":"xx"}', '{"language":[]}', '[]']:
                path.write_text(raw)
                self.assertEqual(Language(path).code, 'en')


class WindowChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication
        cls.qt = QApplication.instance() or QApplication(['ozix-interface-test'])

    def test_preview_settings_and_modes(self):
        from PySide6.QtWidgets import QScrollArea
        from QtApplication import Window

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'settings-v4.json'
            document = {'schema': 5, 'current': UserEQ.defaults(), 'presets': {
                'My EQ': dict(UserEQ.defaults(), gains_db=[2.0] * 10),
            }}
            UserEQ.save(path, document)
            window = Window(path, preview=True)
            window.show()
            self.qt.processEvents()
            try:
                self.assertEqual([window.tabs.tabText(i) for i in range(window.tabs.count())],
                                 ['AUDIO', 'EQ', 'CALIBRATION'])
                self.assertTrue(window.findChildren(QScrollArea))
                self.assertEqual(len(window.eq_sliders), 10)
                self.assertEqual(window.value(), UserEQ.defaults())

                user_index = next(i for i, entry in enumerate(window._preset_entries)
                                  if entry[1] == 'My EQ')
                window.preset_combo.setCurrentIndex(user_index)
                self.assertEqual(window.value()['gains_db'], [2.0] * 10)
                window.preset_combo.setCurrentIndex(0)
                self.assertEqual(window.value()['gains_db'], [0.0] * 10)
                self.assertEqual(UserEQ.load(path), document)

                window.mode_combo.setCurrentIndex(1)
                self.assertEqual(window.processing_mode, 'music')
                self.assertFalse(window.auto_switch.isEnabled())
                window.mode_combo.setCurrentIndex(0)
                self.assertEqual(window.processing_mode, 'classic')
                self.assertTrue(window.auto_switch.isEnabled())
                screenshots = os.environ.get('OZIX_SCREENSHOTS')
                if screenshots:
                    folder = Path(screenshots)
                    folder.mkdir(parents=True, exist_ok=True)
                    self.qt.processEvents()
                    self.assertTrue(window.grab().save(str(folder / 'settings-en.png')))
            finally:
                window.cleanup()
                window.deleteLater()
                self.qt.processEvents()

    def test_close_hides_when_tray_is_ready(self):
        from types import SimpleNamespace
        from PySide6.QtGui import QCloseEvent
        from QtApplication import Window

        with tempfile.TemporaryDirectory() as temp:
            window = Window(Path(temp) / 'settings.json', preview=True)
            window.show()
            self.qt.processEvents()
            try:
                window.tray = SimpleNamespace(ready=True, failed=False)
                event = QCloseEvent()
                window.closeEvent(event)
                self.assertFalse(event.isAccepted())
                self.assertFalse(window.isVisible())
            finally:
                window.tray = None
                window.cleanup()
                window.deleteLater()
                self.qt.processEvents()
