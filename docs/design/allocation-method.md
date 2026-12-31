# Allocation Method – Smart Elevator Allocation System

Covers assignment item 2 (the optimization problem) and item 5 (the allocation method).
Decision IDs refer to [`decisions.md`](decisions.md).

---

## 1. The Optimization Problem

### Given
- **Floors** `F`: the building's floors (`building.floors`).
- **Elevators** `E`. Each elevator `e` has served floors `F_e ⊆ F`, capacity `cap_e` (`max_persons`),
  door times, top speed `v_e`, acceleration `a_e`, and a boarding-time distribution
  (`mean`, `std`, `min`).
- **Requests** arriving online. Request `r = (id_r, t_r, s_r, d_r)`: at time `t_r` a passenger at
  floor `s_r` asks to go to floor `d_r`. Requests are **not known in advance**: each is revealed only
  at `t_r`.

### Decision
For each request `r`, at time `t_r`, choose an elevator

```
a(r) ∈ E_r = { e ∈ E : s_r ∈ F_e and d_r ∈ F_e }
```

The decision is **immediate and final** (contract §10). This is the algorithm's only decision.
Everything else (stop order, motion, doors, boarding) follows fixed rules: LOOK stop ordering (D1),
the motion model (D8) and the stop sequence (D7).

### Resulting times
Given all assignments, the rules determine for each request:
- `P_r`: pickup time (doors fully open at `s_r`), and
- `D_r`: dropoff time (doors fully open at `d_r`).

If the elevator arrives full, the request is retried (`R5-2`, D4), and `P_r` / `D_r` come from the
successful attempt.

### Objective
Minimize the total passenger time:

```
minimize   Σ_r ( D_r − t_r )
```

with a fairness term so that no passenger waits excessively (R1). The algorithm optimizes the
combined per-passenger cost:

```
cost_r = ( D_r − t_r ) + ( P_r − t_r )² / W,     W = 1200
```

