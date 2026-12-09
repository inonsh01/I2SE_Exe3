# Conclusions

Assignment item 12. The numbers come from
[`results/experiments.md`](results/experiments.md), made by:

```bash
python scripts/experiments.py --seeds 10
```

The script runs 540 full simulations in about 15 seconds:
- the example building (`contracts/example.config.json`), 10 minutes of requests per run;
- every cell is the mean of 10 seeds, because one seed can mislead (the standard deviation of the
  average total time is up to ±124 s);
- the main metric is the **total time**, from the request to arrival at the destination, with
  retries counted as one passenger ([Metrics](design/decisions.md#metrics), D4).

## Summary

1. **The smart algorithm beats the nearest-elevator baseline in every pattern and at every load.**
   With nearest, passengers spend 28% to 213% longer on average. The gap grows with the load.
2. **The example building is overloaded at its default peak rate.** Two elevators carry about
   600–700 passengers an hour. The default `up_peak` asks for about 1,300.
3. **Almost all of the gain comes from one idea, choosing by marginal cost (A1).** The two extra
   features, the priority for long waits (A2) and excluding full elevators (A3), show no measurable
   benefit in our experiments.
4. **E2's express zone is a bottleneck for passengers to floors 1–9**, and the contract gives the
   algorithm no way around it. Letting E2 stop at every floor helps a lot at normal loads, but not
   at the overloaded peak.
5. **The algorithm is fast**: under 0.25 ms per decision on the PC, so the ESP32's 5 s limit leaves
   a large margin (to be confirmed on the board).

---

## 1. Smart vs nearest

At each pattern's default rate (from `occupants`, D3):

| Pattern | Rate /min | Smart total avg | Nearest total avg | Nearest vs smart | Full arrivals, smart / nearest |
|---|---|---|---|---|---|
| up_peak | 21.6 | 246 s | 769 s | +213% | 114 / 482 |
| down_peak | 21.6 | 264 s | 464 s | +76% | 152 / 312 |
| lunch | 10.8 | 113 s | 185 s | +64% | 0 / 9 |
| interfloor | 5.4 | 102 s | 130 s | +28% | 0 / 0 |

![Smart vs nearest per pattern](results/patterns.png)

- **The advantage grows with the load.** In light interfloor traffic the nearest elevator is often
  also the right one. In the morning peak, nearest keeps sending passengers to the elevator that
  happens to be close, even when it already has a long queue. Each extra stop delays everyone on
  board.
- **Nearest causes many more full arrivals:** about 4 times as many in `up_peak`. It ignores how
  full an elevator will be. Each full arrival sends the passenger back to wait (a retry, D4).
- **The p95 drops as much as the average**, about 3 times in `up_peak` (600 s vs 1,819 s). So
  the smart algorithm also helps the passengers who wait longest, not only the typical one.

## 2. The building's capacity

| Rate /min (up_peak) | Passengers / hour | Smart total avg | Nearest total avg | Full arrivals, smart / nearest |
|---|---|---|---|---|
| 3 | 180 | 42 s | 60 s | 0 / 0 |
| 6 | 360 | 60 s | 103 s | 0 / 1 |
| 9 | 540 | 84 s | 209 s | 0 / 27 |
| 12 | 720 | 112 s | 306 s | 4 / 71 |
| 15 | 900 | 148 s | 492 s | 21 / 187 |
| 21.6 (default) | 1,296 | 246 s | 769 s | 114 / 482 |

![Load sweep](results/load.png)

- **Where the building saturates:** with the smart algorithm, full arrivals start at about
  12 requests a minute (720 an hour). With nearest they start at about 9 (540 an hour), and its
  times climb much faster. So the smart algorithm effectively raises the building's capacity.
- **The default peak rate is about twice the capacity.** Above saturation the queue only grows
  during the 10 minutes, and every algorithm's numbers mostly measure the backlog. That is why the
  conclusions below also look at a normal load (9 per minute).
- **For the design:** a real building with 900 occupants and this peak would need a third
  elevator, or a lower demand. No allocation algorithm can carry more people than the cars hold.

## 3. Which part of the smart algorithm matters

The smart algorithm has three ideas ([allocation method](design/allocation-method.md)):
- **A1:** choose the elevator that adds the least total time;
- **A2:** give more weight to passengers who have waited long;
- **A3:** skip elevators predicted to be full.

We switched A2 and A3 off. Each row is the mean over the same 10 seeds:

| Load | Variant | Total avg | Total max | Full arrivals |
|---|---|---|---|---|
| up_peak 21.6 (overloaded) | smart (A1 + A2 + A3) | 245.9 s | 676 s | 114 |
| | without A2 | 242.8 s | 680 s | 110 |
| | without A3 | 246.0 s | 668 s | 117 |
| | A1 only | 239.7 s | 658 s | 112 |
| | nearest | 769.2 s | 1,930 s | 482 |
| up_peak 9 (normal) | smart | 83.6 s | 221 s | 0 |
| | A1 only | 83.6 s | 217 s | 0 |

The full table is in section 3 of [experiments](results/experiments.md).

- **A1 does almost all the work:** 246 s against nearest's 769 s.
- **A3 (capacity) never acts at a normal load:** the results are identical with and without it.
  When overloaded, it saves about 3 full arrivals (in 9 seeds of 10), but not time. With only two
  elevators, and E2 not serving floors 1–9, an elevator predicted full often has no real
  alternative.
- **A2 (priority) does not lower the maximum, which is what it is meant to do.** In overload almost
  everyone has waited long, so the priority weights everyone about the same and changes little.
- **A1 alone was slightly better in the overloaded case:** 6 s better on average in 8 seeds of 10.
  This is about 2.5%, inside the seed-to-seed spread (±24 s).

**Conclusion:** we keep A2 and A3, since they cost nothing measurable and may help in buildings
with more elevators. But the honest result is that **in this building, the smart algorithm's gain
is the marginal-cost idea (A1)**. An earlier README line said the capacity check avoids most full
arrivals. The experiment shows that the marginal cost does that.

## 4. The express zone (E2)

E2 stops only at the lobby (0) and floors 10–20. In the replay we saw E2 standing empty while 21
passengers waited in the lobby. All 21 were going to floors 1–9, so only E1 could take them. In
that whole run (10 minutes of `up_peak`, seed 42), E2 stood empty with a passenger it *could* serve waiting for only 12 s of
1,112 s. **It is not an algorithm bug.** The contract assigns each request once, to an elevator
that serves both its floors (rule 8), and has no command to move an empty car.

What if E2 stopped at every floor? This is a config change only. The contract and the code stay
the same:

| Load | Algorithm | Example building | E2 all floors | Change |
|---|---|---|---|---|
| up_peak 9 (normal) | smart | 83.6 s | 71.4 s | −15% |
| up_peak 9 | nearest | 209.1 s | 111.7 s | −47% |
| lunch 10.8 | smart | 112.7 s | 90.7 s | −20% |
| up_peak 21.6 (overloaded) | smart | 245.9 s | 256.9 s | +4% |
| up_peak 21.6 | nearest | 769.2 s | 428.2 s | −44% |

- **At a normal load, stopping everywhere helps:** 15–20% for smart, and much more for nearest.
  Passengers to floors 1–9 get a second elevator.
- **At the overloaded peak it does not help smart.** The last passenger arrives earlier (1,098 s
  vs 1,192 s), but the average is about the same. When both cars are full anyway, a zone split
  works about as well as two cars that serve everything. The smart algorithm already uses the
  zones well.
- **For the design:** express zones are a building decision, not the algorithm's. The algorithm
  cannot fix a zone that leaves one elevator for nine floors.

## 5. Speed and the ESP32

- **Decision time on the PC:** smart averages 0.04–0.09 ms per request, with a maximum of 0.23 ms.
  This is a full re-plan of both elevators' queues per request, `O(|E|·(q + p))`
  ([§6](design/allocation-method.md#6-complexity)).
- **The ESP32 limit is generous:** even if MicroPython on the ESP32 is 100–1,000 times slower, a
  decision stays far below the 300 ms average target and the 5 s timeout
  ([hardware checklist](testing/hardware-checklist.md) check 5).
- **Same decisions on the board:** the firmware's server loop gives the same `output.csv` as the PC
  in CI, under MicroPython and CPython. **Not yet measured on a real board.** Fill in the
  hardware checklist's Results Log when it arrives.

## 6. What the process taught us

- **Invariants find bugs that examples miss.** Random runs checked by the nine rules (T2) found a
  passenger lost at an elevator's turning point (feature 005). No hand-written example had it.
  Removing the fix makes 9 of 24 CI scenarios fail.
- **Testing on more than one platform pays off.** CI runs MicroPython 1.26 and our machine runs
  1.29. CI found that 1.26 sockets have no `sendall`, which would have crashed a board flashed
  with an older image on the first reply (feature 008).
- **One shared core is what makes "same algorithm on PC and ESP32" checkable.** The allocation
  code is one module that runs on both (D11). So the check is simply "identical `output.csv`".
- **Writing the gaps down early saves arguments later.** Each feature left open questions the
  design had not answered: when exactly an elevator leaves, how to link retries, what to draw
  between stops, and which algorithm the board runs. Recording them as decisions (D20–D23) kept
  the simulator, the analysis, the replay and the firmware consistent with each other.
- **Seeing the run matters.** The E2 bottleneck was found by watching the replay, not from the
  numbers.

## 7. Limitations and next steps

**Limitations of the method (from the contract and the design):**
- **Greedy and irrevocable:** each request is decided once, with no knowledge of future requests,
  and cannot be moved to a better elevator later.
- **No idle moves:** an empty elevator cannot be sent to the lobby before a peak, or to where
  passengers are waiting for others.
- **One building and 10-minute runs:** the results are for the example building. Longer runs at
  overload would mostly grow the backlog.

**What we would do next:**
1. **Contract extension, if the course allows:** a "move empty car" command, and reassignment
   until pickup. Both target exactly the cases above, the E2 idle time and the overloaded peak.
2. **A third elevator, or E2 at every floor**, for this building. Section 4 gives the numbers.
3. **Tune A2 and A3 in a building with more elevators**, or drop them if they still show no gain.
4. **Run the hardware checklist on the real ESP32** and add its numbers here.
