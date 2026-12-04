# CaptionBridge
Local desktop video annotation editor (v0.1.0 development candidate).
## Install
Install FFmpeg and FFprobe (macOS: brew install ffmpeg; Ubuntu: sudo apt install ffmpeg).
Use Python 3.11 or 3.12.
```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Windows: activate with .venv\Scripts\activate.
Open video, seek, mark start/end, enter text, add overlay, save project, render MP4. Select a table row to seek/edit; use Update to save changes. Projects store absolute source and font paths.
CLI: python render.py --project project.captionbridge.json --output finished.mp4
Rendering requires FFmpeg overlay, libx264 and AAC. Text is rasterized by Qt; drawtext is not required. Original files are never overwritten. Rendering uses a new MP4 and refuses existing destinations.
Initial limitations: playback relies on Qt codecs; frame jumps use nominal FPS (not exact for variable-rate media); preview uses shared Qt typography (scaled preview may differ slightly). Use a real local font file. HDR, rotated and non-square-pixel sources need further acceptance testing.

## Graphical annotations
Select Arrow, Box, Ellipse, Line, Highlight or Blur from Annotation tool. Pause the video, mark start, drag on the preview to draw; drag blue endpoints to resize or drag inside to move. Set stroke, colour, fill, opacity and arrowhead, then Add overlay or Update selected. The Edit menu includes object duplication, copy/paste, ordering and grouping timing. Blur preview uses approximate pixelation; final output uses FFmpeg boxblur. Do not rely on blur to redact sensitive data without inspecting the finished output. Text-only JSON projects remain readable.
