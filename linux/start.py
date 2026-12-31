"""Starts the installed program on Linux. Python runs this with -I, so nothing from the person's own Python folders gets in, and the
programs that this one starts keep the settings they would have had without it."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from eadh.__main__ import main  # noqa: E402

sys.exit(main())
