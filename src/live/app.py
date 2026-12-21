"""The live window: the simulation in a worker thread, drawing in the main thread (013 research
R3). Checked by hand, like the replay window."""
import socket
import threading

import pygame

from gui.controller import SPEEDS
from live.timeline import LiveTimeline
from live.view import display_time, render_live_frame

WINDOW = (1280, 760)
FPS = 60


def _step_speed(speed, direction):
    i = SPEEDS.index(speed) + direction if speed in SPEEDS else SPEEDS.index(10)
    return SPEEDS[max(0, min(len(SPEEDS) - 1, i))]


def stop(sim, link, worker):
    """Stop the run and unblock a worker waiting on the socket (closing alone may not wake it)."""
    sim.stopped = lambda: True
    sock = getattr(link, "sock", None)
    if sock is not None:
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
    worker.join(timeout=2.0)


def run(sim, link, feed, clock, address):
    worker = threading.Thread(target=sim.run, name="simulation", daemon=True)
    pygame.init()
    screen = pygame.display.set_mode(WINDOW, pygame.RESIZABLE)
    pygame.display.set_caption("Smart elevator live: algorithm at " + address)
    timeline = LiveTimeline(feed)
    frames = pygame.time.Clock()
    worker.start()
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif event.key == pygame.K_SPACE:
                    clock.toggle()
                elif event.key in (pygame.K_UP, pygame.K_DOWN):
                    clock.set_speed(_step_speed(clock.speed, 1 if event.key == pygame.K_UP else -1))
        t = display_time(clock.now(), feed, timeline)
        render_live_frame(timeline, feed, t, screen.get_size(), clock.speed, address, clock.paused,
                          screen)
        pygame.display.flip()
        frames.tick(FPS)
    if worker.is_alive():
        stop(sim, link, worker)
    pygame.quit()
