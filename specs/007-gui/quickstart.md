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
