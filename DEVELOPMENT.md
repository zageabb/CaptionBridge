# Development
Desktop PySide6 app, JSON project, FFprobe metadata, FFmpeg rendering. No server/database/UDA deployment required.
Run python -m unittest discover -s tests -v. CI installs FFmpeg and Qt dependencies, runs headless tests. ForgeBridge fallback: use a trusted Python 3.12 environment with FFmpeg, install requirements and run the same command; record exact commit and results.
Acceptance: open real video, play with audio, seek, mark range, add/update/delete overlays, save/reopen project, render, inspect text timing and source unchanged. Test on Intel macOS and Windows before release.
Backlog: timestamp-exact PyAV stepping, draggable multitrack timeline, font picker, text outline, autosave/recovery, undo, advanced render settings, themes and packaging. Initial preview is approximate; not production-ready.
