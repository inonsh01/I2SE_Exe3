"""Allow `python -m analysis` (the analyze command)."""
import sys

from analysis.cli import main

sys.exit(main())
