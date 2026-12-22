"""One opt-in public lookup for a follow-up question, bounded by the report's own cutoff."""

from uuid import uuid4

from .discovery import collect, source_key
from .schema import Event


class _Search:
    """Keep the searcher's own list of what it could not find; ``collect`` does not return it."""

    def __init__(self, engine):
        self.engine, self.gaps = engine, []

    def search(self, schema, instruction, data):
        result, trace = self.engine.search(schema, instruction, data)
        self.gaps = list(result.gaps)
        return result, trace


def search_followup(engine, report, suggestion, domains, evidence):
    """Return (rows for the tree branch, audit). Rows carry only sources published by the cutoff.

    A page the branch already cites may be read again, because one summary seldom covers a whole
    filing. A summary identical to existing evidence is not a new source.
    """
    # The replay rule admits by publication date, as the tree does for links an analyst adds.
    event = Event(event_text=report["event_text"], as_of=report["as_of"], research_target=report["target"],
                  research_horizon=report["horizon"], search_mode="historical_replay", search_domains=domains)
    check = suggestion["check"]
    searcher = _Search(engine)
    docs, detail = collect(event, searcher, question=suggestion["question"],
                           unanswered=[f"{check['source']} · {check['period']} · {check['metric']}"])
    known_urls = {source_key(row["source"]) for row in evidence}
    known_text = {row["quote"].strip() for row in evidence}
    rows, repeated = [], 0
    for doc in docs:
        text = doc.paragraphs["summary"].strip()
        if text in known_text:
            repeated += 1
            continue
        known_text.add(text)
        again = source_key(doc.source) in known_urls
        rows.append({
            "id": f"input:{uuid4().hex}", "kind": "search", "status": "usable", "url": doc.source,
            "title": source_key(doc.source)[0], "available_on": doc.published_at.date().isoformat(), "text": text,
            "note": "自動搜尋的來源摘要，按發布日 UTC 日末。" + ("補充已引用過的同一份來源。" if again else ""),
        })
    log = detail["rounds"][0]
    return rows, {
        "source_ids": [row["id"] for row in rows], "sources": [
            {key: row[key] for key in ("id", "url", "available_on")} for row in rows],
        "web_actions": log["web_actions"], "repeated": repeated + log["duplicate"],
        "after_cutoff": log["after_cutoff"], "unverified_url": log["unverified_url"], "missing": searcher.gaps,
    }


def explain_empty(audit, suggestion):
    """Say what is missing and why nothing was used. An empty search is not counter-evidence."""
    check = suggestion["check"]
    reasons = [f"{audit[key]} 筆{label}" for key, label in (
        ("after_cutoff", "晚於報告截止時間"), ("unverified_url", "網址無法核對或不在指定網域"),
        ("repeated", "和已有資料相同")) if audit[key]]
    found = f"搜尋到的來源都沒有採用：{'、'.join(reasons)}。" if reasons else "搜尋沒有找到來源。"
    return [f"缺少：{check['source']} · {check['period']} · {check['metric']}。",
            found + "找不到資料不代表假說不成立。", *audit["missing"]]