The first term is the total time (the contract's metric). The second term grows quadratically with
the waiting time `P_r − t_r`, so each extra second of waiting costs more the longer the passenger has
already waited (A2).

### Constraints
1. `a(r)` serves both `s_r` and `d_r` (contract §13 rule 8).
2. At most `cap_e` passengers on board at any time (D5).
3. Online: a decision at `t_r` may use only information available at `t_r`.
4. Irrevocable: an assignment is never changed.

### Why a heuristic
Even offline, with all requests known, this is a hard combinatorial scheduling problem. Online, the
future is unknown. We therefore use a **greedy insertion heuristic**: at each request, choose the
elevator that increases the total cost the least, given what is known now.

---

## 2. The Smart Algorithm

### 2.1 What the algorithm keeps

For each elevator, an `ElevatorModel` (the algorithm's prediction of that elevator):
- current floor, time, and stop queue (corrected by every `ElevatorState`, D9);
- the passengers assigned to it, each **waiting** (not picked up yet) or **on board**;
- its static spec and motion model (shared `rules`, so predictions use exactly the simulator's rules).

### 2.2 Predicting a timeline

Given a model, the algorithm walks its queue stop by stop and predicts when everything happens,
using the same rules as the simulator:

```
t ← model time, floor ← model floor, load ← passengers on board
for each stop in queue (LOOK order):
    t ← t + travel_time(|stop − floor|)              (D8)
    t ← t + door_open_s                              → doors fully open: record PICKUP/DROPOFF
    for each passenger leaving here:   t ← t + mean boarding time, load − 1      (D7)
    for each passenger boarding here:
        if load = cap: left behind, keeps waiting                                 (A3)
        else:          t ← t + mean boarding time, load + 1
    t ← t + door_close_s
    floor ← stop
for each passenger left behind:                                                   (A3)
    PICKUP  ← t + travel_time(|s_r − floor|) + door_open_s      (the trip back)
    DROPOFF ← PICKUP + mean boarding time + door_close_s + travel_time(|d_r − s_r|) + door_open_s
```

A full elevator is worth nothing to the passenger it leaves behind: they keep waiting, as if it had
not come. The trip back is an estimate of how long.

The algorithm uses the **mean** boarding time, because the actual draw is known only to the
simulator. The difference does not accumulate: every request is preceded by a fresh `ElevatorState`
for all elevators (D9).

### 2.3 Choosing an elevator

```
on_request(r):
    candidates ← elevators serving both s_r and d_r
    for each e in candidates:
        before    ← Σ cost of e's passengers on e's current timeline
        trial     ← copy of e's model with r inserted by LOOK          (D1)
        after     ← Σ cost of all passengers (including r) on trial's timeline
        marginal_e ← after − before                                      (A1)

    best ← candidate with the lowest marginal cost,
           costs within 0.01 are equal, ties go to config order          (A4)
    commit r to best's model
    return Response { request_id: id_r, elevator_id: best }
```

### 2.4 Keeping the model honest

- `on_config`: build one `ElevatorModel` per elevator in `building.elevators`.
- `on_state(state)`: replace the model's floor, queue and time with the reported values. If
  `persons` is present, use it to correct the on-board count.
- A passenger is moved from "waiting" to "on board" and removed after dropoff as the reported queue
  shows their stops being served.

### 2.5 Learning the demand (optional, D26)

```
shares ← share of each source floor among the last 5 minutes' requests
wait(models) ← Σ_floor shares[floor] × min over elevators serving floor of
                 (time to finish its queue + travel_time to floor)
marginal_e ← marginal_e + learn_weight × (wait(with r on e) − wait(now))
```

It prefers leaving an elevator able to reach the busy floors soon. `learn_weight` is 0 by default.

---

## 3. Worked Example

A new passenger at floor 5 wants floor 9.

| | New passenger | Passengers already assigned | Marginal cost |
|---|---|---|---|
| **E1**: empty, at floor 0 | waits 12 s, travels 8 s → 20 | none → +0 | **20** |
| **E2**: at floor 4 going up, 6 passengers to floor 15 | waits 2 s, travels 8 s → 10 | 2 extra stops delay each of 6 by 7 s → +42 | **52** |

(Quadratic waiting terms omitted for clarity.) A "best for the new passenger" rule would choose E2.
Marginal cost chooses **E1**, because E2 would cost the system 42 s to save the new passenger 10 s.

**Priority example (A2).** E1 would delay Dana (already waiting 10 minutes) by 8 s. E2 would delay
Moshe (waiting 5 s) by 10 s. Linear cost picks E1 (8 < 10). With the quadratic term,
E1 adds `(608² − 600²) / 1200 ≈ 8.1` and E2 adds `(15² − 5²) / 1200 ≈ 0.2`, so E2 is chosen
(10.2 < 16.1) and Dana is protected. Had Dana waited only 90 s, E1 would add just 1.3 and still be
chosen (9.3 < 10.2): the priority is weak on purpose (A2).

**Capacity example (A3).** Yossi waits at floor 5 for E1, which has one place left. Dana calls from
floor 3, on E1's way. On E1 she would take that place, and Yossi would wait until E1 comes back: his
cost rises from 21 to 53, so E1's marginal cost is 27 (Dana) + 32 (Yossi) = 60 after rounding. E2 has
room and costs 41, so Dana gets E2. If Yossi were costed as if he got in, E1 would look like 35 and
win (`test_taking_the_last_place_costs_the_passenger_left_behind`).

---

## 4. The Baselines: Nearest Elevator (A5, A6)

```
on_request(r):
    candidates ← elevators serving both s_r and d_r
    return the candidate with the smallest |floor_e − s_r|, ties by config order
```

**`nearest-direction`** (A6) first narrows the candidates to those that fit the passenger's trip:

```
    suitable ← candidates that are idle, or heading toward s_r in r's direction
    return the closest of suitable (of all candidates if suitable is empty)
```

Both ignore capacity and delays to other passengers. Comparing them with the smart algorithm shows
what travel direction alone adds, and what marginal cost, priority and capacity awareness add on
top of it.

---

## 5. Parameters

| Parameter | Value | Meaning |
|---|---|---|
| `wait_scale` (W) | 1200 | Quadratic waiting term: after W/2 = 600 s of waiting, an extra second costs double. A larger value is a weaker priority |
| `tie_tolerance` | 0.01 | Costs closer than this are equal (A4) |
| `use_priority` | on | Experiment switch: off = no quadratic term |
| `use_capacity` | on | Experiment switch: off = cost passengers left behind as if they got in |
| `exclude_full` | off | Experiment switch: on = never choose an elevator predicted full while another has room (the first A3) |
| `learn_weight` | 0 | Weight of the learned demand (§2.5), off by default |

These are parameters of the algorithm, not of the simulator, so P4 is unaffected.

---

## 6. Complexity

Per request: for each of `|E|` elevators, one timeline of `q` stops with `p` passengers, so
`O(|E| · (q + p))`. With a few elevators and tens of stops, this is well within MicroPython's speed
on the ESP32 and far below the 5 s timeout (D10).

This is for the default settings. With `learn_weight` > 0 (§2.5) every candidate also needs a
timeline of every elevator for each busy floor, about eight times slower on the PC (CPython and
MicroPython), and it was not run on the board.

---

## 7. Limitations

- **Greedy:** each decision is the best for now. It cannot foresee future requests.
- **Irrevocable:** an assignment cannot be changed later, even if a better option appears (contract).
- **No idle repositioning:** the contract gives the algorithm no way to move idle elevators (e.g. park
  them at the lobby before the morning peak).
- **Measured:** how much reassignment and moving idle elevators would be worth, as a what-if
  outside the contract (D24): see the [conclusions](../conclusions.md).
- **The wait of a passenger left behind is an estimate:** the algorithm assumes the same elevator
  comes back for them after its queue (A3). In reality they request again (D4) and may get another
  elevator sooner, or wait longer if new stops are added.
- **Predictions use mean boarding times:** corrected at every request by fresh `ElevatorState`
  reports.
