import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from captionbridge.gui import Window
from captionbridge.project import Project, Overlay

class TimingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = Window()
        self.window.project = Project("unused.mp4", 60000, 320, 240, 25)

    def tearDown(self):
        self.window.close()

    def test_start_edit_defaults_to_five_seconds(self):
        self.window.start.setValue(45886)
        self.assertEqual(self.window.end.value(), 50886)
        self.window.end.setValue(53000)
        self.assertEqual(self.window.end.value(), 53000)

    def test_mark_start_resets_even_if_same_position(self):
        with patch.object(self.window.player, "position", return_value=45886):
            self.window.mark_start()
            self.window.end.setValue(55000)
            self.window.mark_start()
        self.assertEqual(self.window.start.value(), 45886)
        self.assertEqual(self.window.end.value(), 50886)

    def test_clamps_to_video_end(self):
        self.window.start.setValue(58000)
        self.assertEqual(self.window.end.value(), 60000)

    def test_select_preserves_saved_duration(self):
        self.window.project.overlays.append(Overlay(10000, 22000, "Example", "font.ttf"))
        self.window.select(0, 0)
        self.assertEqual(self.window.start.value(), 10000)
        self.assertEqual(self.window.end.value(), 22000)
