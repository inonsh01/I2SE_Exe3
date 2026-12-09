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
BAR_H, PANEL_H, LABEL_W, WAIT_W, WING_W, MAX_SHAFT_W, ROOF_H = 40, 124, 40, 120, 92, 120, 30
SKY_TOP, SKY_BOTTOM, EARTH, GRASS = (0xC6, 0xE0, 0xF5), (0xEC, 0xF5, 0xFC), (0xC9, 0xB8, 0x9E), (0x7F, 0xB0, 0x69)
WALL, WALL_BASEMENT, SLAB = (0xEE, 0xE7, 0xDA), (0xDA, 0xD1, 0xC1), (0x9C, 0x8F, 0x7E)
WINDOW, WINDOW_FRAME, ROOF, MACHINE_ROOM = (0xA9, 0xCF, 0xEA), (0x6E, 0x7F, 0x8E), (0x8A, 0x7F, 0x72), (0x9E, 0x94, 0x88)
SHAFT_EXPRESS = (0x52, 0x57, 0x5E)
SHAFT_DARK, RAIL, LANDING = (0x3B, 0x40, 0x47), (0x6A, 0x71, 0x7A), (0xB8, 0xC0, 0xC8)
SKIN = (0xE3, 0xB9, 0x95)
PERSON_COLORS = [(0x4A, 0x55, 0x63), (0x2F, 0x6D, 0x8F), (0x7A, 0x4E, 0x7E), (0x5B, 0x7A, 0x3E), (0x8F, 0x5A, 0x2E)]
CABIN, DOOR, DOOR_EDGE, CABLE = (0xFF, 0xF4, 0xD6), (0xC9, 0xD1, 0xD8), (0x8A, 0x95, 0x9E), (0x9A, 0x9A, 0x9A)
FULL = (0xD0, 0x3B, 0x3B)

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


def floors_summary(floors):
    """[0, 10, 11, ..., 20] -> '0, 10 to 20' ('to', since floors can be negative)."""
    parts, start = [], None
    for f in sorted(floors):
        if start is None:
            start = prev = f
        elif f == prev + 1:
            prev = f
        else:
            parts.append(str(start) if start == prev else "%d to %d" % (start, prev))
            start = prev = f
    if start is not None:
        parts.append(str(start) if start == prev else "%d to %d" % (start, prev))
    return ", ".join(parts)


