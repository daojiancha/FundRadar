"""Local first-seen receipts, separate from successful remote deliveries."""

import sqlite3
from contextlib import closing
from hashlib import sha256

from .report import save


def publish(report, out, config):
    # Caller holds .run.lock. Never mark evidence seen on a failed report write.
    ns = sha256(str(config.resolve()).encode()).hexdigest()
    with closing(sqlite3.connect(out / "seen.sqlite3")) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS seen (scope TEXT, member TEXT, PRIMARY KEY(scope,member))"
        )
        fresh = []
        for event in report.events:
            keys = [(ns, k) for k in event.member_keys]
            if not any(
                db.execute(
                    "SELECT 1 FROM seen WHERE scope=? AND member=?", k
                ).fetchone()
                for k in keys
            ):
                fresh.append(event.event_key)
            db.executemany("INSERT OR IGNORE INTO seen VALUES (?,?)", keys)
        report.new_events = fresh
        return save(report, out)
