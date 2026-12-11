"""ChemVision AI backend.  The repository root is put on sys.path so the independent
`presentation_service` and `ai` packages are importable from the API."""
import sys
from pathlib import Path

_ROOT = str(Path(__file__).resolve().parents[2])
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