class BuildingView:
    """One run drawn as a cut-away building: sky, ground, walls with windows, a roof with the
    machine room, dark shafts with landing doors, cabins on cables, and people waiting."""

    def __init__(self, name, timeline, color):
        self.name, self.timeline, self.color = name, timeline, color
        building = timeline.config["building"]
        self.low, self.high = building["floors"]["min"], building["floors"]["max"]
        self.elevators = building["elevators"]
        self.served = {e["id"]: set(floors_from_contract(e["floors"])) for e in self.elevators}
        self.ground = 0 if self.low <= 0 <= self.high else self.low

    # --- geometry (also used by the tests) ------------------------------------------------
    def _building(self, area):
        """The floor stack: from the top floor's ceiling to the lowest floor's slab."""
        top = area.top + PANEL_H + ROOF_H
        return pygame.Rect(area.left + 10, top, area.width - 20, area.bottom - 12 - top)

    def floor_height(self, area):
        return self._building(area).height / (self.high - self.low + 1)

    def floor_y(self, area, position):
        """Screen y of the middle of (possibly fractional) floor `position`."""
        b = self._building(area)
        return b.bottom - (position - self.low + 0.5) * self.floor_height(area)

    def _layout(self, area):
        """(walls left, lobby width, shaft width): the building is centered in its area, and the
        lobby grows when there is room, so more waiting people fit."""
        b = self._building(area)
        room = b.width - LABEL_W
        n = len(self.elevators)
        shaft_w = min(MAX_SHAFT_W, (room - WAIT_W - WING_W) / n)
        wait_w = max(WAIT_W, min(2.5 * WAIT_W, room - WING_W - n * shaft_w - 40))
        width = wait_w + n * shaft_w + WING_W
        left = b.left + LABEL_W + max(0, (room - width) / 2)
        return left, wait_w, shaft_w

    def shaft_rect(self, area, index):
        b = self._building(area)
        left, wait_w, width = self._layout(area)
        return pygame.Rect(int(left + wait_w + index * width + 6), b.top, int(width - 12), b.height)

    def _walls(self, area):
        b = self._building(area)
        left, wait_w, width = self._layout(area)
        return pygame.Rect(int(left), b.top, int(wait_w + width * len(self.elevators) + WING_W),
                           b.height)

    def car_rect(self, area, elevator_id, t):
        index = [e["id"] for e in self.elevators].index(elevator_id)
        shaft = self.shaft_rect(area, index)
        h = max(6, int(self.floor_height(area) * 0.86))
        y = self.floor_y(area, self.timeline.elevator_position(elevator_id, t))
        return pygame.Rect(shaft.left + 4, int(round(y - h / 2)), shaft.width - 8, h)

    def badge_center(self, area, floor):
        """The middle of the lobby where people wait on `floor`."""
        left, wait_w, _ = self._layout(area)
        return (int(left + wait_w / 2), int(self.floor_y(area, floor)))

    # --- drawing --------------------------------------------------------------------------
    def draw(self, surface, area, t):
        fh = self.floor_height(area)
        ground_y = int(self.floor_y(area, self.ground) + fh / 2)
        self._sky_and_ground(surface, area, ground_y)
        walls = self._walls(area)
        self._facade(surface, area, walls, ground_y)
        self._panel(surface, area, t)
        label_size = max(12, min(20, int(fh * 0.9)))
        for floor in range(self.low, self.high + 1):
            y = self.floor_y(area, floor)
            text(surface, str(floor), (walls.left - 8, y), label_size, INK_2, anchor="midright")
            self._people(surface, area, floor, self.timeline.waiting_at(floor, t))
        for i, e in enumerate(self.elevators):
            self._shaft(surface, area, i, e, t)

    def _sky_and_ground(self, surface, area, ground_y):
        top = area.top
        for y in range(top, ground_y, 4):  # a soft vertical gradient
            k = (y - top) / max(1, ground_y - top)
            color = [int(a + (b - a) * k) for a, b in zip(SKY_TOP, SKY_BOTTOM)]
            pygame.draw.rect(surface, color, (area.left, y, area.width, 4))
        pygame.draw.rect(surface, EARTH, (area.left, ground_y, area.width, area.bottom - ground_y))
        pygame.draw.rect(surface, GRASS, (area.left, ground_y - 3, area.width, 6))

    def _facade(self, surface, area, walls, ground_y):
        fh = self.floor_height(area)
        pygame.draw.rect(surface, WALL, walls)
        if ground_y < walls.bottom:
            pygame.draw.rect(surface, WALL_BASEMENT,
                             (walls.left, ground_y, walls.width, walls.bottom - ground_y))
        # roof: parapet over the whole building, the machine room over the shafts
        pygame.draw.rect(surface, ROOF, (walls.left - 6, walls.top - 8, walls.width + 12, 8))
        first, last = self.shaft_rect(area, 0), self.shaft_rect(area, len(self.elevators) - 1)
        room = pygame.Rect(first.left - 6, walls.top - ROOF_H + 6, last.right - first.left + 12,
                           ROOF_H - 14)
        pygame.draw.rect(surface, MACHINE_ROOM, room, border_top_left_radius=3,
                         border_top_right_radius=3)
        wing = pygame.Rect(walls.right - WING_W, walls.top, WING_W, walls.height)
        for floor in range(self.low, self.high + 1):
            y = self.floor_y(area, floor)
            slab = int(y + fh / 2)
            pygame.draw.line(surface, SLAB, (walls.left, slab), (walls.right - 1, slab), 3)
            if floor >= self.ground and fh >= 10:  # windows above ground
                h = int(fh * 0.5)
                for k in range(2):
                    w = (WING_W - 30) // 2
                    rect = pygame.Rect(wing.left + 10 + k * (w + 10), int(y - h / 2) - 1, w, h)
                    pygame.draw.rect(surface, WINDOW, rect)
                    pygame.draw.rect(surface, WINDOW_FRAME, rect, 1)
        pygame.draw.rect(surface, SLAB, walls, 2)

    def _people(self, surface, area, floor, count):
        if not count:
            return
        fh = self.floor_height(area)
        cx, cy = self.badge_center(area, floor)
        wait_w = int(self._layout(area)[1])
        feet = int(cy + fh / 2) - 2
        h = max(6, int(fh * 0.72))
        step = max(5, int(h * 0.42))
        lobby_left = cx - wait_w // 2 + 6
        fit = max(1, (wait_w - 34) // step)
        shown = min(count, fit)
        x = cx + wait_w // 2 - 8  # queue from the shaft side outwards
        for i in range(shown):
            px = x - i * step
            head = max(2, int(h * 0.16))
            body = pygame.Rect(px - max(2, int(h * 0.15)), feet - h + 2 * head, max(4, int(h * 0.3)),
                               h - 2 * head)
            pygame.draw.rect(surface, PERSON_COLORS[(floor * 7 + i) % len(PERSON_COLORS)], body,
                             border_radius=max(1, body.width // 2))
            pygame.draw.circle(surface, SKIN, (px, feet - h + head), head)
        if count > shown:
            text(surface, "+%d" % (count - shown), (lobby_left, cy), max(12, min(20, int(fh))),
                 INK, True, "midleft")
        elif count >= 1 and fh >= 14:
            text(surface, str(count), (lobby_left, cy), max(11, min(18, int(fh * 0.8))), INK_2,
                 True, "midleft")

    def _shaft(self, surface, area, index, elevator, t):
        shaft = self.shaft_rect(area, index)
        fh = self.floor_height(area)
        pygame.draw.rect(surface, SHAFT_DARK, shaft)
        for x in (shaft.left + 3, shaft.right - 4):  # guide rails
            pygame.draw.line(surface, RAIL, (x, shaft.top), (x, shaft.bottom - 1), 2)
        for floor in range(self.low, self.high + 1):
            y = self.floor_y(area, floor)
            top = int(y - fh * 0.42)
            if floor in self.served[elevator["id"]]:  # a landing door on the lobby side
                pygame.draw.rect(surface, LANDING, (shaft.left - 6, top, 6, int(fh * 0.84)))
            else:  # walled off: no door here, and the shaft is shaded as an express zone
                pygame.draw.rect(surface, WALL, (shaft.left - 6, top, 6, int(fh * 0.84)))
                pygame.draw.rect(surface, SHAFT_EXPRESS,
                                 (shaft.left + 6, int(y - fh / 2) + 2, shaft.width - 12, int(fh) - 3))
        self._indicator(surface, area, shaft, elevator, t)
        car = self.car_rect(area, elevator["id"], t)
        machine_y = self._building(area).top - ROOF_H + 10
        pygame.draw.line(surface, CABLE, (car.centerx, machine_y), (car.centerx, car.top), 2)
        self._cabin(surface, car, elevator, t)

    def _indicator(self, surface, area, shaft, elevator, t):
        """Like the display over real elevator doors: id, floor, direction, floors it stops at."""
        tl = self.timeline
        position = tl.elevator_position(elevator["id"], t)
        ahead = tl.elevator_position(elevator["id"], t + 0.25)
        y = area.top + 80
        label = "%s  %d" % (elevator["id"], round(position))
        r = text(surface, label, (shaft.centerx - 6, y), 24, INK, True, "midtop")
        if abs(ahead - position) > 1e-6:  # moving: an arrow
            x, cy, up = r.right + 9, r.centery, ahead > position
            points = [(x - 6, cy + 4), (x + 6, cy + 4), (x, cy - 6)] if up else \
                     [(x - 6, cy - 4), (x + 6, cy - 4), (x, cy + 6)]
            pygame.draw.polygon(surface, self.color, points)
        text(surface, "stops " + floors_summary(self.served[elevator["id"]]),
             (shaft.centerx, y + 22), 17, INK_2, anchor="midtop")

    def _cabin(self, surface, car, elevator, t):
        """A cabin: frame in the run's color, a lit inside, two sliding doors, persons / max."""
        tl = self.timeline
        frame = 3
        pygame.draw.rect(surface, self.color, car, border_radius=3)
        inner = car.inflate(-2 * frame, -2 * frame)
        pygame.draw.rect(surface, CABIN, inner)
        _, fraction = tl.door_state(elevator["id"], t)
        half = inner.width / 2
        panel = max(0, int(half * (1 - 0.85 * fraction)))
        if panel:
            left = pygame.Rect(inner.left, inner.top, panel, inner.height)
            right = pygame.Rect(inner.right - panel, inner.top, panel, inner.height)
            for door in (left, right):
                pygame.draw.rect(surface, DOOR, door)
            pygame.draw.line(surface, DOOR_EDGE, (left.right - 1, inner.top),
                             (left.right - 1, inner.bottom - 1))
            pygame.draw.line(surface, DOOR_EDGE, (right.left, inner.top),
                             (right.left, inner.bottom - 1))
        persons, limit = tl.onboard(elevator["id"], t), elevator["max_persons"]
        ink = FULL if persons >= limit else INK
        text(surface, "%d/%d" % (persons, limit), car.center, max(12, min(22, car.height - 2)),
             ink, True, "center")

    def _panel(self, surface, area, t):
        tl = self.timeline
        pygame.draw.rect(surface, SURFACE, (area.left, area.top, area.width, 74))
        x, y = area.left + 14, area.top + 10
        text(surface, self.name, (x, y), 30, INK, True)
        avg = tl.average_wait_by(t)
        lines = ["delivered %d / %d" % (tl.delivered_by(t), tl.passengers),
                 "waiting now %d" % sum(tl.waiting_at(f, t) for f in range(self.low, self.high + 1)),
                 "avg wait %s" % ("-" if avg is None else "%.1f s" % avg)]
        text(surface, "   ".join(lines), (x, y + 30), 22, INK_2)
        pygame.draw.line(surface, AXIS, (area.left, area.top + 74), (area.right, area.top + 74))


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
    text(surface, "x%g   space  arrows  R restart  esc" % speed, (size[0] - 14, bar.centery), 20,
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
