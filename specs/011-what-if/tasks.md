# Tasks: What-If Experiments Beyond the Contract

## Phase 1: Setup
- [X] T001 Record D24 in `docs/design/decisions.md`; update allocation-method §7 to point to the what-if results

## Phase 2: US1 Prefer restricted (P1)
- [X] T002 [US1] Tests in `tests/unit/core/test_smart.py` (MicroPython style): off = unchanged, within margin → restricted, beyond margin → cheapest, full restricted skipped
- [X] T003 [US1] Implement `prefer_restricted_s` in `src/elevator_core/allocation.py` (research R1)

## Phase 3: US2 Parking (P2)
- [X] T004 [US2] Tests for `without_trip` in `tests/unit/whatif/test_whatif_queue.py`
- [X] T005 [US2] Implement `src/whatif/queue_ops.py` (R4)
- [X] T006 [US2] Tests for `WhatIfElevator` parking and arrival with no stops in `tests/unit/whatif/test_whatif_elevator.py`
- [X] T007 [US2] Implement `src/whatif/elevator.py` (park_to, arrival) and `src/whatif/simulation.py` with the parking policy (R3, R6)

## Phase 4: US3 Reassignment (P3)
- [ ] T008 [US3] Tests for `unassign`, `ReassigningSmart.reconsider` and a crafted move
- [ ] T009 [US3] Implement `unassign` and `src/whatif/allocator.py`; the reassignment pass in the simulation (R5)
- [ ] T010 [US3] Run tests in `tests/unit/whatif/test_whatif_run.py`: options off = identical output; each option and both pass the checker on random runs; moves and parking counted

## Phase 5: US4 Measure and conclude (P4)
- [ ] T011 [US4] Sections 5 and 6 in `scripts/experiments.py`; regenerate `docs/results/`
- [ ] T012 [US4] New section in `docs/conclusions.md`; README summary line

## Phase 6: Polish
- [ ] T013 Run `scripts/test_all.sh`; mark the tasks done
