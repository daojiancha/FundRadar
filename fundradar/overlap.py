"""Compare only same-period, verifiable snapshots; never add fund weights."""

import re
from collections import defaultdict
from decimal import Decimal
from itertools import combinations


def validate(codes):
    if (
        type(codes) is not list
        or not 2 <= len(codes) <= 5
        or any(
            not isinstance(code, str) or not re.fullmatch("[0-9]{6}", code)
            for code in codes
        )
        or len(set(codes)) != len(codes)
    ):
        raise ValueError("请提供 2 至 5 个不重复的六位基金代码")


def parse_compare(question):
    if not re.search("重合|重叠|共同持|相同持|重复持", question):
        return None
    if (
        not re.search(r"基金|ETF|LOF|F\.", question)
        or not re.fullmatch(r"[\u3400-\u9fffETLOF0-9、 ，,。?？.]+", question)
        or re.search("买入|卖出|收益|推荐|预测|[年月日天]|净值", question)
    ):
        raise ValueError("仅比较最近披露的基金持仓")
    codes = re.findall(r"(?<!\d)[0-9]{6}(?!\d)", question)
    validate(codes)
    return codes


def compare(codes, rows, skipped, as_of, mode, fictional, disclose):
    grouped = {code: {} for code in codes}
    for h in rows:
        code = h.fund_id[2:]
        if code in grouped:
            grouped[code][h.stock_id] = h
    missing = ["F." + k for k, v in grouped.items() if not v]
    periods = {
        c: next(iter(group.values())).period_end if group else None
        for c, group in grouped.items()
    }
    common = defaultdict(set)
    pairs = []
    for a, b in combinations(codes, 2):
        left, right = grouped[a], grouped[b]
        reason = None
        if not left or not right:
            reason = "missing"
        elif periods[a] != periods[b]:
            reason = "different_period"
        elif skipped.get(a) or skipped.get(b):
            reason = "incomplete"
        pair = {
            "fund_codes": [a, b],
            "reason": reason,
            "common_count": None,
            "jaccard_pct": None,
            "overlap_weight_pct": None,
        }
        if not reason:
            shared = sorted(left.keys() & right.keys())
            union = left.keys() | right.keys()
            weight = sum(
                (min(left[s].weight_pct, right[s].weight_pct) for s in shared),
                Decimal(0),
            )
            pair.update(
                common_count=len(shared),
                jaccard_pct=f"{100 * len(shared) / len(union):.2f}",
                overlap_weight_pct=f"{weight:.2f}",
            )
            for stock in shared:
                common[str(periods[a]), stock].update([a, b])
        pairs.append(pair)
    items = [
        {
            "period_end": period,
            "stock_id": stock,
            "holdings": [disclose(grouped[c][stock]) for c in sorted(members)],
        }
        for (period, stock), members in sorted(
            common.items(), key=lambda p: (-len(p[1]), p[0])
        )
    ]
    funds = []
    for code, positions in grouped.items():
        first = next(iter(positions.values()), None)
        funds.append(
            {
                "code": code,
                "period_end": str(periods[code]) if first else None,
                "stock_count": len(positions),
                "skipped": skipped.get(code, 0),
                "report_url": str(first.report_url) if first else None,
                "stale": bool(first and (as_of.date() - first.period_end).days > 120),
            }
        )
    return {
        "tool": "compare_fund_holdings",
        "mode": mode,
        "fictional": fictional,
        "as_of": as_of.isoformat(),
        "funds": funds,
        "pairs": pairs,
        "missing_funds": missing,
        "partial": any(p["reason"] for p in pairs),
        "total": len(items),
        "items": items,
        "truncated": False,
        "warning": "仅比较同一期末可核对的股票明细。重合权重为各共同股票两只基金权重较小值之和。不可推算实时仓位或基金收益。",
    }
