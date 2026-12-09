"""pygame drawing of one or two buildings, a panel and a progress bar (D16, research R4).

Colors follow the analysis charts: neutral inks for chrome, slot-1 blue cars for the first run
and slot-2 orange for the second, white text on cars.
"""
import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame  # noqa: E402

from elevator_core.rules import floors_from_contract  # noqa: E402

CAR_COLORS = [(0x25, 0x7D, 0xE0), (0xF4, 0x72, 0x30)]
PAGE, SURFACE = (0xF9, 0xF9, 0xF9), (0xFF, 0xFF, 0xFF)
INK, INK_2, GRID, AXIS = (0x19, 0x19, 0x19), (0x66, 0x66, 0x66), (0xE7, 0xE7, 0xE7), (0xC2, 0xC2, 0xC2)
SHAFT, UNSERVED = (0xF1, 0xF1, 0xF1), (0xDC, 0xDC, 0xDC)
BAR_H, PANEL_H, LABEL_W, BADGE_W, MAX_SHAFT_W = 40, 92, 44, 52, 90

_fonts = {}


def font(size, bold=False):
    if not pygame.font.get_init():  # first use, or after pygame.quit(): old fonts are dead
        pygame.font.init()
        _fonts.clear()
    key = (size, bold)
    if key not in _fonts:
        _fonts[key] = pygame.font.Font(None, size)
        _fonts[key].set_bold(bold)
    return _fonts[key]


def text(surface, s, pos, size=20, color=INK, bold=False, anchor="topleft"):
    try:
        image = font(size, bold).render(s, True, color)
    except pygame.error:  # pygame was quit and started again since the font was made
        _fonts.clear()
        image = font(size, bold).render(s, True, color)
    rect = image.get_rect(**{anchor: pos})
    surface.blit(image, rect)
    return rect


