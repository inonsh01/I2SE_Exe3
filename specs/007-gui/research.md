# Research: GUI Replay

Design decisions already made (D8, D15, D16, D21) are not repeated. New gap rules are in D22.

## R1 – Rebuilding stops and trips

- **Decision:** per elevator, take the `PICKUP`/`DROPOFF` rows (`ASSIGN` says nothing about
  position, D21) and group them by time. Consecutive groups at one floor merge into one stop.
  - `open = first group time`
  - `arrive = open − door_open_s`
  - `depart(previous stop) = arrive(next) − travel_time(|Δfloor|)`
  - The trip before the first stop starts at `initial_floor`.
- **Clamp (D22):** when `depart < previous stop's open` (impossible file), use `depart =
  previous open`, and compress the trip to fit (position = `from + (to − from) × progress`, with
  progress on the motion model's time scale).
- **Position at t:** find the segment with `bisect`. During a trip, use
  `MotionModel.position_at(from, to, t − depart)`; at a stop, use its floor. Every segment is
  precomputed, so a query is O(log n).
- **Door state:** opening during `[arrive, open)`, open during `[open, depart − door_close_s)`,
  closing during `[depart − door_close_s, depart)`, moving during trips, idle otherwise. The door
  fraction (0 = closed, 1 = open) is linear inside opening and closing.

## R2 – Passenger counts

- **Decision:** journeys come from `analysis.run.link` (D4 linking, the same as the analysis).
  - Waiting intervals are `[first ASSIGN, last PICKUP)`, or until the end if never picked up.
  - Riding intervals are `[PICKUP, DROPOFF)` per attempt, on its elevator.
  - Counts at `t` come from sorted start and end lists:
    `bisect_right(starts, t) − bisect_right(ends, t)`.
  - Delivered by `t` uses sorted `DROPOFF` times.
  - The average waiting so far is over passengers picked up by `t`, using a prefix sum ordered by
    pickup time.
- **Why:** O(log n) per query keeps 60 fps for an hour-long run (SC-002).

## R3 – Playback controller

- **Decision:** a pure class with no pygame.
  - State: `t`, `playing`, `speed` (from the list 0.5, 1, 2, 5, 10, 20, 50, 100; default 10) and
    `duration`.
  - `tick(real_dt)` advances `t` by `real_dt × speed` while playing, clamps it, and pauses at the
    end.
  - Also `play`, `pause`, `toggle`, `faster`, `slower`, `seek`, `jump(Δ)` and `restart`.
  - Key handling maps pygame key codes to these calls in the app layer, so the controller is
    tested without pygame.

## R4 – Drawing (pygame-ce)

- **Layout:**
  - a panel on top (run name, time, speed, delivered/total, waiting, average waiting);
  - a progress bar at the bottom (clickable);
  - floor labels on the left, then one shaft per elevator, with unserved floors shaded;
  - the car is a rectangle at its position, with the on-board count, and its doors drawn as two
    halves by the door fraction;
  - waiting passengers are shown as a count badge at each floor, left of the shafts.
  - *Updated after review with the user:* the final look is a cut-away building (sky, ground,
    basements, windows, roof and machine room, dark shafts with landing doors, people queueing in
    each lobby, sliding cabin doors, persons / max_persons, a floor-and-direction display per
    shaft). The geometry helpers and the tests are unchanged in kind.
- **Floor height:** `(height − panel − bar) / floors`, so 25+ floors fit.
- **Comparison:** the window is split into two halves, one `BuildingView` each, with one shared
  progress bar.
- **Colors:** neutral inks for chrome (as in the analysis charts). The car is slot-1 blue (slot-2
  orange in the second run), with white text on the car.
- **Headless:** with `SDL_VIDEODRIVER=dummy`, frames are drawn on an off-screen `Surface` and
  saved with `pygame.image.save`. This is used by `--screenshot` and the tests.

## R5 – Event source

- **Decision:** `EventSource` is an interface with `config()` and `rows()`. `FileEventSource(config_path,
  output_path)` reads and validates the files through `contract_io`. `LiveEventSource` is not
  written. The interface is where it will plug in (D15).

## R6 – Testing

- `ReplayTimeline`:
  - golden positions (E1 at 0 until 8.8 s, `position_at` at chosen times, at 7 at 20.217 s);
  - door states, counts with a retry chain, the clamp, the initial floor, an empty run;
  - a real simulator run where every stop in the file is reached at its arrival time.
- `ReplayController`: pure unit tests.
- Views: frames rendered headless, for one run and for a comparison. Tests check the size, that
  the frame is not blank, and that the car pixel color is at the expected position.
- CLI: `--screenshot` and exit codes. The interactive window is checked by hand (testing strategy
  §1).
