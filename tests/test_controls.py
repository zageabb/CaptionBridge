import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from captionbridge.controls import TimeSpin, format_time, font_folder
from captionbridge.gui import Window

class ControlsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def test_timestamp(self):
        field=TimeSpin()
        self.assertEqual(format_time(45886),"00:00:45.886")
        self.assertEqual(field.valueFromText("01:02:03.004"),3723004)
    def test_font_folder(self):
        with tempfile.TemporaryDirectory() as d:
            font=Path(d)/"font.ttf"
            font.touch()
            self.assertEqual(font_folder(str(font)),d)
            w=Window()
            w.font.setText(str(font))
            with patch("captionbridge.gui.QFileDialog.getOpenFileName",return_value=("", "")) as dialog:
                w.choose_font()
                self.assertEqual(dialog.call_args.args[2],d)
            w.close()
    def test_fallback(self):
        with patch("captionbridge.controls.font_folders",return_value=[]):
            self.assertEqual(font_folder(),str(Path.home()))
