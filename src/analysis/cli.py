"""The `analyze` command (contracts/cli.md): metrics of a run, comparison, charts."""
import argparse
from pathlib import Path

from analysis.metrics import Metrics, format_comparison, format_metrics, same_passengers
from analysis.run import RunData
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
    if args.compare_errors and not args.compare:
        parser.error("--compare-errors needs --compare")
    try:
        runs = [RunData.load(args.config, args.output, args.errors)]
        if args.compare:
            runs.append(RunData.load(args.config, args.compare, args.compare_errors))
    except (ContractError, OSError) as e:
        parser.error(str(e))
    labelled = {}
    for run in runs:  # the same file name twice gets a suffix, so both columns show
        label = run.name if run.name not in labelled else run.name + "-2"
        labelled[label] = run

    if len(runs) == 1:
        print(format_metrics(Metrics.compute(runs[0]), runs[0].name))
    else:
        if not same_passengers(runs):
            print("warning: the runs do not contain the same passengers")
        print(format_comparison(labelled))

    if args.charts:
        from analysis.charts import SERIES, compare_bars, wait_histogram  # matplotlib only here
        folder = Path(args.charts)
        for k, (label, run) in enumerate(labelled.items()):
            path = wait_histogram(run, folder / ("%s-wait.png" % label), SERIES[k % len(SERIES)])
            print("wrote %s" % path)
        if len(runs) > 1:
            print("wrote %s" % compare_bars(labelled, folder / "compare.png"))
    return 0
