"""The replay window: event loop, keys and mouse (contracts/cli.md). Checked by hand."""
import pygame

from gui.controller import ReplayController
from gui.view import progress_rect, render_frame

WINDOW = (1280, 760)
FPS = 60


def handle_key(controller, key, shift=False):
    """Apply one key to the controller; returns False to quit."""
    if key in (pygame.K_ESCAPE, pygame.K_q):
        return False
    step = 60 if shift else 10
    actions = {pygame.K_SPACE: controller.toggle, pygame.K_HOME: controller.restart,
               pygame.K_r: controller.restart,  # Mac keyboards have no Home key
               pygame.K_UP: controller.faster, pygame.K_DOWN: controller.slower,
               pygame.K_RIGHT: lambda: controller.jump(step),
               pygame.K_LEFT: lambda: controller.jump(-step)}
    if key in actions:
        actions[key]()
    return True


def handle_click(controller, pos, size):
    bar = progress_rect(size).inflate(0, 16)
    if bar.collidepoint(pos):
        controller.seek_fraction((pos[0] - bar.left) / bar.width)


def run(runs, speed=10):
    """runs = [(name, timeline), ...]; plays until the window is closed."""
    pygame.init()
    screen = pygame.display.set_mode(WINDOW, pygame.RESIZABLE)
    pygame.display.set_caption("Smart elevator replay: " + " vs ".join(n for n, _ in runs))
    controller = ReplayController(max(tl.duration for _, tl in runs), speed)
    clock = pygame.time.Clock()
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                running = handle_key(controller, event.key, bool(event.mod & pygame.KMOD_SHIFT))
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                handle_click(controller, event.pos, screen.get_size())
        t = controller.tick(clock.tick(FPS) / 1000.0)
        render_frame(runs, t, screen.get_size(), controller.speed, controller.playing, screen)
        pygame.display.flip()
    pygame.quit()
