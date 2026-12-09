"""The `replay` command (contracts/cli.md): play a finished run, or save one frame as PNG."""
import argparse
import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from contract_io import ContractError
from gui.controller import SPEEDS
from gui.source import FileEventSource
from gui.timeline import ReplayTimeline

FRAME = (1280, 720)


def _parser():
    parser = argparse.ArgumentParser(prog="replay",
                                     description="Replay a simulation run from its files.")
    parser.add_argument("--config", required=True, help="contract config file")
    parser.add_argument("--output", required=True, help="output.csv of the run")
    parser.add_argument("--compare", metavar="OUTPUT2", help="a second run, shown side by side")
    parser.add_argument("--speed", type=float, default=10,
                        help="starting speed: %s (default 10)" % ", ".join("%g" % s for s in SPEEDS))
    parser.add_argument("--screenshot", metavar="PNG", help="save the frame at --at and exit")
    parser.add_argument("--at", type=float, metavar="T", help="time of the screenshot (default 0)")
    return parser


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    if args.speed not in SPEEDS:
        parser.error("argument --speed: must be one of %s" % ", ".join("%g" % s for s in SPEEDS))
    if args.at is not None and not args.screenshot:
        parser.error("--at needs --screenshot")
    try:
        sources = [FileEventSource(args.config, args.output)]
        if args.compare:
            sources.append(FileEventSource(args.config, args.compare))
    except (ContractError, OSError) as e:
        parser.error(str(e))
    runs = [(s.name, ReplayTimeline(s.config(), s.rows())) for s in sources]
    if len(runs) == 2 and runs[0][0] == runs[1][0]:
        runs[1] = (runs[1][0] + "-2", runs[1][1])

    if args.screenshot:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")  # no window needed
        import pygame

        from gui.view import render_frame
        pygame.init()
        pygame.image.save(render_frame(runs, args.at or 0.0, FRAME, args.speed), args.screenshot)
        pygame.quit()
        print("wrote %s" % args.screenshot)
        return 0

    from gui.app import run
    run(runs, args.speed if args.speed != int(args.speed) else int(args.speed))
    return 0
