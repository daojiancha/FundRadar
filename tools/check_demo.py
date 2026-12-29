"""Independent fixture check. No application imports or third-party modules."""

import csv
import json
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "examples/demo"
read = lambda name: (root / name).read_text(encoding="utf-8")
cfg = json.loads(read("config.json"))
expected = json.loads(read("expected.json"))
now = datetime.fromisoformat(expected["as_of"])
start = now - timedelta(hours=expected["hours"])
rows = list(csv.DictReader(read(cfg["holdings"]).splitlines()))
index = defaultdict(dict)
for fund in cfg["watch"]["funds"]:
    known = [
        r
        for r in rows
        if r["fund_id"] == fund and datetime.fromisoformat(r["disclosed_at"]) <= now
    ]

    def version(row):
        return row["period_end"], datetime.fromisoformat(row["disclosed_at"])

    latest = max(map(version, known))
    for row in known:
        if version(row) == latest:
            index[row["stock_id"]][fund] = row["weight_pct"]

items = [json.loads(line) for line in read(cfg["sources"][0]["path"]).splitlines()]
window = [r for r in items if start <= datetime.fromisoformat(r["published_at"]) < now]
unique = {r["id"]: r for r in window}
stocks = cfg["watch"]["stocks"]
hits = [r for r in unique.values() if r["stock_id"] in index or r["stock_id"] in stocks]


def priority(row):
    title = row["title"]
    return (
        0 if "更正" in title or "问询" in title else 1,
        row["stock_id"] not in stocks,
        -len(index[row["stock_id"]]),
        -datetime.fromisoformat(row["published_at"]).timestamp(),
    )


hits.sort(key=priority)
result = {
    "as_of": now.isoformat(),
    "hours": 24,
    "input": len(items),
    "outside_window": len(items) - len(window),
    "duplicate": len(window) - len(unique),
    "unmatched": len(unique) - len(hits),
    "ordered_ids": [r["id"] for r in hits],
    "direct": [r["id"] for r in hits if r["stock_id"] in stocks],
    "funds_by_event": {r["id"]: sorted(index[r["stock_id"]]) for r in hits},
    "overlap": {s: fs for s, fs in index.items() if len(fs) > 1},
    "title_only": [r["id"] for r in hits if not r.get("body")],
}
if result != expected:
    raise SystemExit(f"Fixture mismatch: {result!r}")
print("PASS: demo inputs match expected.json (fixture only)")
