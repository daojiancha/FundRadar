"""Local batch receipts. The output directory lock serializes runs and resolution."""

import json
import re
import sqlite3
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

from .evidence import suspicious
from .models import Report, ReportEvent


class Ledger:
    def __init__(self, root: Path, config: Path):
        self.namespace = sha256(str(config.resolve()).encode()).hexdigest()
        self.db = sqlite3.connect(root / "delivery.sqlite3")
        self.db.execute("""CREATE TABLE IF NOT EXISTS delivery(
            config_namespace TEXT NOT NULL, channel TEXT NOT NULL, member_key TEXT NOT NULL,
            run_id TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('pending','unknown','failed','sent')),
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(config_namespace,channel,member_key))""")

        self.db.execute("""CREATE TABLE IF NOT EXISTS mirrors(
            config_namespace TEXT NOT NULL, member_key TEXT NOT NULL, group_id TEXT NOT NULL,
            PRIMARY KEY(config_namespace,member_key))""")
        self.db.execute(
            "CREATE INDEX IF NOT EXISTS mirror_groups ON mirrors(config_namespace,group_id)"
        )

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def _record(self, keys: list[str], run_id: str, status: str) -> None:
        with self.db:
            self.db.executemany(
                """INSERT INTO delivery(config_namespace,channel,member_key,run_id,status)
                VALUES(?,'feishu',?,?,?)
                ON CONFLICT(config_namespace,channel,member_key) DO UPDATE
                SET status=excluded.status,run_id=excluded.run_id,updated_at=CURRENT_TIMESTAMP
                WHERE delivery.status='failed'""",
                [(self.namespace, k, run_id, status) for k in keys],
            )

    def previous(self, keys: list[str]) -> tuple[str, str] | None:
        # Mirror sets can change on every run. Link keys independently of
        # receipts so merging two unresolved batches never loses either ID.
        ns = self.namespace
        with self.db:
            self.db.executemany(
                "INSERT OR IGNORE INTO mirrors VALUES(?,?,?)",
                [(ns, k, k) for k in keys],
            )
            groups = {
                self.db.execute(
                    "SELECT group_id FROM mirrors WHERE config_namespace=? AND member_key=?",
                    (ns, k),
                ).fetchone()[0]
                for k in keys
            }
            root = min(groups)
            self.db.executemany(
                "UPDATE mirrors SET group_id=? WHERE config_namespace=? AND group_id=?",
                [(root, ns, g) for g in groups - {root}],
            )
            row = self.db.execute(
                """SELECT status,run_id FROM delivery JOIN mirrors
                USING(config_namespace,member_key)
                WHERE config_namespace=? AND channel='feishu' AND group_id=? AND status!='failed'
                ORDER BY status='sent' DESC, run_id LIMIT 1""",
                (ns, root),
            ).fetchone()
        if row:
            self._record(keys, row[1], row[0])
        return row

    def unresolved(self) -> set[str]:
        return {
            r[0]
            for r in self.db.execute(
                """SELECT DISTINCT run_id FROM delivery
            WHERE config_namespace=? AND channel='feishu' AND status IN ('unknown','pending')""",
                (self.namespace,),
            )
        }

    def reserve(self, keys: list[str], run_id: str) -> None:
        self._record(keys, run_id, "pending")

    def finish(self, run_id: str, status: str) -> None:
        if status not in {"failed", "unknown", "sent"}:
            raise ValueError("投递状态无效")
        with self.db:
            cursor = self.db.execute(
                """UPDATE delivery SET status=?,updated_at=CURRENT_TIMESTAMP
                  WHERE config_namespace=? AND channel='feishu' AND run_id=? AND status IN ('pending','unknown')""",
                (status, self.namespace, run_id),
            )
            if not cursor.rowcount:
                raise ValueError("本配置下找不到该未决批次")

    def resolve(self, run_id: str, status: str) -> None:
        if status not in {"sent", "failed"}:
            raise ValueError("仅允许标记已送达或明确失败")
        self.finish(run_id, status)


def digest(events: list[ReportEvent], incomplete: bool) -> str:
    lines = [f"FundRadar · {len(events)} 条新公告"]
    if incomplete:
        lines.append("来源覆盖不完整，请查看本地报告。")
    for e in events[:3]:
        title = " ".join(e.title.split())[:120]
        title = re.sub(
            r"(?i)F\.[0-9]{6}|\d+(?:\.\d+)?\s*[%％]|https?://\S+|<[^>]*>", "…", title
        )
        lines.append("标题已过滤，请核对本地原文" if suspicious(e.title) else title)
        url = urlsplit(str(e.url))
        # Never forward signed/private query strings or subscription tokens.
        if (
            url.scheme == "https"
            and not url.query
            and not url.fragment
            and len(str(e.url)) <= 600
        ):
            lines.append(str(e.url))
    lines.append(f"其余 {max(len(events) - 3, 0)} 条及全部原文入口见本地日报。")
    return "\n".join(lines)


async def deliver(
    report: Report,
    config: Path,
    root: Path,
    folder: Path,
    incomplete: bool,
    *,
    webhook_url="",
) -> bool:
    from .bridge.feishu import send_digest

    fresh = []
    state = "skipped"
    with Ledger(root, config) as ledger:
        for e in report.events:
            prior = ledger.previous(e.member_keys)
            if prior is None:
                fresh.append(e)
        if fresh:
            text = digest(fresh, incomplete)
            ledger.reserve([key for e in fresh for key in e.member_keys], folder.name)
            state = await send_digest(text, endpoint=webhook_url)
            ledger.finish(folder.name, state)
        waiting = ledger.unresolved()
    receipt = {"status": state, "count": len(fresh), "unresolved": sorted(waiting)}
    (folder / "delivery.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    return not waiting and state in {"skipped", "sent"}
