"""Offline development checks. Re-use archived outputs only. No generation, training, or network."""

import argparse
import json
from collections import Counter
from pathlib import Path

from research.industry.forecast.v25 import study
from research.industry.forecast.v27 import lock
from research_app import active_forecast as active
from research_app import causal_model as model
from research_app import hypothesis_route as route
from research_app.enrichment import digest

from . import airlines, compare

HERE = Path(__file__).parent
CARDS = [
    {
        "id": "price",
        "question": "同品項實現淨價是否上升？",
        "mechanism": "折扣縮減提高淨價",
        "driver": "price",
        "status": "needs_inputs",
    },
    {
        "id": "volume",
        "question": "當季新增認列量是否增加？",
        "mechanism": "新增訂單帶來更多認列量",
        "driver": "volume",
        "status": "needs_inputs",
    },
]


FOCUSED = [
    {
        "id": "gross_margin",
        "question": "本季合併毛利率較去年同期上升嗎？",
        "mechanism": "淨價提高改善毛利率",
        "driver": "margin",
        "status": "needs_inputs",
    },
    {
        "id": "opex",
        "question": "本季合併營業費用較去年同期下降嗎？",
        "mechanism": "精簡人事降低費用",
        "driver": "cost",
        "status": "needs_inputs",
    },
]


def switches():
    """Controlled intervention. Same issuer, same filing, two pairs of synthetic cards, no outcomes."""
    output = []
    for ticker, raw in lock.old.PRIOR.items():
        req, at, _ = lock.request(raw)
        report = {
            "target": ticker,
            "as_of": at.isoformat(),
            "forecast_translation": {"baselines": [], "cards": CARDS + FOCUSED},
        }
        original = [
            active.preview(report, req.model_copy(update={"card_id": c["id"]}))
            for c in CARDS
        ]
        sec = [list(row["observed"]) for row in original]
        setup = route.Allocation(
            snapshots=[req.snapshot],
            pool=req.pool,
            additional_budget=2,
            policy="think_or_ask",
            acquisition_guard="multistep",
        )
        runs = [
            route.allocate(
                report, setup.model_copy(update={"hypothesis_card_id": c["id"]})
            )
            for c in CARDS
        ]
        pending = [run.pop("hypothesis") for run in runs]
        if not all(p["reserved"] == 1 and p["status"] == "pending" for p in pending):
            raise ValueError("Direct check was not reserved")
        if any(r["allocated"] > 1 or r["queries"] != 1 + r["allocated"] for r in runs):
            raise ValueError("Over budget or phantom read")
        direct = {}
        for card in FOCUSED:
            r = route.allocate(
                report, setup.model_copy(update={"hypothesis_card_id": card["id"]})
            )
            if r["hypothesis"]["focus_driver"] != card["id"] or any(
                step["driver"] != card["id"] for step in r["steps"]
            ):
                raise ValueError("Read an unrelated financial field")
            direct[card["id"]] = {
                "attempts": r["allocated"],
                "applied": r["allocated"] - r["failed"],
                "decision": r["stopped"],
                "eps": r["cases"][ticker]["eps"],
            }
        output.append(
            {
                "issuer": ticker,
                "input": digest(raw),
                "direct": direct,
                "v27_fields": sec[0],
                "v27_same_fields": sec[0] == sec[1],
                "manual": [p["route"]["next"]["question"] for p in pending],
                "sec_same": runs[0] == runs[1],
                "actual_sec_reads": runs[0]["queries"],
            }
        )
    return output


def simulation():
    """Counterfactual answers on an existing teaching model, never treated as real filings."""
    p = study.gpu()
    frozen = model.evaluate(p)

    def decision(*findings):
        events = [
            {"version": i, "finding": f.model_dump(mode="json")}
            for i, f in enumerate(findings)
        ]
        entry = {
            "id": digest(p.model_dump(mode="json")),
            "plan": p.model_dump(mode="json"),
            "version": len(events),
            "events": events,
            "frozen": frozen,
            "current": model.evaluate(p, findings),
            "score": None,
            "actual": None,
            "score_at_resolution": None,
        }
        r = route.registered(
            study.GPU,
            entry,
            route.Route(key=entry["id"], version=len(events), budget=2),
        )
        return {
            "states": r["states"],
            "used": r["used"],
            "next": r["next"]["node_id"],
            "gain_brier": r["next"]["gain_brier"],
            "eps_choice": entry["current"]["next_check"],
            "expected_eps": entry["current"]["expected_eps"],
        }

    initial = decision()
    first = initial["next"]
    threshold = p.assumptions[first].threshold
    branches = {
        "support": study.observation(p, first, threshold),
        "contradict": study.observation(p, first, threshold - 1),
        "unknown": model.Finding(
            node_id=first,
            source="模擬",
            quote="未揭露",
            note="未知",
            judgment="unknown",
            **study.SIM,
        ),
    }
    return {"initial": initial, **{name: decision(f) for name, f in branches.items()}}


def run():
    votes = compare.decode()
    pairs = switches()
    illustration = simulation()
    # Only the filing arithmetic below reads second-quarter outcomes.
    filings = airlines.replay()
    ballot = {r["id"]: r for r in votes}
    if not all(ballot[row["id"]]["copy_matches"] for row in filings):
        raise ValueError("Review the routed metric before matching outcomes")
    summary = {
        "events": len(votes),
        "paired_votes": dict(Counter(v["result"] for v in votes)),
        "same_as_reusing_original": sum(v["copy_matches"] for v in votes),
        "no_citation_ids": sum(not v["cited"] for v in votes),
        "original_mean": sum(sum(v["original"]) for v in votes) / (2 * len(votes)),
        "accounting_mean": sum(sum(v["accounting"]) for v in votes) / (2 * len(votes)),
        "same_v27_fields": sum(v["v27_same_fields"] for v in pairs),
        "different_manual_questions": sum(
            v["manual"][0] != v["manual"][1] for v in pairs
        ),
        "same_remaining_sec": sum(v["sec_same"] for v in pairs),
        "direct_reads": {
            k: sum(v["direct"][k]["attempts"] for v in pairs)
            for k in ("gross_margin", "opex")
        },
        "direct_both_stop": sum(
            not any(x["attempts"] for x in v["direct"].values()) for v in pairs
        ),
        "direct_eps_differs": sum(
            v["direct"]["gross_margin"]["eps"] != v["direct"]["opex"]["eps"]
            for v in pairs
        ),
        "airline_metrics": len(filings),
        "threshold_met": sum(v["met"] for v in filings),
    }
    return {
        "summary": summary,
        "illustration": illustration,
        "comparison": votes,
        "switches": pairs,
        "airlines": filings,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    payload = run()
    results = HERE / "results.json"
    if parser.parse_args().write:
        results.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    elif payload != json.loads(results.read_bytes()):
        raise SystemExit("Result mismatch")
    print(json.dumps(payload["summary"], ensure_ascii=False))
