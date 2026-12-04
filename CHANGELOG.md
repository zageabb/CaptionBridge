# Changelog
## Unreleased — 0.1.0 candidate
Initial local editor, timed text, JSON persistence, standalone rendering, tests and CI.

- Default overlay end to start plus five seconds, capped at video duration; retain manual end edits and saved ranges.

- Add readable timestamps, adjustable default duration, automatic font and font folder, draft preview, custom placement, outline, draggable timeline, resizable panels, colour picker, themes, menus, undo/redo, autosave and render options.

- Add timed graphical annotation types, mouse drawing and resizing, object ordering, grouping, copy/paste, lock and FFmpeg compositing.

- Fix rendering on FFmpeg builds without drawtext by using shared Qt text rasterization and timed PNG overlays.
