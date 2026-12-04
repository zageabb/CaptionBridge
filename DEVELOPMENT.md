# Development
Desktop PySide6 app, JSON project, FFprobe metadata, FFmpeg rendering. No server/database/UDA deployment required.
Run python -m unittest discover -s tests -v. CI installs FFmpeg and Qt dependencies, runs headless tests. ForgeBridge fallback: use a trusted Python 3.12 environment with FFmpeg, install requirements and run the same command; record exact commit and results.
Acceptance: open real video, play with audio, seek, mark range, add/update/delete overlays, save/reopen project, render, inspect text timing and source unchanged. Test on Intel macOS and Windows before release.
Backlog: timestamp-exact PyAV stepping, draggable multitrack timeline, font picker, text outline, autosave/recovery, undo, advanced render settings, themes and packaging. Initial preview is approximate; not production-ready.

UI enhancement candidate: test font chooser starts in the selected font's directory or system default; timestamp inputs; draft preview; drag text and timeline; undo/redo; recovery; render settings. Exact frame stepping, cross-platform font coverage and visual matching still require work. Autosave captures committed overlay changes, not unsaved editor text.

Annotation acceptance: draw each type, resize using two endpoint handles, move, lock, set timing, save/reload, group, reorder and render. Check overlap ordering and blur region on real media. Blur preview is approximate. Rotation/HDR and very small blur regions need further acceptance.
