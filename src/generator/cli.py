"""The `generate` command (contracts/cli.md, research R6).

Everything is checked before the file is written, so a failed run leaves no file (FR-015).
"""
import argparse

from contract_io import ContractError, load_config, write_requests
from generator.generator import RequestGenerator
from generator.patterns import PATTERNS


def _parser():
    parser = argparse.ArgumentParser(
        prog="generate",
        description="Generate a contract requests.csv from a contract config.json.",
    )
    parser.add_argument("--config", required=True, help="contract config file")
    parser.add_argument("--duration", type=float, default=3600.0,
                        help="seconds of traffic to generate (default 3600)")
    parser.add_argument("--pattern", help="up_peak, down_peak, lunch or interfloor "
                        "(default: from metadata.building_type)")
    parser.add_argument("--rate", type=float,
                        help="requests per minute (default: from occupants and the pattern)")
    parser.add_argument("--out", default="requests.csv", help="output file (default requests.csv)")
    return parser


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    if args.pattern is not None and args.pattern not in PATTERNS:
        parser.error(f"argument --pattern: unknown pattern {args.pattern!r} "
                     f"(choose from {', '.join(sorted(PATTERNS))})")
    if args.duration < 0:
        parser.error(f"argument --duration: must be 0 or more, got {args.duration:g}")
    if args.rate is not None and args.rate <= 0:
        parser.error(f"argument --rate: must be more than 0, got {args.rate:g}")
    try:
        config = load_config(args.config)
        pattern = PATTERNS[args.pattern] if args.pattern is not None else None
        generator = RequestGenerator(config, pattern=pattern, duration_s=args.duration,
                                     rate_per_min=args.rate)
        requests = generator.generate()
        write_requests(args.out, requests)
    except (ContractError, ValueError, OSError) as e:
        parser.error(str(e))
    print(f"wrote {len(requests)} requests to {args.out} "
          f"(pattern {generator.pattern.name}, {generator.rate_per_min:g}/min, "
          f"{args.duration:g} s, seed {config['seed']})")
    return 0
