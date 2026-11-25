import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def fixture_path(name):
    return ROOT / "tests" / "fixtures" / name


def _load_fixture(name):
    with fixture_path(name).open("r", encoding="utf-8") as handle:
        return json.load(handle)


class _FakeClient:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def query(self, statements, cache_label="overpass"):
        self.calls.append((statements, cache_label))
        return self.payload


@pytest.fixture
def load_fixture():
    return _load_fixture


@pytest.fixture
def FakeClient():
    return _FakeClient
