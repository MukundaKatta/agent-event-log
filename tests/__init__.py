"""Test package for agent_event_log.

Ensures the ``src/`` layout package is importable when the suite is run via
``python -m unittest discover -s tests`` without an editable install.
"""

from __future__ import annotations

import os
import sys

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
