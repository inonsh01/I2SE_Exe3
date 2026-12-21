# Implementation Plan: Live view of a run against the ESP32

**Branch**: `013-live-gui` | **Spec**: [spec.md](spec.md) | **Research**: [research.md](research.md)

## Summary
A `live` command runs the normal simulator in a worker thread, paced by a live clock, against any
algorithm address (normally the ESP32). The window draws the building with the replay's
`BuildingView` from a `LiveTimeline` fed by the running simulation, plus an ESP panel with every
decision and its response time.

## Technical Context
Python 3.12+, pygame-ce (already a dependency of `replay`), no new packages. PC only. The
contract, the protocol, the firmware, `simulate` and `replay` keep their behaviour; the simulator
gets one no-op hook (`_before_event`).

## Constitution Check
- Contract unchanged: yes. Shared core unchanged: yes.
- Test-first: the clock, the feed, the timeline, the timed link and the paced simulation are
  plain Python and unit-tested; the window loop is checked by hand like `replay`.
- Same results: the live run's files are compared byte for byte with `simulate`.

## Structure
```
src/simulator/simulation.py   + _before_event(event) hook (no-op)
src/live/
  clock.py       LiveClock: speed, pause, hold while waiting for the board
  feed.py        LiveFeed: snapshots, rows, decisions (append-only)
  simulation.py  LiveElevator, TimedLink, LiveSimulation (paced, reports to the feed)
  timeline.py    LiveTimeline: the replay's queries from the feed
  panel.py       the ESP panel (pygame)
  app.py         window loop: building + panel + bar; keys
  cli.py         the `live` command
tests/unit/live/  clock, feed/timeline, timed link, paced run identical to simulate, panel smoke
```
