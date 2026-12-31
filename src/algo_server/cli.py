"""The `algo-server` command (contracts/cli.md, research R5)."""
import argparse
import sys

from algo_server.server import TcpAlgorithmServer, describe, make_allocator
from elevator_core.allocation import ALGORITHMS


def _parser():
    parser = argparse.ArgumentParser(
        prog="algo-server",
        description="Serve elevator assignments over TCP, one contract JSON message per line.",
    )
    parser.add_argument("--host", default="0.0.0.0", help="address to listen on (default 0.0.0.0)")
    parser.add_argument("--port", type=int, default=5000, help="port (default 5000, 0 = any free port)")
    parser.add_argument("--algo", choices=sorted(ALGORITHMS), default="smart",
                        help="allocation algorithm (default smart)")
    parser.add_argument("--no-priority", action="store_true",
                        help="smart only: turn off the priority for long waits (A2)")
    parser.add_argument("--no-capacity", action="store_true",
                        help="smart only: ignore passengers left behind by a full elevator (A3)")
    parser.add_argument("--learn", type=float, default=0.0, metavar="WEIGHT",
                        help="smart only: weigh where recent requests came from (D26, default 0 = off)")
    return parser


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    use_priority, use_capacity = not args.no_priority, not args.no_capacity
    try:
        make_allocator(args.algo, use_priority, use_capacity, args.learn)  # check the choice once, up front
    except ValueError as e:
        parser.error(str(e))

    server = TcpAlgorithmServer(lambda: make_allocator(args.algo, use_priority, use_capacity, args.learn),
                                host=args.host, port=args.port)
    try:
        server.bind()
    except OSError as e:
        print("algo-server: error: cannot listen on %s:%d (%s)" % (args.host, args.port, e.strerror or e),
              file=sys.stderr)
        return 1
    host, port = server.address
    server.log("listening on %s:%d (%s)" % (host, port, describe(args.algo, use_priority, use_capacity, args.learn)))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.close()
    server.log("stopped")
    return 0
