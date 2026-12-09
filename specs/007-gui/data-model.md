# Data Model: GUI Replay

| Entity | Fields | Notes |
|---|---|---|
| `EventSource` | `config()`, `rows()` | interface; `FileEventSource(config_path, output_path)` |
| `Stop` | `floor`, `arrive`, `open`, `depart` | `depart` = `None` for the last stop (stays) |
| `Trip` | `from_floor`, `to_floor`, `depart`, `arrive`, `scale` | `scale` = 1, or less than 1 when clamped (D22) |
| `ElevatorTrack` | `elevator_id`, `spec`, `segments` (stops and trips in time order) | `position(t)`, `doors(t)` → (state, fraction) |
| `ReplayTimeline` | `config`, `tracks`, `duration`, interval lists | `elevator_position(id, t)`, `door_state(id, t)`, `onboard(id, t)`, `waiting_at(floor, t)`, `delivered_by(t)`, `average_wait_by(t)`, `passengers` |
| `ReplayController` | `t`, `playing`, `speed`, `duration` | see research R3 |

Door states: `idle`, `moving`, `opening`, `open`, `closing`.
