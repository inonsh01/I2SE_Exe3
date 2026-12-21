"""The `live` command (013 FR-001): run a simulation against an algorithm server (normally the
ESP32) and watch it as it happens. Same inputs, files and exit codes as `simulate`."""
import argparse
import os
import sys

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from contract_io import ContractError, load_config, read_requests  # noqa: E402
from gui.controller import SPEEDS  # noqa: E402
from live.clock import LiveClock  # noqa: E402
from live.feed import LiveFeed  # noqa: E402
from live.simulation import LiveSimulation  # noqa: E402
from simulator.links import TcpAlgorithmLink, parse_address  # noqa: E402

FRAME = (1280, 760)
UNPACED = 1e9  # --screenshot: run as fast as simulate


def _parser():
    parser = argparse.ArgumentParser(
        prog="live", description="Run a simulation against an algorithm server (normally the "
                                 "ESP32) and watch it live.")
    parser.add_argument("--config", required=True, help="contract config file")
    parser.add_argument("--requests", required=True, help="contract requests.csv")
    parser.add_argument("--algo", required=True, metavar="HOST:PORT",
                        help="address of the algorithm, e.g. 192.168.4.1:5000 for the ESP32")
    parser.add_argument("--speed", type=float, default=10,
                        help="simulated seconds per real second: %s (default 10)"
                             % ", ".join("%g" % s for s in SPEEDS))
    parser.add_argument("--out", default="output.csv", help="output file (default output.csv)")
    parser.add_argument("--errors", default="errors.log", help="failed requests (default errors.log)")
    parser.add_argument("--screenshot", metavar="PNG",
                        help="run without pacing or window, save the frame at --at, and exit")
    parser.add_argument("--at", type=float, metavar="T", help="time of the screenshot (default: the end)")
    return parser


def _error(message):
    print("live: error: " + message, file=sys.stderr)


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    if args.speed not in SPEEDS:
        parser.error("argument --speed: must be one of %s" % ", ".join("%g" % s for s in SPEEDS))
    if args.at is not None and not args.screenshot:
        parser.error("--at needs --screenshot")
    try:
        host, port = parse_address(args.algo)
    except ValueError as e:
        parser.error("argument --algo: %s" % e)
    try:
        config = load_config(args.config)
        requests = read_requests(args.requests, config)
    except (ContractError, OSError) as e:
        parser.error(str(e))
    try:
        link = TcpAlgorithmLink(host, port)
    except OSError as e:
        _error("cannot connect to %s:%d (%s)" % (host, port, e.strerror or e))
        return 1

    address = "%s:%d" % (host, port)
    speed = args.speed if args.speed != int(args.speed) else int(args.speed)
    clock = LiveClock(UNPACED if args.screenshot else speed)
    feed = LiveFeed(config, requests)
    sim = LiveSimulation(config, requests, link, args.out, args.errors, clock, feed)
    try:
        if args.screenshot:
            _screenshot(sim, feed, address, speed, args)
        else:
            from live.app import run
            run(sim, link, feed, clock, address)
    finally:
        link.close()
    for line in sim.result.summary_lines():
        if not line.startswith("run aborted"):
            print(line)
    print("wrote %s and %s" % (args.out, args.errors))
    if sim.result.aborted:
        _error("run aborted: " + sim.result.aborted)
        return 1
    return 0


def _screenshot(sim, feed, address, speed, args):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame

    from live.timeline import LiveTimeline
    from live.view import render_live_frame
    sim.run()
    timeline = LiveTimeline(feed)
    t = timeline.duration if args.at is None else min(args.at, timeline.duration)
    pygame.init()
    pygame.image.save(render_live_frame(timeline, feed, t, FRAME, speed, address, False),
                      args.screenshot)
    pygame.quit()
    print("wrote %s" % args.screenshot)
