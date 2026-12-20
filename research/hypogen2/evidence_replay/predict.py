"""Generate calls offline. Only validated packets and dated receipts reach replay()."""

import argparse
import json
import re
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

from research.hypogen2.analyst_v2 import panel
from research_app import analyst_core as core
from research_app import analyst_followup as flow
from research_app.analyst_numbers import Guidance, Packet
from research_app.tw_earnings import check_link

from .extract import layout


def digest(data):
    return sha256(
        json.dumps(data, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def save(path, data):
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )


def check(row, packet):
    stamp = datetime.fromisoformat(row["retrieved"])
    day = date.fromisoformat(row["published"])
    check_link(row["source"])
    if (
        (row["code"], row["target"]) != (packet.code, packet.sales.brief.target)
        or not day == packet.quarters[-1].published <= packet.as_of
        or stamp.utcoffset() is None
        or stamp.astimezone(flow.TZ).date() < day
        or row["lane"] not in {"attached", "search"}
        or not all(
            re.fullmatch(r"[0-9a-f]{64}", row[k]) for k in ("sha256", "text_hash")
        )
    ):
        raise ValueError("incompatible metadata")
    if row["lane"] == "attached":
        linked = urlsplit(packet.quarters[-1].source)
        u = urlsplit(row["source"])
        if (u.netloc, u.path) != (linked.netloc, linked.path):
            raise ValueError("unlinked source")
    if row["band"]:
        if not row["chars"] or not layout(packet.code, row["source"]):
            raise ValueError("unsupported numeric receipt")
        band = Guidance.model_validate(row["band"])
        if packet.guide and any(
            getattr(band, k) != getattr(packet.guide, k)
            for k in ("gross_pct", "cost_pct", "operating_pct")
        ):
            raise ValueError("existing guide conflict")
    if stamp.astimezone(flow.TZ).date() <= packet.as_of:
        raise ValueError("this replay only supports late copies")


def estimate(result):
    v = result.singleQuarter["v3"]
    return {
        "eps": v["eps"],
        "gross": v["gross_pct"],
        "sales": v["revenue_m"],
        "shares": result.singleQuarter["shares_m"],
    }


def with_guide(req, guide):
    if req.packet.guide:
        raise ValueError("refuse to replace an original guide")
    p = Packet.model_validate({**req.packet.model_dump(), "guide": guide})
    return core.AnalystRequest(packet=p, budget=req.budget)


def replay(packet, docs):
    index = {}
    for item in docs:
        check(item, packet)
        if item["lane"] in index:
            raise ValueError("duplicate lane")
        index[item["lane"]] = item
    req = core.AnalystRequest(packet=packet, budget=1)
    a = core.analyze(req)
    # Every indexed copy has failed the strict acquisition cutoff above.
    audit = flow.investigate(flow.Review(request=req))
    lookup = flow.investigate(
        flow.Review(
            request=req, policy={"max_queries": 1, "max_documents": 1, "max_units": 2}
        )
    )
    if a != audit["result"] or a != lookup["result"]:
        raise ValueError("unexpected production change")
    calls = {
        "A": estimate(a),
        "strict_B": estimate(audit["result"]),
        "strict_C": estimate(lookup["result"]),
    }
    log = []
    selected = None
    for arm, lane in (("B", "attached"), ("C", "search")):
        if not packet.guide and selected is None:
            doc = index.get(lane)
            if doc or lane == "search":
                state = (
                    "miss"
                    if not doc
                    else "no_text"
                    if not doc["chars"]
                    else "unparsed"
                    if not doc["band"]
                    else "used"
                )
                log.append(
                    {
                        "lane": lane,
                        "status": state,
                        "sha256": doc["sha256"] if doc else None,
                    }
                )
                if state == "used":
                    selected = Guidance.model_validate(doc["band"])
        calls[arm] = (
            estimate(core.analyze(with_guide(req, selected)))
            if selected
            else calls["A"]
        )
    if selected:
        gross_only = Guidance(gross_pct=selected.gross_pct, locator=selected.locator)
        calls["gross_only"] = estimate(core.analyze(with_guide(req, gross_only)))
    else:
        calls["gross_only"] = calls["A"]
    if any(
        (v["sales"], v["shares"]) != (calls["A"]["sales"], calls["A"]["shares"])
        for v in calls.values()
    ):
        raise ValueError("changed denominator or sales")
    return {
        "code": packet.code,
        "target": packet.sales.brief.target,
        "cutoff": packet.as_of.isoformat(),
        "input_hash": digest(req.model_dump(mode="json")),
        "original_guide": bool(packet.guide),
        "strict": {
            "stop": lookup["stop"],
            "usage": lookup["usage"],
            "field": next((s["field"] for s in lookup["searches"]), None),
        },
        "log": log,
        "calls": calls,
    }


def freeze(receipts):
    index = {}
    for row in receipts:
        index.setdefault((row["code"], row["target"]), []).append(row)
    if not set(index) <= set(panel.targets()):
        raise ValueError("extra input")
    host = panel.Panel()
    return {
        "receipts_hash": digest(receipts),
        "rows": [
            replay(host.packet(code, t, 2), index.get((code, t), []))
            for code, t in panel.targets()
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    d = parser.parse_args().folder
    frozen = freeze(json.loads((d / "receipts.json").read_text()))
    save(d / "calls.json", frozen)
    print("Frozen", len(frozen["rows"]), digest(frozen))
