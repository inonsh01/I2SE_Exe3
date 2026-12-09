# Contract: `gui` Python API

```python
from gui import FileEventSource, ReplayTimeline, ReplayController   # no pygame import
source = FileEventSource("config.json", "output.csv")
timeline = ReplayTimeline(source.config(), source.rows())
timeline.elevator_position("E1", 12.0)   # float floor
timeline.door_state("E1", 21.0)          # ("opening", 0.4)
timeline.waiting_at(0, 4.0); timeline.onboard("E1", 10.0)
timeline.delivered_by(30.0); timeline.average_wait_by(30.0); timeline.duration

controller = ReplayController(timeline.duration, speed=10)
controller.toggle(); t = controller.tick(1 / 60)

from gui.view import render_frame        # imports pygame
render_frame([("smart", timeline)], t, size=(1280, 720))  # -> pygame.Surface
```
