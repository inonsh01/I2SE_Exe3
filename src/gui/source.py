"""Event sources for the replay (D15, research R5).

The replay timeline is built from an EventSource. The live view (D25) does not use one: its
LiveTimeline answers the same queries, so the drawing code is shared.
"""
from pathlib import Path

from contract_io import load_config, read_output


class EventSource:
    """Interface: the building config and the run's output rows."""

    name = "run"

    def config(self):
        raise NotImplementedError

    def rows(self):
        raise NotImplementedError


class FileEventSource(EventSource):
    """A finished run: contract config.json + output.csv (validated; ContractError if invalid)."""

    def __init__(self, config_path, output_path):
        self._config = load_config(config_path)
        self._rows = read_output(output_path)
        self.name = Path(output_path).stem

    def config(self):
        return self._config

    def rows(self):
        return list(self._rows)
