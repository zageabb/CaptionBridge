from dataclasses import dataclass, asdict, field
from pathlib import Path
import json
import re
import subprocess

POSITIONS = {
    "Top left": ("20", "20"), "Top centre": ("(w-tw)/2", "20"),
    "Top right": ("w-tw-20", "20"), "Middle left": ("20", "(h-th)/2"),
    "Centre": ("(w-tw)/2", "(h-th)/2"), "Middle right": ("w-tw-20", "(h-th)/2"),
    "Bottom left": ("20", "h-th-20"), "Bottom centre": ("(w-tw)/2", "h-th-20"),
    "Bottom right": ("w-tw-20", "h-th-20"),
}

KINDS = ("Text","Arrow","Box","Ellipse","Line","Highlight","Blur")

@dataclass
class Overlay:
    start_ms: int
    end_ms: int
    text: str
    font: str
    size: int = 48
    colour: str = "#FFFFFF"
    position: str = "Bottom centre"
    background: bool = True
    x: float = 0.5
    y: float = 0.5
    outline: int = 0
    kind: str = "Text"
    x2: float = 0.75
    y2: float = 0.75
    thickness: int = 5
    opacity: int = 100
    fill: bool = False
    arrowhead: int = 24
    locked: bool = False
    group: str = ""

    @property
    def label(self):
        return self.text if self.kind == "Text" else self.kind

    def validate(self, duration):
        if type(self.start_ms) is not int or type(self.end_ms) is not int or not 0 <= self.start_ms < self.end_ms <= duration:
            raise ValueError("Invalid overlay time range")
        if self.kind not in KINDS or not all(type(v) in (int,float) and 0 <= v <= 1 for v in (self.x,self.y,self.x2,self.y2)):
            raise ValueError("Invalid annotation geometry")
        if not all(type(v) is int and a <= v <= b for v,a,b in [(self.thickness,1,100),(self.opacity,1,100),(self.arrowhead,4,200)]) or type(self.fill) is not bool or type(self.locked) is not bool or not isinstance(self.group,str):
            raise ValueError("Invalid annotation properties")
        if not re.fullmatch(r"#[0-9a-fA-F]{6}",self.colour):
            raise ValueError("Invalid colour")
        if self.kind != "Text":
            if self.kind in ("Box","Ellipse","Highlight","Blur") and (self.x == self.x2 or self.y == self.y2):
                raise ValueError("Draw a nonempty region")
            if self.kind in ("Arrow","Line") and (self.x,self.y)==(self.x2,self.y2):
                raise ValueError("Draw a nonempty line")
            return
        if not isinstance(self.text, str) or not self.text.strip() or "\x00" in self.text:
            raise ValueError("Enter overlay text")
        if type(self.size) is not int or not 8 <= self.size <= 300:
            raise ValueError("Invalid font size")
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", self.colour) or self.position not in (*POSITIONS,"Custom"):
            raise ValueError("Invalid style")
        if not all(type(v) in (int,float) and 0 <= v <= 1 for v in (self.x,self.y)) or type(self.outline) is not int or not 0 <= self.outline <= 10:
            raise ValueError("Invalid custom position or outline")
        if type(self.background) is not bool or not Path(self.font).is_file():
            raise ValueError("Select an existing font file")

@dataclass
class Project:
    source: str
    duration_ms: int
    width: int
    height: int
    fps: float
    overlays: list[Overlay] = field(default_factory=list)
    schema_version: int = 1

    def validate(self):
        if self.schema_version != 1 or self.duration_ms <= 0 or self.width <= 0 or self.height <= 0 or not 0 < self.fps <= 1000:
            raise ValueError("Unsupported project metadata")
        if not Path(self.source).is_file():
            raise ValueError("Source video missing")
        for overlay in self.overlays:
            overlay.validate(self.duration_ms)

    def save(self, path):
        self.validate()
        path = Path(path)
        if path.resolve() == Path(self.source).resolve() or path.suffix.lower() != ".json":
            raise ValueError("Use a separate JSON project file")
        import tempfile, os
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
            temp = Path(f.name)
            try:
                json.dump(asdict(self), f, indent=2, ensure_ascii=False)
            except BaseException:
                temp.unlink(missing_ok=True)
                raise
        try:
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        data["overlays"] = [Overlay(**x) for x in data["overlays"]]
        project = cls(**data)
        project.validate()
        return project

def probe(path):
    from fractions import Fraction
    source = str(Path(path).resolve())
    info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", source], timeout=30))
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    duration = int(float(info["format"]["duration"]) * 1000)
    project = Project(source, duration, video["width"], video["height"], float(Fraction(video["avg_frame_rate"])))
    project.validate()
    return project
