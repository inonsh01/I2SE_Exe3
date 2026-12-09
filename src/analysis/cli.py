"""The `analyze` command (contracts/cli.md): metrics of a run, comparison, charts."""
import argparse

from analysis.run import RunData
from analysis.metrics import Metrics, format_metrics
from contract_io import ContractError


def _parser():
    parser = argparse.ArgumentParser(
        prog="analyze", description="Passenger metrics of a simulation run (output.csv).")
    parser.add_argument("--config", required=True, help="contract config file")
    parser.add_argument("--output", required=True, help="output.csv of the run")
    parser.add_argument("--errors", help="errors.log of the run (failed requests)")
    parser.add_argument("--compare", metavar="OUTPUT2", help="a second run's output.csv")
    parser.add_argument("--compare-errors", metavar="ERRORS2", help="the second run's errors.log")
    parser.add_argument("--charts", metavar="FOLDER", help="save PNG charts in this folder")
    return parser


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        run = RunData.load(args.config, args.output, args.errors)
    except (ContractError, OSError) as e:
        parser.error(str(e))
    print(format_metrics(Metrics.compute(run), run.name))
    return 0
