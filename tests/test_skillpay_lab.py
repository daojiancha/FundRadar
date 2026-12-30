import runpy
from pathlib import Path

import pytest


def lab():
    return runpy.run_path(
        str(Path(__file__).resolve().parents[1] / "tools/skillpay_lab.py")
    )


def test_only_simulated_confirmed_orders(tmp_path):
    demo = lab()
    dispatch = demo["dispatch"]
    path = tmp_path / "demo.sqlite3"
    for state in ("pending", "cancelled", "expired"):
        assert dispatch(path, "test-" + state, state, 1)["status"] == "blocked"
    with pytest.raises(ValueError):
        dispatch(path, "test-A", "confirmed", 10)
    first = dispatch(path, "test-A", "confirmed", 1)
    assert first["fictional"] and not first["reused"]
    assert first["event_count"] == 3
    assert dispatch(path, "test-A", "confirmed", 1)["reused"]
    assert dispatch(path, "test-A", "refunded", 1)["status"] == "blocked"
    assert dispatch(path, "test-A", "confirmed", 1)["status"] == "blocked"


def test_reject_live_orders(tmp_path):
    dispatch = lab()["dispatch"]
    with pytest.raises(ValueError):
        dispatch(tmp_path / "lab.db", "real-order", "confirmed", 1)
    assert not list(tmp_path.iterdir())
