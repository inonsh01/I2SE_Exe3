"""The `simulate` command (contracts/cli.md, research R9).

Inputs are checked before connecting; exit codes: 0 completed, 1 cannot connect or aborted,
2 invalid options or files.
"""
import argparse
import sys

from contract_io import ContractError, load_config, read_requests
from simulator.links import TcpAlgorithmLink, parse_address
from simulator.simulation import Simulation


def _parser():
    parser = argparse.ArgumentParser(
        prog="simulate",
        description="Simulate a contract requests.csv against an algorithm server over TCP.",
    )
    parser.add_argument("--config", required=True, help="contract config file")
    parser.add_argument("--requests", required=True, help="contract requests.csv")
    parser.add_argument("--algo", required=True, metavar="HOST:PORT",
                        help="address of a contract-compliant algorithm server")
    parser.add_argument("--out", default="output.csv", help="output file (default output.csv)")
    parser.add_argument("--errors", default="errors.log", help="failed requests (default errors.log)")
    return parser


def _error(message):
    print("simulate: error: " + message, file=sys.stderr)


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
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
    try:
        result = Simulation(config, requests, link, args.out, args.errors).run()
    finally:
        link.close()
    for line in result.summary_lines():
        if not line.startswith("run aborted"):
            print(line)
    print("wrote %s and %s" % (args.out, args.errors))
    if result.aborted:
        _error("run aborted: " + result.aborted)
        return 1
    return 0
