from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from agent.data.asof import AsOfView
from agent.data.store import DataStore

DATASET_DIR = Path(__file__).resolve().parent.parent.parent / "dataset"


@pytest.fixture(scope="session")
def store() -> DataStore:
    if not DATASET_DIR.is_dir():
        pytest.skip(f"dataset not found at {DATASET_DIR}")
    return DataStore(DATASET_DIR)


@pytest.fixture
def view_for(store: DataStore):
    """Build a view for a request, optionally with a different cutoff."""
    def make(case_id: str, as_of: str | None = None, **kwargs) -> AsOfView:
        req = store.requests[case_id]
        if as_of is not None:
            req = req.model_copy(update={"as_of": date.fromisoformat(as_of)})
        return AsOfView(store, req, **kwargs)
    return make


@pytest.fixture
def ctx_for(store: DataStore):
    """Build a CaseContext for a request, optionally with facts and a different cutoff."""
    from agent.context import CaseContext

    def make(case_id: str, facts=None, as_of: str | None = None, **request_updates) -> CaseContext:
        req = store.requests[case_id]
        if as_of is not None:
            request_updates["as_of"] = date.fromisoformat(as_of)
        if request_updates:
            req = req.model_copy(update=request_updates)
        return CaseContext.build(store, req, facts)
    return make


@pytest.fixture(scope="session")
def gold() -> dict[str, dict[str, str]]:
    import csv
    with (DATASET_DIR / "sample_output.csv").open(encoding="utf-8", newline="") as fh:
        return {r["case_id"]: r for r in csv.DictReader(fh)}
