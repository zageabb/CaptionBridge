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
Rendering requires FFmpeg drawtext, libx264 and AAC. Original files are never overwritten. Rendering uses a new MP4 and refuses existing destinations.
Initial limitations: playback relies on Qt codecs; frame jumps use nominal FPS (not exact for variable-rate media); preview approximates FFmpeg typography. Use a real local font file. HDR, rotated and non-square-pixel sources need further acceptance testing.
