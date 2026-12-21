# Research: Live view (013)

## R1 - Where the live state comes from
**Decision:** from the running simulation, not from rows. `LiveElevator(SimElevator)` reports a
snapshot after every event it handles and every assignment: phase, floor, trip start, origin and
target, and the waiting and riding counts. `LiveTimeline` answers the replay's queries
(`elevator_position`, `door_state`, `waiting_at`, `onboard`, `delivered_by`, `average_wait_by`,
`passengers`, `duration`, `config`) from the latest snapshot at or before `t`. Moving cars use the
same motion model as the simulator: `position_at(trip_from, target, t - trip_start)`.
**Why:** the replay rebuilds a trip from the stop that follows it, which is still in the future
during a live run, so a car would jump.
**Alternatives:** draw with a delay behind the simulation (still needs the next stop), or a new
drawing code (duplicates the replay).

## R2 - Pacing without changing results
**Decision:** a `_before_event(event)` hook in `Simulation.run`, a no-op by default. The live
simulation waits there until the live clock reaches the event's time. The clock is held while the
link waits for the board, and while the user pauses. The event order and the times do not change,
so the files are identical (FR-002, tested byte for byte).
**Alternatives:** a real-time event loop (a second simulator).

## R3 - Threads
**Decision:** pygame in the main thread (required on macOS), the simulation in a worker thread.
The feed is append-only lists, so the window reads without locks under the GIL. Closing the
window sets a stop flag that the pacing hook checks, and the link is closed.

## R4 - The clock
**Decision:** `LiveClock(speed)`: `now()` = held time, or base + (wall - wall_base) × speed.
`hold()` and `release()` freeze and restart it without a jump; speed changes keep `now()`
continuous. It can never pass the time the simulation reached plus one frame: the window draws
`min(clock, reached + frame)` where `reached` is the time of the last event handled, or the next
event's time while waiting for it.

## R5 - Decisions
**Decision:** `LiveSimulation._on_request` records each decision around the normal request
handling: the request id, src, dst, the chosen elevator, and the response time (the link's own
`latencies_ms` entry, or the wall time when there was no answer). A failure keeps the simulator's
own reason, captured in `_fail`, so the panel shows the same text as `errors.log`. No wrapper
around the link is needed, so `last_error`, `latencies_ms` and `close` stay the link's own.

## R6 - Counting riders like the rows
**Decision:** a passenger rides from the PICKUP row (doors open) to the DROPOFF row, as in the
replay, so a snapshot counts the passengers still boarding as riding and those still leaving as
gone. A stop with no rows (nobody could board) is visible live, though the replay cannot see it.
