"""Offline search-routing diagnostic. Count adapter calls, excluding report generation."""

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research_app import discovery, supply_cache, supply_search

# This simulation describes the original keyword rule, not the three-round default of 2026-12-22.
os.environ["RESEARCH_V20_COLLECTION"] = "gap"
from research_app.schema import Document, Event
from research_app.store import Store

START = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
OUTAGE = "星澄科技控制器工廠停工。"
SWITCH = "北岸設備收到競品轉單。"
NOTICE = "星澄科技控制器工廠停工，預計 3 日內復工，已啟用備援工廠。"
URL = "https://issuer.test/notice"

# Elapsed minutes, condition, input. Repeated inputs advance both cutoff and lookup time.
STREAM = (
    (0, "quiet", "青田公司公布會議議程。"),
    (1, "local_capacity", "本月訂單需求 120 件，組裝產能 100 件，測試產能 80 件。"),
    (2, "new_outage", OUTAGE),
    (3, "repeat_outage", OUTAGE),
    (4, "new_switch", SWITCH),
    (5, "repeat_switch", SWITCH),
    (6, "supplied_notice", OUTAGE),
    (7, "negated_outage", "山林電子澄清工廠並未停工。"),
    (34, "switch_after_30_minutes", SWITCH),
    (362, "outage_after_6_hours", OUTAGE),
)


class SimulatedSearch:
    identity = {"provider": "offline-fixture"}

    def __init__(self):
        self.calls = 0

    def search(self, schema, instruction, context):
        self.calls += 1
        found = context["event"] == OUTAGE and URL not in context["accepted_urls"]
        sources = [dict(url=URL, published_on="2026-11-30", summary=NOTICE)] if found else []
        trace = [{"results": [{"url": row["url"]} for row in sources]}]
        return schema(sources=sources, gaps=[]), trace


def diagnostic():
    supplied = Document(
        id="notice",
        source=URL,
        kind="disclosure",
        paragraphs={"text": NOTICE},
        published_at=START - timedelta(days=1),
        obtained_at=START,
    )
    legacy, gated = SimulatedSearch(), SimulatedSearch()
    rows = []
    with (
        TemporaryDirectory() as tmp,
        patch.object(discovery, "datetime", wraps=datetime) as source_clock,
        patch.object(supply_cache, "datetime", wraps=datetime) as cache_clock,
    ):
        store = Store(Path(tmp) / "routing.db")
        for minute, label, text in STREAM:
            cutoff = START + timedelta(minutes=minute)
            source_clock.now.return_value = cache_clock.now.return_value = cutoff
            event = Event(
                event_text=text,
                as_of=cutoff,
                search_mode="live",
                search_domains=["issuer.test"],
                research_target="星澄科技" if text == OUTAGE else None,
                documents=[supplied] if label == "supplied_notice" else [],
            )
            before_legacy, before_gated = legacy.calls, gated.calls
            discovery.collect(event, legacy)
            _, audit = supply_search.enrich(store, event, gated)
            assert audit["calls"] == gated.calls - before_gated
            rows.append(
                dict(
                    minute=minute,
                    condition=label,
                    status=audit["status"],
                    legacy_calls=legacy.calls - before_legacy,
                    v20_calls=gated.calls - before_gated,
                    v20_added_sources=audit["accepted"],
                )
            )
    return {
        "simulated": True,
        "unit": "adapter.search calls per opted-in input, excluding model generation and report reuse",
        "legacy_calls": legacy.calls,
        "v20_calls": gated.calls,
        "rows": rows,
    }


if __name__ == "__main__":
    Path(__file__).with_name("budget.json").write_text(
        json.dumps(diagnostic(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
