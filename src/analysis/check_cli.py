"""The `check-run` command (contracts/cli.md): the nine invariants of a run (T2, D21)."""
import argparse
import sys

from analysis.checker import FAIL, NOT_CHECKED, PASS, check_run
from contract_io import ContractError, load_config, read_requests


def _parser():
    parser = argparse.ArgumentParser(
        prog="check-run", description="Check a run's files against the nine invariants (T2).")
    parser.add_argument("--config", required=True, help="contract config file")
    parser.add_argument("--requests", required=True, help="contract requests.csv")
    parser.add_argument("--output", required=True, help="output.csv of the run")
    parser.add_argument("--errors", help="errors.log of the run (failed requests)")
    return parser


def format_report(report):
    lines = []
    for r in report.results:
        if r.status == PASS:
            lines.append("PASS  %d %s" % (r.number, r.name))
        elif r.status == NOT_CHECKED:
            lines.append("--    %d %s (not checked: %s)" % (r.number, r.name, r.note))
        else:
            lines.append("FAIL  %d %s (%d)" % (r.number, r.name, len(r.violations)))
            lines.extend("        " + v for v in r.examples)
    lines.extend("warning: " + w for w in report.warnings)
    failed = sum(1 for r in report.results if r.status == FAIL)
    lines.append("all checked rules pass" if not failed
                 else "%d rule%s failed" % (failed, "" if failed == 1 else "s"))
    return "\n".join(lines)


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        requests = read_requests(args.requests, config)
        report = check_run(config, requests, args.output, args.errors)
    except (ContractError, OSError) as e:
        parser.error(str(e))
    print(format_report(report))
    sys.stdout.flush()
    return 0 if report.ok else 1
