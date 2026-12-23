"""Live frame: the replay's building on the left, the ESP panel on the right, a time bar below
(013 US1, US2). Drawing only; the window loop is in live.app."""
import pygame

from gui.view import (AXIS, BAR_H, CAR_COLORS, FULL, GRID, INK, INK_2, PAGE, SURFACE, BuildingView,
                      text)
from live import feed as states

PANEL_W = 380
CHART_N = 60  # response times in the chart
GOOD, BUSY = (0x2E, 0x9E, 0x5B), (0xE0, 0x9B, 0x22)
STATE_COLORS = {states.RUNNING: GOOD, states.WAITING: BUSY, states.FINISHED: INK_2,
                states.PAUSED: INK_2, states.CONNECTING: BUSY, states.STOPPED: FULL,
                states.ABORTED: FULL}


def display_time(clock_t, feed, timeline):
    """The time to draw: never past what the simulation has handled, nor past the end."""
    if feed.end_time is None:
        return min(clock_t, feed.horizon)
    return min(clock_t, timeline.duration)


def ms_text(ms):
    return "%.1f ms" % ms if ms < 10 else "%.0f ms" % ms


def decision_lines(feed, count, t=float("inf")):
    """[(text, failed), ...] for the latest `count` decisions up to t, newest first."""
    lines = []
    for d in reversed(feed.decisions_by(t)[-count:]):
        head = "%s  %d -> %d" % (d.request_id, d.src, d.dst)
        if d.elevator_id is None:
            lines.append(("%s  %s" % (head, d.reason), True))
        else:
            lines.append(("%s  %s  %s" % (head, d.elevator_id, ms_text(d.ms)), False))
    return lines


def _panel(surface, rect, feed, t, address, paused):
    pygame.draw.rect(surface, SURFACE, rect)
    pygame.draw.line(surface, AXIS, rect.topleft, rect.bottomleft)
    x, y, w = rect.left + 18, rect.top + 14, rect.width - 36
    text(surface, "ESP32", (x, y), 32, INK, True)
    text(surface, address, (x + 92, y + 8), 22, INK_2)
    y += 40
    state = feed.state
    if state == states.FINISHED and feed.end_time is not None and t < feed.end_time:
        state = states.RUNNING  # a frame from the middle of a finished run
    if paused and state in (states.RUNNING, states.WAITING):
        state = states.PAUSED
    decisions = feed.decisions_by(t)
    pygame.draw.circle(surface, STATE_COLORS.get(state, INK_2), (x + 7, y + 9), 7)
    note = " - " + feed.note if feed.note and state == feed.state else ""
    text(surface, state + note, (x + 22, y), 22, INK)
    y += 32
    answered = [d.ms for d in decisions if d.elevator_id is not None]
    failed = len(decisions) - len(answered)
    text(surface, "decisions %d   failed %d" % (len(decisions), failed), (x, y), 22,
         FULL if failed else INK)
    y += 26
    if answered:
        text(surface, "response avg %s   max %s" % (ms_text(sum(answered) / len(answered)),
                                                    ms_text(max(answered))), (x, y), 22, INK_2)
    y += 34

    # the latest response times; failures are full-height red bars
    chart = pygame.Rect(x, y, w, 70)
    pygame.draw.rect(surface, PAGE, chart)
    recent = decisions[-CHART_N:]
    top = max([300.0] + [d.ms for d in recent if d.elevator_id is not None])
    bar_w = chart.width / CHART_N
    for i, d in enumerate(recent):
        h = chart.height if d.elevator_id is None else max(2, chart.height * d.ms / top)
        pygame.draw.rect(surface, FULL if d.elevator_id is None else INK_2,
                         (chart.left + i * bar_w, chart.bottom - h, max(1, bar_w - 1), h))
    limit_y = chart.bottom - chart.height * 300.0 / top
    pygame.draw.line(surface, GRID, (chart.left, limit_y), (chart.right, limit_y))
    text(surface, "300 ms", (chart.right - 2, limit_y - 2), 16, INK_2, anchor="bottomright")
    y = chart.bottom + 18

    text(surface, "latest decisions", (x, y), 20, INK_2, True)
    y += 24
    rows = max(0, (rect.bottom - 12 - y) // 22)
    for line, bad in decision_lines(feed, rows, t):
        while bad and pygame.font.Font(None, 21).size(line)[0] > w and len(line) > 4:
            line = line[:-2]  # long failure reasons are cut to the panel
        text(surface, line, (x, y), 21, FULL if bad else INK)
        y += 22


def _bar(surface, size, t, feed, speed, paused):
    """The time bar between its two labels; returns (bar, left label, right label) rects."""
    pygame.draw.rect(surface, PAGE, (0, size[1] - BAR_H, size[0], BAR_H))
    middle = size[1] - BAR_H + 20
    left = text(surface, "%s  live  %.1f s" % ("||" if paused else ">", t), (14, middle), 22, INK,
                anchor="midleft")
    right = text(surface, "x%g   space pause   up/down speed   esc" % speed,
                 (size[0] - 14, middle), 20, INK_2, anchor="midright")
    bar = pygame.Rect(left.right + 24, middle - 6, max(0, right.left - left.right - 48), 12)
    pygame.draw.rect(surface, GRID, bar, border_radius=6)
    share = min(1.0, t / feed.last_request_s) if feed.last_request_s else 1.0
    pygame.draw.rect(surface, INK_2, (bar.left, bar.top, int(bar.width * share), bar.height),
                     border_radius=6)
    return bar, left, right


def render_live_frame(timeline, feed, t, size, speed, address, paused, surface=None):
    if surface is None:
        surface = pygame.Surface(size)
    surface.fill(PAGE)
    building = pygame.Rect(0, 0, size[0] - PANEL_W, size[1] - BAR_H)
    BuildingView("live", timeline, CAR_COLORS[0]).draw(surface, building, t)
    _panel(surface, pygame.Rect(size[0] - PANEL_W, 0, PANEL_W, size[1] - BAR_H), feed, t, address,
           paused)
    _bar(surface, size, t, feed, speed, paused)
    return surface
