# Tasks: GUI Replay

**Input**: Design documents from `specs/007-gui/`

**Tests**: TDD (constitution V). Test tasks come first and must fail first.

## Phase 1: Setup

- [X] T001 Add pygame-ce to `dependencies` and the console script `replay = "gui.cli:main"` in pyproject.toml; create `src/gui/` modules; reinstall; check that `import pygame` works headless

## Phase 2: Foundational

- [X] T002 Write tests for `FileEventSource` (rows and config through contract_io, invalid files raise) in tests/unit/gui/test_gui_timeline.py with fixtures in tests/unit/gui/gui_fixtures.py
- [X] T003 Implement `EventSource`, `FileEventSource` in src/gui/source.py

## Phase 3: User Story 1 - Watch a run (P1) 🎯 MVP

- [X] T004 [US1] Write timeline tests: golden positions and door states (data-model.md `Stop`, `Trip`, `ElevatorTrack`), initial floor, same-floor groups merged, clamp (D22), waiting with a retry chain, onboard, delivered and average wait, empty run, duration, and every stop of a real simulator run reached at its arrival time, in tests/unit/gui/test_gui_timeline.py
- [X] T005 [US1] Implement `ReplayTimeline` in src/gui/timeline.py (research R1, R2)
- [X] T006 [US1] Write headless frame tests (one run: size, not blank, car color at the expected height) in tests/unit/gui/test_gui_view.py, then implement `BuildingView` and `render_frame` in src/gui/view.py (research R4)

## Phase 4: User Story 2 - Control playback (P2)

- [X] T007 [US2] Write `ReplayController` tests (tick with speed, pause, clamp, auto-pause at end, speed steps, jumps, restart, progress-bar seek mapping) in tests/unit/gui/test_gui_controller.py
- [X] T008 [US2] Implement src/gui/controller.py, and the key and mouse handling in src/gui/app.py

## Phase 5: User Story 3 - Compare (P3)

- [X] T009 [US3] Write comparison frame tests (two buildings, shared clock, shorter run at its final state) in tests/unit/gui/test_gui_view.py, then support two runs in src/gui/view.py and src/gui/app.py

## Phase 6: User Story 4 - Command line (P4)

- [X] T010 [US4] Write CLI tests (`--screenshot` writes a PNG, `--at`, `--compare`, bad files and bad speed exit 2, `python -m gui --help`) in tests/unit/gui/test_replay_cli.py, then implement src/gui/cli.py and src/gui/__main__.py

## Phase 7: Polish

- [ ] T011 Performance test: timeline queries for one hour of `up_peak` under 1 ms, and frame rendering at 30+ fps headless, in tests/unit/gui/test_gui_view.py
- [ ] T012 [P] README: status 007, a replay section with screenshots made by `--screenshot` (docs/media/), keys
- [ ] T013 Run quickstart.md (headless parts by command, the window by hand where possible), record the results, run `scripts/test_all.sh`

## Dependencies

Setup → Foundational → US1 → US2 → US3 → US4 → Polish (US2–US4 share app.py, so they run in order).
