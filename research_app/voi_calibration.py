"""V32. Calibrate one-step incremental value from completed, other-issuer actions only."""

import json
from collections import defaultdict
from decimal import Decimal as D
from decimal import localcontext
from functools import lru_cache
from pathlib import Path

from .earnings import EarningsError
from .earnings_baseline import fmt
from .enrichment import digest

ROOT = Path(__file__).resolve().parent / "calibration"
ARCHIVE = "285bf5aab11b136cf5eac835eed3b4c8aa82a53ca09900fc6320feb23c619730"
PANELS = ("dev1", "dev2", "block1", "block2")
MIN_FIRMS = 12
PRIOR = 20
NOTICE = (
    " V32 依其他公司當時已申報的下一季實績，校準多查一項相對於停手或重估的改善。"
    "同組不足 12 家時以零計。校準值已含放棄重估的影響，只再扣一次查證成本。"
)


def band(raw, scale):
    if scale <= 0:
        raise ValueError("Expected positive base sales per share")
    if raw <= 0:
        return "nonpositive"
    return "small" if raw <= scale * D(".001") else "large"


def read_archive(root):
    signatures, records = {}, []
    for panel in PANELS:
        source = json.loads((root / (panel + ".json")).read_bytes())
        signatures[panel] = digest(source)
        records.extend(source["cases"].values())
    if digest(signatures) != ARCHIVE:
        raise EarningsError("V32 校準紀錄與封存版本不符")
    return records


@lru_cache(maxsize=1)
def archive():
    try:
        return read_archive(ROOT)
    except (OSError, ValueError, KeyError) as exc:
        raise EarningsError("V32 校準紀錄無法載入") from exc


def terminal(choice, price):
    """Reconstruct the same strict rethinking decision for a caller-supplied cost."""
    current, revised, gain = map(D, choice)
    if gain > price:
        return revised, price, gain - price
    return current, D(0), D(0)


def observation(row, path, mode, price):
    prefix, field, gain, _ok, before, after = path
    u = D(row["unit"])
    f, f_cost, outside = terminal(before, price)
    a, a_cost, _ = terminal(after, price)
    target = D(row["y"]) - D(row["shifts"][mode])
    raw = D(gain) - outside
    value = abs(f - target) + f_cost - abs(a - target) - a_cost
    key = (2 if prefix else 1, field, band(raw, u))
    return key, raw, value


@lru_cache(maxsize=8)
def index(mode, price):
    """Index individual paths by cell and time. No fitted cross-time aggregate is cached."""
    groups = defaultdict(list)
    with localcontext() as ctx:
        ctx.prec = 60
        for row in archive():
            for path in row["paths"]:
                key, _, value = observation(row, path, mode, price)
                normalized = value / D(row["unit"])
                groups[key].append((row["filed"], row["cik"], max(D("-.05"), min(D(".05"), normalized))))
    return {key: tuple(sorted(entries)) for key, entries in groups.items()}


def estimate(entries, cik, cutoff, scale):
    """Each issuer gets one vote, even with several eligible prefixes or fiscal periods."""
    sums = defaultdict(lambda: D(0))
    counts = defaultdict(int)
    latest = None
    for filed, issuer, value in entries:
        if filed >= cutoff:
            break
        if issuer == cik:
            continue
        latest = filed
        sums[issuer] += value
        counts[issuer] += 1
    n = len(sums)
    total = sum((v / counts[k] for k, v in sums.items()), D(0))
    supported = n >= MIN_FIRMS
    return dict(
        issuers=n,
        paths=sum(counts.values()),
        latest_filed=latest,
        supported=supported,
        empirical_eps=fmt(scale * total / n) if n else None,
        value_eps=fmt(scale * total / (n + PRIOR)) if supported else "0",
    )


def rank(candidates, alternative, *, cik, cutoff, stage, scale, mode, cost, rethink_cost):
    """The policy gets the card, paid stage and filing dates, never an event field or target."""
    if stage not in (1, 2) or cost < 0 or rethink_cost < 0:
        raise ValueError("Invalid calibration request")
    menu = []
    outside = D(alternative["opportunity_eps"])
    with localcontext() as ctx:
        ctx.prec = 60
        cells = index(mode, rethink_cost)
        for number, item in enumerate(candidates, 1):
            raw = D(item["gain_eps"]) - outside
            key = (stage, item["driver"], band(raw, scale))
            stats = estimate(cells.get(key, ()), cik, cutoff, scale)
            stats.update(stage=stage, band=key[2], cutoff=cutoff, raw_eps=fmt(raw))
            menu.append(
                dict(
                    **item,
                    original_rank=number,
                    calibration=stats,
                    raw_surplus_eps=fmt(raw - cost),
                    surplus_eps=fmt(D(stats["value_eps"]) - cost),
                )
            )
    return sorted(menu, key=lambda row: D(row["calibration"]["value_eps"]), reverse=True)
