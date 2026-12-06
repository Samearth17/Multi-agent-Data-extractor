"""Keep every test away from the application's data directory and API keys."""
import os
import tempfile

import pytest
from sqlalchemy import create_engine

_TEST_ROOT = tempfile.TemporaryDirectory(prefix="extractor-tests-")
os.environ["EXTRACTOR_DATA_DIR"] = _TEST_ROOT.name

from backend import db


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    test_engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(db, "DATA_DIR", str(data))
    monkeypatch.setattr(db, "engine", test_engine)
    yield data
    test_engine.dispose()
