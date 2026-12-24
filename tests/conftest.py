import shutil
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample():
    return FIXTURES / "sample.dwg"


@pytest.fixture
def blocks():
    return FIXTURES / "blocks.dwg"


@pytest.fixture
def place(tmp_path):
    """Copy a drawing to a path below the test folder."""

    def copy(source: Path, target: str) -> Path:
        path = tmp_path / target
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, path)
        return path

    return copy


@pytest.fixture(scope="session")
def corpus():
    folder = Path(__file__).parent / "corpus"
    if not folder.is_dir():
        pytest.skip("run tests/fetch_corpus.py first")
    return folder
