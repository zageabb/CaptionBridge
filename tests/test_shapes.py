import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import unittest,tempfile,subprocess,shutil
from pathlib import Path
from captionbridge.project import Project, Overlay, probe
from captionbridge.shapes import save_shape
from captionbridge.engine import render
from PySide6.QtGui import QImage

class ShapeTests(unittest.TestCase):
    def test_old_project_defaults_to_text(self):
        self.assertEqual(Overlay(0,1000,"hello","font").kind,"Text")
    def test_raster_and_geometry(self):
        with tempfile.TemporaryDirectory() as d:
            for kind in ("Arrow","Box","Ellipse","Line","Highlight"):
                o=Overlay(0,1000,"","",colour="#FF0000",kind=kind,x=.2,y=.2,x2=.8,y2=.8)
                o.validate(1000)
                path=Path(d)/(kind+".png")
                save_shape(o,320,240,path)
                image=QImage(str(path))
                self.assertFalse(image.isNull())
                self.assertEqual(image.pixelColor(0,0).alpha(),0)
                self.assertTrue(any(image.pixelColor(x,y).alpha()>0 for x in range(0,320,4) for y in range(0,240,4)))
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
    def test_shape_timing_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"source.mp4"; output=Path(d)/"output.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=black:s=320x240:r=25:d=2","-c:v","libx264",str(source)],check=True)
            original=source.read_bytes()
            project=probe(source)
            project.overlays=[Overlay(500,1500,"","",colour="#FFFFFF",kind="Box",x=.2,y=.2,x2=.8,y2=.8,fill=True)]
            path=Path(d)/"project.json"; project.save(path)
            self.assertEqual(Project.load(path),project)
            render(project,output)
            def frame(t):
                return subprocess.check_output(["ffmpeg","-v","error","-ss",str(t),"-i",str(output),"-frames:v","1","-f","rawvideo","-pix_fmt","gray","-"])
            self.assertLess(max(frame(.2)),30)
            self.assertGreater(max(frame(1)),100)
            self.assertLess(max(frame(1.8)),30)
            self.assertEqual(source.read_bytes(),original)
