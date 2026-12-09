# Quickstart: GUI Replay

Prerequisites: `pip install -e ".[dev]"` (installs pygame-ce), and a run from features 003–005
(see the 006 quickstart: `smart.csv`, `nearest.csv`).

1. `replay --config contracts/example.config.json --output smart.csv`. A window opens. Press Space
   and watch the cars move. Check the keys from contracts/cli.md.
2. `replay --config contracts/example.config.json --output smart.csv --compare nearest.csv`. Two
   buildings play on one clock.
3. `replay --config contracts/example.config.json --output smart.csv --compare nearest.csv --screenshot frame.png --at 300`. A PNG is written with no window.
4. The contract example: replay the golden run and check that E1 leaves floor 0 at 8.8 s and
   arrives at floor 7 at 20.217 s. Seek with ←/→ and watch the panel.
5. `pytest tests/unit/gui` runs the timeline, controller and headless frame tests.

## Recorded results (2026-12-09, macOS, pygame-ce 2.5.8)

- Scenario 1: a real window was opened from a script that closed it after 2.5 s. It drew 149
  frames (about 60 fps) for the 10-minute `up_peak` run. Key handling was tested with the loop
  driven headless.
- Scenarios 2 and 3: `--compare` and `--screenshot --at 300` wrote `docs/media/replay-compare.png`
  (shown in the README). Both buildings share one clock.
- Scenario 4: the golden run's positions are unit-tested. E1 leaves floor 0 at 8.8 s and is at
  floor 7 at 20.217 s.
- Scenario 5: 25 GUI tests pass. One hour of `up_peak`: queries under 0.001 ms each, and about
  1,000 frames per second headless with two runs.
- Not yet done: interactive use by a person (keys and seeking by hand). The user's explainer video
  should show it.
