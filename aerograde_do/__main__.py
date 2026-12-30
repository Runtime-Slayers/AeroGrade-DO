"""Allow execution via `python -m aerograde_do`."""

from __future__ import annotations

import sys

from aerograde_do.cli import main

if __name__ == "__main__":
    sys.exit(main())
