# Conclusions

Assignment item 12. The numbers come from
[`results/experiments.md`](results/experiments.md), made by:

```bash
python scripts/experiments.py --seeds 10
```

The script runs 1,890 full simulations in about two minutes:
- 10 minutes of requests per run, in the example building (`contracts/example.config.json`) unless
  another building is named ([section 2.1](#21-other-buildings));
- every cell is the mean of 10 seeds, because one seed can mislead (the standard deviation of the
  average total time is up to ±124 s);
- the main metric is the **total time**, from the request to arrival at the destination, with
  retries counted as one passenger ([Metrics](design/decisions.md#metrics), D4).

## Summary

1. **The smart algorithm beats both baselines in all three buildings, at every load tested.** At
   normal loads (under one full arrival per run for smart), passengers spend 6% to 73% longer with
   the stronger baseline, which respects travel direction (`nearest-direction`, A6), and 36% to
   150% longer with the plain nearest one (A5). The gap over `nearest-direction` grows with the
   load.
2. **The example building is overloaded at its default peak rate.** Two elevators carry about
   600–700 passengers an hour. The default `up_peak` asks for about 1,300.
3. **Most of the gain comes from one idea, choosing by marginal cost (A1).** At normal loads the
   two extra features change the average by at most about 5%. In a larger building under heavy
   load, excluding full elevators (A3) helps a lot, while the priority for long waits (A2) makes
   the results worse.
4. **E2's express zone is a bottleneck for passengers to floors 1–9**, and the contract gives the
   algorithm no way around it. Letting E2 stop at every floor helps a lot at normal loads, but not
   at the overloaded peak.
5. **The algorithm is fast, and the same on the ESP32**: under 0.25 ms per decision on the PC. On
   the real board a reply takes 90 ms on average over WiFi, and its decisions are identical to the
   PC's.
6. **Smarter dispatching gains little more.** Preferring the restricted elevator, reassigning
   passengers before pickup and parking empty elevators each change the average by at most 4%.
   Learning the demand changes it by up to −5% in some places. None helps everywhere. More capacity (section 4) is worth far more.

---

## 1. Smart vs the baselines

We compare with two baselines. **`nearest`** (A5) takes the closest elevator, wherever it is going.
**`nearest-direction`** (A6) takes the closest elevator among those that are idle or heading toward
the passenger in the passenger's direction. Neither looks at capacity or at the delay to others.

At each pattern's default rate (from `occupants`, D3), average total time. In `up_peak` and
`down_peak` this rate is far above the building's capacity (section 2), so those two rows mostly
measure how fast a backlog grows:

| Pattern | Rate /min | Smart | Nearest-direction | Nearest | Nearest-direction vs smart | Full arrivals, smart / nearest-direction / nearest |
|---|---|---|---|---|---|---|
| up_peak | 21.6 | 246 s | 649 s | 769 s | +164% | 114 / 393 / 482 |
| down_peak | 21.6 | 264 s | 399 s | 464 s | +51% | 152 / 250 / 312 |
| lunch | 10.8 | 113 s | 172 s | 185 s | +52% | 0 / 7 / 9 |
| interfloor | 5.4 | 102 s | 116 s | 130 s | +14% | 0 / 0 / 0 |

![Smart vs the baselines per pattern](results/patterns.png)

- **Direction is worth something, but it is the smaller part.** It takes `up_peak` from 769 s to
  649 s. The smart algorithm takes it to 246 s.
- **The advantage grows with the load.** In light interfloor traffic the nearest suitable elevator
  is often also the right one. In the morning peak, both baselines keep choosing an elevator for
  where it is, even when it already has a long queue. Each extra stop delays everyone on board.
- **The baselines cause many more full arrivals:** 3 to 4 times as many in `up_peak`. They ignore
  how full an elevator will be. Each full arrival sends the passenger back to wait (a retry, D4).
- **The p95 drops as much as the average:** 600 s for smart, against 1,608 s for
  `nearest-direction` and 1,819 s for `nearest` in `up_peak`. So the smart algorithm also helps the
  passengers who wait longest, not only the typical one.

## 2. The building's capacity

| Rate /min (up_peak) | Passengers / hour | Smart | Nearest-direction | Nearest | Full arrivals, smart / nearest-direction / nearest |
|---|---|---|---|---|---|
| 3 | 180 | 42 s | 48 s | 60 s | 0 / 0 / 0 |
| 6 | 360 | 60 s | 81 s | 103 s | 0 / 0 / 1 |
| 9 | 540 | 84 s | 145 s | 209 s | 0 / 11 / 27 |
| 12 | 720 | 112 s | 249 s | 306 s | 4 / 53 / 71 |
| 15 | 900 | 148 s | 364 s | 492 s | 21 / 122 / 187 |
| 21.6 (default) | 1,296 | 246 s | 649 s | 769 s | 114 / 393 / 482 |

![Load sweep](results/load.png)

- **Where the building saturates:** with the smart algorithm, full arrivals start at about
  12 requests a minute (720 an hour). With both baselines they start at about 9 (540 an hour), and
  their times climb much faster. So the smart algorithm effectively raises the building's capacity.
- **The default peak rate is about twice the capacity.** Above saturation the queue only grows
  during the 10 minutes, and every algorithm's numbers mostly measure the backlog. That is why the
  conclusions below also look at a normal load (9 per minute).
- **For the design:** a real building with 900 occupants and this peak would need a third
  elevator, or a lower demand. No allocation algorithm can carry more people than the cars hold.

### 2.1 Other buildings

To see whether the result depends on the example building, we added two buildings where every
elevator stops at every floor (`scripts/buildings/`): a **residential block** (floors 0–8, 2
elevators for 8 persons) and an **office tower** (floors 0–15, 4 elevators for 13 persons). A load
is **normal** when the smart algorithm has on average less than one full arrival per run. Each new
building was tested in one traffic pattern.

| Building, pattern | Rate /min | Load | Smart | Nearest-direction | Nearest | Nearest-direction vs smart |
|---|---|---|---|---|---|---|
| Example, `up_peak` | 3 | normal | 42 s | 48 s | 60 s | +13% |
| Example, `up_peak` | 9 | normal | 84 s | 145 s | 209 s | +73% |
| Residential, `down_peak` | 3 | normal | 27 s | 28 s | 36 s | +6% |
| Residential, `down_peak` | 9 | normal | 47 s | 62 s | 84 s | +33% |
| Residential, `down_peak` | 15 | overloaded | 94 s | 171 s | 182 s | +81% |
| Office, `up_peak` | 9 | normal | 36 s | 43 s | 65 s | +20% |
| Office, `up_peak` | 21.6 | normal | 67 s | 106 s | 144 s | +57% |
| Office, `up_peak` | 33 | overloaded | 142 s | 301 s | 324 s | +112% |

The full table, with every rate, is in section 7 of [experiments](results/experiments.md).

- **The result holds in all three buildings:** smart beats both baselines in every row, and its
  advantage over `nearest-direction` grows with the load.
- **In the office the default rate (21.6/min) is a normal load,** and smart is far ahead there:
  `nearest-direction` takes 57% longer and `nearest` 114% longer. So the advantage does not depend
  on overload.
- **At light load the choice hardly matters** against `nearest-direction` (6% to 20%): the
  elevators are mostly free, so the nearest suitable one is usually right.
- **The advantage does not depend on the express zone:** it also appears where every elevator
  serves every floor.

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
| | nearest-direction | 649.2 s | 1,714 s | 393 |
| | nearest | 769.2 s | 1,930 s | 482 |
| up_peak 9 (normal) | smart | 83.6 s | 221 s | 0 |
| | A1 only | 83.6 s | 217 s | 0 |

The full table is in section 3 of [experiments](results/experiments.md).

- **A1 does almost all the work:** 246 s against 649 s for `nearest-direction`.
- **A3 (capacity) never acts at a normal load:** the results are identical with and without it.
  When overloaded, it saves about 3 full arrivals (in 9 seeds of 10), but not time. With only two
  elevators, and E2 not serving floors 1–9, an elevator predicted full often has no real
  alternative.
- **A2 (priority) does not lower the maximum, which is what it is meant to do.** In overload almost
  everyone has waited long, so the priority weights everyone about the same and changes little.
- **A1 alone was slightly better in the overloaded case:** 6 s better on average in 8 seeds of 10.
  This is about 2.5%, inside the seed-to-seed spread (±24 s).

**In the other buildings** (section 2.1) we also switched each feature off separately. The loads
where it matters:

| Building, rate /min | Variant | Total avg | Total max | Full arrivals |
|---|---|---|---|---|
| Office, 27 | smart | 90 s | 209 s | 1.5 |
| | without A2 | 83 s | 189 s | 0.2 |
| | without A3 | 92 s | 279 s | 43.5 |
| Office, 33 | smart | 142 s | 381 s | 81 |
| | without A2 | 124 s | 317 s | 54 |
| | without A3 | 152 s | 418 s | 203 |
| Residential, 15 | smart | 94 s | 396 s | 65 |
| | without A2 | 94 s | 337 s | 66 |
| | without A3 | 88 s | 308 s | 54 |

- **A3 (capacity) pays off with four elevators,** where there is a real alternative to a full car:
  without it there are 2.5 to 29 times as many full arrivals, and times are longer. In the
  two-elevator residential block it does not help: at 15 /min the results are better without it.
- **A2 (priority) does not do its job under load.** It is meant to shorten the longest trips, but
  without it the maximum is lower in all three cases above (by up to 64 s), and in the office the
  average and the full arrivals are lower too.

**Conclusion:** the smart algorithm's gain is mainly the marginal-cost idea (A1). A3 earns its
place in a larger building. A2, with its current weight (`wait_scale` = 120), does not: at normal
loads it changes little, and under heavy load it hurts. It is still on by default, and changing
that is the first thing we would look at. An earlier README line said the capacity check avoids
most full arrivals; in the example building the marginal cost does that.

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
- **On the real board** (an ESP32-S3, MicroPython 1.29, 2026-12-21,
  [report](results/hardware/report-2026-12-21.md)), all eight hardware checks passed:
  - **Same decisions:** a full run of 276 requests gave an `output.csv` identical to the PC's, and
    all 7 shared vectors passed over WiFi.
  - **Response time** as the simulator sees it, WiFi included: average 90 ms, maximum 509 ms,
    against limits of 300 ms and 2 s. Almost all of it is the WiFi round trip, since a decision on
    the PC takes under 0.25 ms.
  - **Long run:** one simulated hour of `up_peak`, 7,059 requests, no failure. Free memory stayed
    flat at about 2,030 KB (lowest 2,022 KB), so there is no leak.
  - **Disconnects:** unplugging the board mid-run filled `errors.log` and stopped the simulator
    after 10 failures in a row, as D10 says. After plugging it back in, a new run worked.

## 6. Can the algorithm do better?

There is no proof that the smart algorithm is optimal: it decides greedily, one request at a time,
without knowing the future (section 8). So we tried improvements and measured them: the three
below (sections 5 and 6 of the experiments, D24, feature 011), and later learning the demand (D26,
at the end of this section).

| Idea | Fits the contract? | How it was tested |
|---|---|---|
| **Prefer the restricted elevator**: if E2 (express zone) costs at most a margin more than E1, send E2 and keep E1, which serves every floor, free | Yes | Option `prefer_restricted_s` of the smart algorithm, off by default |
| **Reassign before pickup**: move a waiting passenger to another elevator if that saves more than 5 s | No: the contract has no message to take a passenger back | In-process what-if (`src/whatif/`) |
| **Park empty elevators**: send an empty elevator to the lobby unless another is there | No: the contract has no command to move an empty car | In-process what-if (`src/whatif/`) |

The what-if runs still write a valid `output.csv`, checked by the same nine rules. The table shows
the average total time against today's smart algorithm, and in how many of the 10 seeds the idea
was better:

| Load | Prefer restricted, 30 s | Prefer restricted, 60 s | Reassign | Park |
|---|---|---|---|---|
| `up_peak`, 9 /min | −1% (4/10) | −4% (9/10) | −0% (2/10) | +1% (4/10) |
| `up_peak`, 21.6 /min | −4% (9/10) | −4% (8/10) | −2% (8/10) | 0% |
| `down_peak`, 21.6 /min | +2% (1/10) | +2% (2/10) | −1% (7/10) | 0% |
| `lunch`, 10.8 /min | −3% (5/10) | −2% (7/10) | −1% (6/10) | +2% (2/10) |
| `interfloor`, 5.4 /min | −1% (1/10) | −1% (1/10) | 0% | +1% (3/10) |

- **Prefer restricted helps in `up_peak` and `lunch` but hurts in `down_peak`.** Splitting the
  waiting time by who can serve the trip shows why (`up_peak` and `down_peak` at 21.6 /min):

  | Pattern | Variant | Wait, trips only E1 serves (floors −2 to 9) | Wait, trips both serve |
  |---|---|---|---|
  | `up_peak` | smart | 285 s | 71 s |
  | `up_peak` | prefer restricted, 60 s | 265 s (−7%) | 75 s (+5%) |
  | `down_peak` | smart | 327 s | 78 s |
  | `down_peak` | prefer restricted, 60 s | 328 s (0%) | 86 s (+10%) |

  - In `up_peak` everyone starts at the lobby. When E1 takes a passenger to floor 15, it leaves the
    lobby, and the passenger to floor 5, whom only E1 serves, waits for it to come back. Sending E2
    up instead keeps E1 at the lobby, so the "only E1" passengers wait 7% less. The others pay a
    little for the slightly worse choice.
  - In `down_peak` everyone goes to the lobby. E1, coming down from floor 15, passes floors 1–9
    in the same direction and picks those passengers up on the way. So keeping E1 free gains
    nothing for them, and only the price is left: up to the margin more for the passengers both
    elevators serve.
  - The differences are smaller than the spread between seeds (±9 to ±49 s for the average total
    time), and the gain depends on the pattern. So the option stays off by default.
- **Reassignment helps a little, and only under load.** It moves about 7 of the roughly 210
  passengers per run at the `up_peak` peak, and 17 at the `down_peak` peak. The longest trip drops by
  13–20 s. At normal loads almost nobody is worth moving: the first decision was already right.
- **Parking does not help here.** At the peaks the elevators are almost never empty, so they rarely
  park. At normal loads the head start is small and the trip to the lobby can delay a passenger
  assigned on the way. Both together are about the same as reassignment alone.

**Conclusion:** the first decision, by marginal cost, already captures nearly everything that
dispatching can do in this building. The remaining delay comes from too little capacity. Letting
E2 stop at every floor cut the average by 15–20% at normal loads (section 4), far more than any of
these ideas. So extending the contract for reassignment or parking is not worth it for this
building.

### Learning where the requests come from (D26)

The assignment's traffic-algorithms feature speaks of analyzing passenger patterns. With
`learn_weight` > 0 the smart algorithm learns which floors the last 5 minutes' requests came from,
and prefers to leave an elevator able to reach them soon. We ran three weights in the three
buildings, at the 13 loads of section 7 of the experiments:

| Weight | Average total time against smart | Loads better by 1% or more |
|---|---|---|
| 0.5 | −5% to +2% | 8 of 13 |
| 1 | −5% to +7% | 4 of 13 |
| 2 | −1% to +26% | 1 of 13 |

- **A light weight helps a little, in some places.** At 0.5 the best cases are −5%: the residential
  block at 9 /min (better in all 10 seeds) and the office at 21.6 /min (9 of 10).
- **In the example building it gains little or nothing:** −2% to +2% at weight 0.5, and +4% to
  +13% at weight 2.
- **A heavy weight hurts,** mostly at light load, probably because the algorithm gives up a good choice for the
  present passenger to guard against a request that may not come.
- **A limit of this test:** each run has one traffic pattern from start to end, so it does not show
  how fast the algorithm adapts when the pattern changes. There is also no control run that keeps
  an elevator free without learning, so the gain cannot be credited to the learned floors alone.
- **It costs time:** a decision took about 0.5 ms on average on the PC, against 0.06 ms (maximum
  under 8 ms). It was not run on the board.

**Conclusion:** learning from the requests gave a small gain in some buildings and none in others,
so the option stays off by default. Turn it on with `algo-server --learn 0.5`; the board runs
without it. The full
table is in section 8 of [experiments](results/experiments.md).

---

## 7. What the process taught us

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

## 8. Limitations and next steps

**Limitations of the method (from the contract and the design):**
- **Greedy and irrevocable:** each request is decided once, with no knowledge of future requests
  beyond the optional learned floors (D26), and cannot be moved to a better elevator later. Section 6 measured what reassignment would add:
  at most 2%.
- **No idle moves:** an empty elevator cannot be sent to the lobby before a peak. Section 6
  measured parking at the lobby: no gain in this building.
- **Three buildings and 10-minute runs:** two of the buildings are our own, simple ones, with
  one traffic pattern each. Section 4, and the three ideas in the
  first table of section 6, use only the example building. Longer runs at overload would mostly grow the
  backlog.

**What we would do next:**
1. **A third elevator, or E2 at every floor**, for this building. Section 4 gives the numbers, and
   section 6 shows that smarter dispatching cannot replace it.
2. **Try "prefer restricted" in buildings with more zones.** Here it helps in some patterns and
   hurts in others; with several restricted elevators the effect may be clearer.
3. **Turn A2 off or tune `wait_scale`** (section 3): with the current weight it lengthens the
   longest trips under heavy load.
4. **Run the board with a power bank only**, away from the PC, as the demo does. All our runs had
   it on USB.
