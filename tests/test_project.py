import tempfile
import unittest
from pathlib import Path
from captionbridge.project import Project, Overlay
from captionbridge.engine import render

class ProjectTests(unittest.TestCase):
    def test_roundtrip_and_validation(self):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d)/"source.mp4"
            source.write_bytes(b"original")
            font = Path(d)/"font.ttf"
            font.touch()
            project = Project(str(source),1000,320,240,25,[Overlay(0,500,"£: 100% 'quote'",str(font))])
            path = Path(d)/"project.json"
            project.save(path)
            self.assertEqual(Project.load(path),project)
            with self.assertRaises(ValueError):
                render(project,source)
            project.overlays[0].end_ms = 1001
            with self.assertRaises(ValueError):
                project.save(path)
            self.assertEqual(source.read_bytes(),b"original")

    def test_existing_output_refused(self):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d)/"source.mp4"
            target = Path(d)/"target.mp4"
            source.touch()
            target.write_bytes(b"keep")
            with self.assertRaises(ValueError):
                render(Project(str(source),1000,320,240,25),target)
            self.assertEqual(target.read_bytes(),b"keep")
