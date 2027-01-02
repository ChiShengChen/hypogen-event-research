"""Format check that agents run on their own answer. Structure and length only.

check.py KIND RESPONSE.json [IDS]   KIND: rounds, free, card, audit, votes, claims
"""
import json, sys
from datetime import date

CAP = 3200


def sources(rows, limit):
    if not isinstance(rows, list) or len(rows) > limit:
        return [f"at most {limit} sources"]
    bad = []
    for r in rows:
        if not isinstance(r, dict) or set(r) != {"url", "published_on", "summary"}:
            return ["each source needs exactly url, published_on, summary"]
        try:
            date.fromisoformat(r["published_on"])
        except (TypeError, ValueError):
            bad.append("published_on must be YYYY-MM-DD")
        if not str(r["url"]).startswith("https://") or not str(r["summary"]).strip():
            bad.append("url must be https and summary non-empty")
    return bad


def problems(kind, text, ids):
    v = json.loads(text)
    if kind == "rounds":
        if set(v) != {"rounds", "seen_urls"} or len(v["rounds"]) != 3 or not isinstance(v["seen_urls"], list):
            return ["need rounds (exactly 3) and seen_urls"]
        out = []
        for r in v["rounds"]:
            if set(r) != {"sources", "gaps"} or len(r["gaps"]) > 3 or not all(isinstance(g, str) and g.strip() for g in r["gaps"]):
                return ["each round needs sources and gaps (0 to 3 non-empty strings)"]
            out += sources(r["sources"], 5)
        return out
    if kind == "free":
        return sources(v["sources"], 12) if set(v) == {"sources", "seen_urls"} and isinstance(v["seen_urls"], list) else ["need sources and seen_urls"]
    if kind == "card":
        out = [] if len(text.strip()) <= CAP else [f"too long: {len(text.strip())} characters, limit {CAP}"]
        if set(v) != {"helped", "hurt", "no_change", "forecast"}:
            return out + ["need helped, hurt, no_change, forecast"]
        for k in ("helped", "hurt", "no_change"):
            if set(v[k]) != {"probability", "cause_chain", "revenue_effect", "refuted_by", "sources"}:
                return out + [f"{k} needs probability, cause_chain, revenue_effect, refuted_by, sources"]
        if abs(sum(v[k]["probability"] for k in ("helped", "hurt", "no_change")) - 100) > 0.01:
            out.append("probabilities must sum to 100")
        f = v["forecast"]
        if set(f) != {"p10", "p50", "p90"} or not f["p10"] < f["p50"] < f["p90"]:
            out.append("forecast needs p10 < p50 < p90, as numbers in percent")
        return out
    got = sorted(str(r.get("id")) for r in v)
    out = [] if got == sorted(ids) else ["ids must be exactly " + ",".join(ids)]
    for r in v:
        if kind == "audit" and not (isinstance(r.get("errors"), list) and all(set(e) == {"field", "quote", "why"} for e in r["errors"])
                                    and isinstance(r.get("sourced_names"), list)):
            return out + ["each row needs errors[{field,quote,why}] and sourced_names[]"]
        if kind == "votes" and (r.get("winner") not in ("A", "B", "tie") or not r.get("reason")):
            return out + ["each row needs winner A, B or tie, and a reason"]
        if kind == "claims" and (r.get("status") not in ("supported", "contradicted", "not_found", "unreachable") or "note" not in r):
            return out + ["each row needs status and note"]
    return out


if __name__ == "__main__":
    try:
        issues = problems(sys.argv[1], open(sys.argv[2], encoding="utf-8").read(), sys.argv[3].split(",") if len(sys.argv) > 3 else [])
    except Exception as exc:
        issues = [f"{type(exc).__name__}: {exc}"]
    print("OK" if not issues else "FIX: " + "; ".join(dict.fromkeys(issues)))
