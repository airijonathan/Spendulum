import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spendulum.categorize import categorize  # noqa: E402
from spendulum.parsing import guess_mapping, normalize, read_raw  # noqa: E402
from spendulum.sample import SAMPLE_BUDGET_MONTH, SAMPLE_BUDGETS, SAMPLE_CSV_PATH  # noqa: E402
from spendulum.workspace import new_workspace  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str):
    """Read a fixture CSV through the real pipeline: raw -> guessed mapping -> normalized."""
    raw, info = read_raw((FIXTURES / name).read_bytes())
    mapping = guess_mapping(raw)
    df, skipped = normalize(raw, mapping, name)
    return df, mapping, skipped, info


@pytest.fixture
def sample():
    """(workspace, categorized transactions) for the bundled sample statement."""
    raw, _ = read_raw(SAMPLE_CSV_PATH.read_bytes())
    df, _ = normalize(raw, guess_mapping(raw), "sample")
    ws = new_workspace()
    ws["budgets"][SAMPLE_BUDGET_MONTH] = dict(SAMPLE_BUDGETS)
    return ws, categorize(df, ws["rules"], ws["overrides"], ws["categories"])
