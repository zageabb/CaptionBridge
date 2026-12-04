import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import unittest
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
import tempfile
import subprocess
import shutil
from pathlib import Path
from captionbridge.project import probe, Overlay
from captionbridge.engine import render

@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_real_render(self):
        font = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
        if not font.exists():
            self.skipTest("Test font unavailable")
        with tempfile.TemporaryDirectory() as d:
            source = Path(d)/"source.mp4"
            target = Path(d)/"rendered.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=black:s=320x240:r=25:d=2","-c:v","libx264",str(source)],check=True)
            original = source.read_bytes()
            project = probe(source)
            project.overlays.append(Overlay(500,1500,"£ 100%: 'text'\nSecond line",str(font),24))
            # Reject any attempt to invoke the missing FFmpeg text filter.
            real_popen=subprocess.Popen
            def without_drawtext(args,*a,**kw):
                if any("drawtext=" in str(x) for x in args):
                    raise AssertionError("drawtext must not be required")
                return real_popen(args,*a,**kw)
            with patch("captionbridge.engine.subprocess.Popen",side_effect=without_drawtext):
                render(project,target)
            self.assertEqual(source.read_bytes(),original)
            self.assertGreater(target.stat().st_size,0)
            def frame(seconds):
                return subprocess.check_output(["ffmpeg","-v","error","-ss",str(seconds),"-i",str(target),"-frames:v","1","-f","rawvideo","-pix_fmt","gray","-"])
            self.assertLess(max(frame(0.2)),30)
            self.assertGreater(max(frame(1)),100)
            self.assertLess(max(frame(1.8)),30)
