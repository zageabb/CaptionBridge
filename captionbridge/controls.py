from pathlib import Path
import os
import re
from PySide6.QtWidgets import QSpinBox
from PySide6.QtGui import QValidator

def font_folders():
    home = Path.home()
    return [Path("/System/Library/Fonts/Supplemental"), Path("/Library/Fonts"), home/"Library/Fonts", Path("/usr/share/fonts/truetype/dejavu"), Path("/usr/share/fonts"), Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts", home/".local/share/fonts"]

def font_folder(current=""):
    if current and Path(current).is_file():
        return str(Path(current).parent)
    return str(next((p for p in font_folders() if p.is_dir()), Path.home()))

def default_font():
    for folder in font_folders():
        for name in ("Arial.ttf","arial.ttf","DejaVuSans.ttf"):
            candidate=folder/name
            if candidate.is_file():
                return str(candidate)
    return ""

def format_time(ms):
    seconds,millis=divmod(int(ms),1000)
    minutes,seconds=divmod(seconds,60)
    hours,minutes=divmod(minutes,60)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{millis:03}"

class TimeSpin(QSpinBox):
    def textFromValue(self,value):
        return format_time(value)
    def valueFromText(self,text):
        if text.isdigit():
            return int(text)
        if re.fullmatch(r"\d+:\d{2}:\d{2}\.\d{3}",text):
            h,m,s,ms=map(int,re.split(r"[:.]",text))
            return ((h*60+m)*60+s)*1000+ms
        return self.value()
    def validate(self,text,pos):
        state=QValidator.State.Acceptable if re.fullmatch(r"\d+|\d+:\d{2}:\d{2}\.\d{3}",text) else QValidator.State.Intermediate if re.fullmatch(r"[\d:.]*",text) else QValidator.State.Invalid
        return state,text,pos
