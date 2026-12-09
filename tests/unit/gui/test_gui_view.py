"""Headless frames (007 US1, US3; research R4). The drawing itself is also checked by eye."""
import gui_fixtures  # noqa: F401  (sets SDL_VIDEODRIVER=dummy before pygame loads)
from gui.timeline import ReplayTimeline
from gui.view import CAR_COLORS, BuildingView, render_frame
from gui_fixtures import GOLDEN, example, trip

SIZE = (1280, 720)


def colors(surface):
    return {tuple(surface.get_at((x, y)))[:3]
            for x in range(0, surface.get_width(), 7) for y in range(0, surface.get_height(), 7)}


def car_pixel(surface, view, area, elevator, t):
    rect = view.car_rect(area, elevator, t)
    return tuple(surface.get_at((rect.left + 1, rect.centery)))[:3], rect   # the frame


def test_one_run_frame():
    tl = ReplayTimeline(example(), GOLDEN)
    surface = render_frame([("smart", tl)], 12.0, SIZE)
    assert surface.get_size() == SIZE and len(colors(surface)) > 8


def test_car_is_drawn_at_its_floor():
    import pygame

    tl = ReplayTimeline(example(), GOLDEN)
    view = BuildingView("smart", tl, CAR_COLORS[0])
    area = pygame.Rect(0, 0, SIZE[0], SIZE[1] - 40)
    low, high = [], []
    for t in (1.0, 25.0):
        surface = render_frame([("smart", tl)], t, SIZE)
        color, rect = car_pixel(surface, view, area, "E1", t)
        assert color == CAR_COLORS[0]
        (low if t == 1.0 else high).append(rect.centery)
    assert high[0] < low[0]                     # floor 7 is drawn above floor 0
    floor_h = view.floor_height(area)
    assert abs((low[0] - high[0]) - 7 * floor_h) <= 1


def test_waiting_badge_appears():
    tl = ReplayTimeline(example(), trip("R1", 3, 9, 1.0))
    import pygame
    view = BuildingView("smart", tl, CAR_COLORS[0])
    area = pygame.Rect(0, 0, SIZE[0], SIZE[1] - 40)
    before = render_frame([("smart", tl)], 0.5, SIZE)
    after = render_frame([("smart", tl)], 2.0, SIZE)
    cx, cy = view.badge_center(area, 3)          # the lobby of floor 3: a person appears
    half = int(view._layout(area)[1] / 2)       # the whole lobby width
    row = [(x, y) for x in range(cx - half, cx + half, 2) for y in range(cy - 8, cy + 9, 2)]
    changed = sum(before.get_at(p) != after.get_at(p) for p in row)
    assert changed > 10
    floor_9 = [(x, y - (cy - int(view.floor_y(area, 9)))) for x, y in row]
    assert all(before.get_at(p) == after.get_at(p) for p in floor_9)   # nobody on floor 9


def test_comparison_frame_shares_the_clock():
    import pygame

    short = ReplayTimeline(example(), GOLDEN)
    long_rows = GOLDEN + trip("R2", 0, 12, 30.0, 32.0, 60.0, elevator="E2")
    longer = ReplayTimeline(example(), long_rows)
    surface = render_frame([("smart", short), ("nearest", longer)], 50.0, SIZE)
    assert surface.get_size() == SIZE
    left = pygame.Rect(0, 0, SIZE[0] // 2, SIZE[1] - 40)
    right = pygame.Rect(SIZE[0] // 2, 0, SIZE[0] - SIZE[0] // 2, SIZE[1] - 40)
    color, _ = car_pixel(surface, BuildingView("smart", short, CAR_COLORS[0]), left, "E1", 50.0)
    assert color == CAR_COLORS[0]               # the shorter run stays at its final state
    color, _ = car_pixel(surface, BuildingView("nearest", longer, CAR_COLORS[1]), right, "E2", 50.0)
    assert color == CAR_COLORS[1]


def test_one_hour_is_fast_enough(tmp_path):
    import time

    from elevator_core.allocation import SmartAllocator
    from generator import PATTERNS, RequestGenerator
    from gui.source import FileEventSource
    from gui_fixtures import CONFIG_PATH
    from simulator.links import InProcessAlgorithmLink
    from simulator.simulation import Simulation

    config = example()
    requests = RequestGenerator(config, pattern=PATTERNS["up_peak"], duration_s=3600).generate()
    out = tmp_path / "o.csv"
    Simulation(config, requests, InProcessAlgorithmLink(SmartAllocator()), out,
               tmp_path / "e.log").run()
    source = FileEventSource(CONFIG_PATH, out)
    tl = ReplayTimeline(source.config(), source.rows())
    start = time.perf_counter()
    for i in range(1000):
        t = i * tl.duration / 1000
        tl.elevator_position("E1", t), tl.door_state("E2", t), tl.waiting_at(0, t), tl.onboard("E1", t)
    per_query = (time.perf_counter() - start) / 4000
    start = time.perf_counter()
    frames = 60
    for i in range(frames):
        render_frame([("smart", tl), ("again", tl)], i * 30.0, SIZE)
    fps = frames / (time.perf_counter() - start)
    print("one hour: %.3f ms per query, %.0f fps (two runs)" % (per_query * 1000, fps))
    assert per_query < 0.001 and fps >= 30  # SC-002
