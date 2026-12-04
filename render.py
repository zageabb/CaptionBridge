import argparse
from captionbridge.project import Project
from captionbridge.engine import render

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(render(Project.load(args.project), args.output, progress=lambda p: print(f"{p}%")))
