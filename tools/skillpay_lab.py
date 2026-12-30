"""Offline fulfillment experiment. No SkillPay API, secrets, network or money.

A simulated receipt is trusted ONLY in this disposable lab. Do not expose this
function over HTTP, or use caller-provided state as proof of payment.
"""

import json
import re
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from fundradar.cli import bundled_config
from fundradar.pipeline import demo


def dispatch(path, order, state, units):
    if (
        not re.fullmatch("test-[A-Za-z0-9]{1,32}", order)
        or type(units) is not int
        or units != 1
    ):
        raise ValueError("Expected a test receipt for one fictional unit")
    blocked = {"fictional": True, "status": "blocked"}
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS simulation (receipt TEXT PRIMARY KEY, payload TEXT)"
        )
        db.execute("BEGIN IMMEDIATE")
        if state in ("refunded", "expired", "cancelled"):
            db.execute("INSERT OR REPLACE INTO simulation VALUES (?,NULL)", (order,))
        if state != "confirmed":
            return blocked
        cached = db.execute(
            "SELECT payload FROM simulation WHERE receipt=?", (order,)
        ).fetchone()
        if cached:
            return json.loads(cached[0]) | {"reused": True} if cached[0] else blocked
        sample = demo(bundled_config())
        result = {
            "fictional": True,
            "status": "fulfilled",
            "reused": False,
            "event_count": len(sample.events),
        }
        db.execute("INSERT INTO simulation VALUES (?,?)", (order, json.dumps(result)))
        return result


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        for option in ["pending", "confirmed", "confirmed", "refunded", "confirmed"]:
            print(option, dispatch(Path(tmp) / "simulation.db", "test-1", option, 1))
