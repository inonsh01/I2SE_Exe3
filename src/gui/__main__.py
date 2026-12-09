"""Allow `python -m gui` (the replay command)."""
import sys

from gui.cli import main

sys.exit(main())
