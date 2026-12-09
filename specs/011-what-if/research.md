# Research: What-If Experiments Beyond the Contract

## R1. Prefer restricted

- **Decision:** `SmartAllocator(prefer_restricted_s=0.0)`. When the value is > 0, after the
  capacity filter (A3), the candidates whose marginal cost is within `prefer_restricted_s` of the
  lowest are kept, and the one with the fewest served floors wins. Ties go to config order. A
  value of 0 keeps today's code path (A4), so the shared vectors stay valid.
- **Restricted** means the number of floors the elevator serves (`ElevatorSpec`), counted once
  from the config.
- **Rationale:** the marginal cost counts only passengers who exist now. The margin is a simple
  price for keeping the flexible elevator free for requests that only it can serve.
- **Prototype (10 seeds):** 2–4% better in up_peak and lunch at margins of 30–60 s, and 2% worse
  in down_peak. Inside the seed spread. This is why the default is off.

## R2. Where the what-if code lives

- **Decision:** a separate package, `src/whatif/`. It subclasses `Simulation`, `SimElevator` and
  `SmartAllocator`, with no change to their behaviour. It runs only in-process, from the
  experiments.
- **Rationale:** the contract has no messages for these ideas, and it must not change. Keeping
  them out of every contract path makes it impossible to confuse a what-if result with a
  contract run.

## R3. Parking

- **Decision:** after `DoorsClosed` with an empty queue (idle), the simulation asks the policy for
  a target. The policy is "the lobby, if this elevator serves it and no other elevator is at the
  lobby with no stops, or heading there". `park_to(floor)` starts a normal motion with no queue
  stop. An arrival with an empty queue means waiting there with doors closed, with no door cycle.
  An assignment on the way works like any moving assignment: the stop is inserted from the first
  stoppable floor, and the trip is retargeted.
- **Rationale:** it reuses the existing motion and retarget code. The algorithm sees the moving
  floor in every `ElevatorState`.

## R4. Removing a trip's stops

- **Decision:** `without_trip(queue, src, dst, others, on_board_dsts)`. It tries to remove the
  src stop occurrence that serves the trip and a later dst occurrence. It removes both, one or
  neither, and picks the largest removal after which every other waiting trip is still served
  (`LookQueue.serves`) and every on-board destination is still in the queue. The queue head is
  never removed.
- **Rationale:** a floor can be shared by several passengers, and LOOK order means one floor can
  appear on two passes. The check is O(n²·m) for tens of stops, which is cheap.

## R5. Reassignment decision

- **Decision:** `ReassigningSmart.reconsider(rid, now)`:
  - The current cost is the elevator's total cost with the passenger minus its total cost without
    (the model copy with the passenger removed and `without_trip` applied).
  - The alternatives are the marginal costs on the other serving elevators (`with_request`),
    skipping those predicted full when capacity checking is on.
  - The passenger is moved if the best alternative plus a margin of 5 s is below the current
    cost. The allocator updates both of its models in the same way as the simulator does.
- **Reconsidered per request:** the 10 longest-waiting passengers that can be moved. This keeps
  the cost bounded in overload, where hundreds wait.
- **Rationale:** it uses the same cost (A1, A2) as the first decision, so a move is exactly "the
  first decision, made again with fresh knowledge".

## R6. Output and counters

- **Decision:** the what-if simulation buffers its rows and writes them at the end. Each `ASSIGN`
  row then names the final elevator, at its original time. So rules 2 (one `ASSIGN`) and 4 (one
  elevator) hold, and analysis counts waiting from the first assignment (D21). `WhatIfResult`
  adds `moves` and `parking_trips`.
