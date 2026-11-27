"""Run only the development truncation experiment; no blind evaluation calls."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aurum_market.truncation import main

if __name__ == "__main__":
    main()
