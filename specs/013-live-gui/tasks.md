# Tasks: Live view (013)

## Phase 1: Setup
- [X] T001 Spec, plan, research, tasks; `_before_event` hook in `src/simulator/simulation.py` (no behaviour change)

## Phase 2: US1 - live building (P1)
- [X] T002 [US1] Tests then `LiveClock` in `src/live/clock.py`
- [X] T003 [US1] Tests then `LiveFeed`, `LiveElevator`, `LiveSimulation` (paced) in `src/live/feed.py`, `src/live/simulation.py`; live files identical to `simulate`
- [X] T004 [US1] Tests then `LiveTimeline` in `src/live/timeline.py` (positions match the replay of the finished run)

## Phase 3: US2 - ESP panel (P1)
- [X] T005 [US2] Tests then decisions and failures recorded in `src/live/simulation.py` (research R5)
- [ ] T006 [US2] Panel in `src/live/panel.py` (smoke test renders), window in `src/live/app.py`

## Phase 4: Command and polish
- [ ] T007 `live` command in `src/live/cli.py`, console script in `pyproject.toml`, CLI tests
- [ ] T008 README section, D25, screenshot; `scripts/test_all.sh`
