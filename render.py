import argparse
import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtGui import QGuiApplication
from captionbridge.project import Project
from captionbridge.engine import render

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    app=QGuiApplication([])
    print(render(Project.load(args.project), args.output, progress=lambda p: print(f"{p}%")))