class BuildingView:
    """One run: panel, floor labels, waiting badges, shafts and cars."""

    def __init__(self, name, timeline, color):
        self.name, self.timeline, self.color = name, timeline, color
        building = timeline.config["building"]
        self.low, self.high = building["floors"]["min"], building["floors"]["max"]
        self.elevators = building["elevators"]
        self.served = {e["id"]: set(floors_from_contract(e["floors"])) for e in self.elevators}

    # --- geometry (also used by the tests) ------------------------------------------------
    def _building(self, area):
        return pygame.Rect(area.left + 10, area.top + PANEL_H, area.width - 20,
                           area.height - PANEL_H - 10)

    def floor_height(self, area):
        return self._building(area).height / (self.high - self.low + 1)

    def floor_y(self, area, position):
        """Screen y of the middle of (possibly fractional) floor `position`."""
        b = self._building(area)
        return b.bottom - (position - self.low + 0.5) * self.floor_height(area)

    def shaft_rect(self, area, index):
        b = self._building(area)
        left = b.left + LABEL_W + BADGE_W
        width = min(MAX_SHAFT_W, (b.right - left) / len(self.elevators))
        return pygame.Rect(int(left + index * width + 4), b.top, int(width - 8), b.height)

    def car_rect(self, area, elevator_id, t):
        index = [e["id"] for e in self.elevators].index(elevator_id)
        shaft = self.shaft_rect(area, index)
        h = max(6, int(self.floor_height(area) * 0.82))
        y = self.floor_y(area, self.timeline.elevator_position(elevator_id, t))
        return pygame.Rect(shaft.left + 3, int(round(y - h / 2)), shaft.width - 6, h)

    def badge_center(self, area, floor):
        b = self._building(area)
        return (b.left + LABEL_W + BADGE_W // 2, int(self.floor_y(area, floor)))

    # --- drawing --------------------------------------------------------------------------
    def draw(self, surface, area, t):
        pygame.draw.rect(surface, SURFACE, area)
        self._panel(surface, area, t)
        b = self._building(area)
        fh = self.floor_height(area)
        label_size = max(12, min(20, int(fh * 0.9)))
        for floor in range(self.low, self.high + 1):
            y = self.floor_y(area, floor)
            text(surface, str(floor), (b.left + LABEL_W - 8, y), label_size, INK_2, anchor="midright")
            pygame.draw.line(surface, GRID, (b.left + LABEL_W, y + fh / 2), (b.right, y + fh / 2))
            waiting = self.timeline.waiting_at(floor, t)
            if waiting:
                cx, cy = self.badge_center(area, floor)
                r = max(6, min(13, int(fh * 0.45)))
                pygame.draw.circle(surface, INK_2, (cx, cy), r)
                text(surface, str(waiting), (cx, cy), max(11, int(r * 1.5)), SURFACE, True, "center")
        for i, e in enumerate(self.elevators):
            self._shaft(surface, area, i, e, t)

    def _shaft(self, surface, area, index, elevator, t):
        shaft = self.shaft_rect(area, index)
        pygame.draw.rect(surface, SHAFT, shaft)
        fh = self.floor_height(area)
        for floor in range(self.low, self.high + 1):
            if floor not in self.served[elevator["id"]]:
                y = self.floor_y(area, floor)
                pygame.draw.rect(surface, UNSERVED,
                                 (shaft.left, int(y - fh / 2) + 1, shaft.width, max(1, int(fh) - 1)))
        text(surface, elevator["id"], (shaft.centerx, shaft.top - 4), 20, INK_2, True, "midbottom")
        car = self.car_rect(area, elevator["id"], t)
        pygame.draw.rect(surface, self.color, car, border_radius=4)
        state, fraction = self.timeline.door_state(elevator["id"], t)
        if fraction > 0:  # the doors: a gap opening from the middle of the car
            gap = int((car.width - 8) * fraction)
            pygame.draw.rect(surface, SURFACE, (car.centerx - gap // 2, car.top + 3, gap,
                                                car.height - 6))
        persons = self.timeline.onboard(elevator["id"], t)
        ink = INK if fraction > 0 else SURFACE  # the gap is in the middle, under the digits
        text(surface, str(persons), car.center, max(12, min(22, car.height)), ink, True, "center")

    def _panel(self, surface, area, t):
        tl = self.timeline
        x, y = area.left + 14, area.top + 10
        text(surface, self.name, (x, y), 30, INK, True)
        avg = tl.average_wait_by(t)
        lines = ["delivered %d / %d" % (tl.delivered_by(t), tl.passengers),
                 "waiting now %d" % sum(tl.waiting_at(f, t) for f in range(self.low, self.high + 1)),
                 "avg wait %s" % ("-" if avg is None else "%.1f s" % avg)]
        text(surface, "   ".join(lines), (x, y + 30), 22, INK_2)
        pygame.draw.line(surface, AXIS, (area.left + 10, area.top + PANEL_H - 26),
                         (area.right - 10, area.top + PANEL_H - 26))


def progress_rect(size):
    return pygame.Rect(170, size[1] - BAR_H + 14, size[0] - 340, 12)


def draw_bar(surface, size, t, duration, speed, playing):
    pygame.draw.rect(surface, PAGE, (0, size[1] - BAR_H, size[0], BAR_H))
    bar = progress_rect(size)
    pygame.draw.rect(surface, GRID, bar, border_radius=6)
    done = int(bar.width * (t / duration if duration else 0))
    pygame.draw.rect(surface, INK_2, (bar.left, bar.top, done, bar.height), border_radius=6)
    text(surface, "%s  %.1f / %.1f s" % ("||" if playing else ">", t, duration),
         (14, bar.centery), 22, INK, anchor="midleft")
    text(surface, "x%g   space  arrows  home  esc" % speed, (size[0] - 14, bar.centery), 20,
         INK_2, anchor="midright")


def area_of(index, count, size):
    width = size[0] // count
    left = index * width
    return pygame.Rect(left, 0, width if index < count - 1 else size[0] - left, size[1] - BAR_H)


def render_frame(runs, t, size, speed=10, playing=False, surface=None):
    """Draw runs = [(name, timeline), ...] at time t; returns the pygame Surface."""
    if surface is None:
        surface = pygame.Surface(size)
    surface.fill(PAGE)
    duration = max(tl.duration for _, tl in runs)
    for i, (name, tl) in enumerate(runs):
        area = area_of(i, len(runs), size)
        BuildingView(name, tl, CAR_COLORS[i % len(CAR_COLORS)]).draw(surface, area, min(t, tl.duration))
        if i:
            pygame.draw.line(surface, AXIS, (area.left, 0), (area.left, area.bottom))
    draw_bar(surface, size, t, duration, speed, playing)
    return surface
