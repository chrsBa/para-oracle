"""Track validation: compare Para-Oracle's launch-site proposals with the flights pilots actually logged.

The method is in evaluation/track-validation/README.md. Run `uv run python -m para_oracle.trackval --help`.
"""

from ..settings import REPO_ROOT

DATA_DIR = REPO_ROOT / "evaluation" / "track-validation"
