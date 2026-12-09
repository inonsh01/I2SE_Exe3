# Implementation Plan: GUI Replay

**Branch**: `007-gui` | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/007-gui/spec.md`

## Summary

A PC package, `src/gui/`, replays a finished run from `config.json` + `output.csv` (D15):

- `FileEventSource` supplies the rows behind an `EventSource` interface, so a live source can be
  added later.
- `ReplayTimeline` rebuilds every elevator's stops and trips from the motion model and answers
  position, door, waiting and on-board queries in O(log n) (research R1, R2).
- `ReplayController` handles playback (R3).
- pygame-ce views draw one or two buildings with a panel and a progress bar (R4).

The `replay` command opens a window, or saves a still frame with `--screenshot`.

## Technical Context

**Language/Version**: Python ≥ 3.11 (CI uses 3.12). PC only.

**Primary Dependencies**:
- pygame-ce (`import pygame`, D16): new in `dependencies`, imported only by `gui.view` and
  `gui.app`.
- `elevator_core.rules.MotionModel`.
- `analysis.run.link` (D4 journeys).
- `contract_io`.

**Storage**: reads contract files. Writes a PNG for `--screenshot`.

**Testing**: pytest. Timeline and controller unit tests, headless frame tests
(`SDL_VIDEODRIVER=dummy`), CLI tests. The interactive window is checked by hand.

**Target Platform**: PC (macOS/Linux, CI on Ubuntu, headless).

**Project Type**: Desktop app + library.

**Performance Goals**: 30+ fps for one hour of `up_peak`, and timeline queries under 1 ms
(SC-002).

**Constraints**: the timeline and controller do not import pygame, so they are tested without
it. The GUI reads only files (D15).

**Scale/Scope**: about 6 modules (about 600 lines) and about 4 test modules.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Status |
|---|---|---|
| I. Contract immutable | It only reads contract files. | ✅ |
| II. Any compliant algorithm runs | It reads `output.csv` only, so it replays any team's run. | ✅ |
| III. Simulator inputs contract-only | The simulator is not touched. | ✅ |
| IV. One allocation core | `elevator_core` is not changed. The GUI reuses `MotionModel`, the same physics as the simulator. | ✅ |
| V. Design before code, tests | Spec → plan → tasks. Timeline and playback are tested first (TDD). Drawing is tested headless and visually. | ✅ |

Re-check after design: no change. ✅

## Project Structure

```text
specs/007-gui/  spec, plan, research, data-model, quickstart, tasks, checklists/, contracts/
src/gui/
├── __init__.py      exports EventSource, FileEventSource, ReplayTimeline, ReplayController
├── source.py        EventSource, FileEventSource
├── timeline.py      Stop, Trip, ElevatorTrack, ReplayTimeline
├── controller.py    ReplayController, SPEEDS
├── view.py          BuildingView, render_frame (pygame)
├── app.py           window loop and key handling (pygame)
├── cli.py, __main__.py   replay
tests/unit/gui/
├── gui_fixtures.py
├── test_gui_timeline.py
├── test_gui_controller.py
├── test_gui_view.py        headless frames
└── test_replay_cli.py
```

**Structure Decision**: one `gui` package. Logic and drawing are kept apart, so most of the code is
tested without a screen.

## Complexity Tracking

No violations.
