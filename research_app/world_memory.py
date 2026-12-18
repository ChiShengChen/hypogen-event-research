"""Optional point-in-time memory. Prior events can suggest tests, never supply current citations."""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from unicodedata import normalize

from .enrichment import digest
from .world_history import lessons
from .world_links import extract, name_key

VERSION = 1
MAX_SOURCES = 200
LIMIT = 3
UNKNOWN = {
    "由事件與可見證據識別",
    "事件標的",
    "研究標的",
    "未知",
    "未具名",
    "unknown",
    "n/a",
}
NOTICE = (
    "過去的關係與查證只用來提出新問題。請以本期揭露重新核對，"
    "不能將舊引文或當時的 EPS 結果當成本期證據。"
)
PROMPT = (
    "\nresearch_guidance 是針對研究方法的提醒。只採用與本事件相關的檢查，"
    "不可把提醒當作證據，不要推定舊事件、公司關係或歷史數值，引用限本次 evidence。"
)
# These are the only strings allowed to cross the model boundary.
GUIDES = {
    "refuted": "先挑出一項足以推翻主因的必要條件，說明哪種相反觀測會讓你改判。",
    "unknown": "若關鍵資料未揭露，另找可獨立核對的代理指標並列出混淆因素。",
    "supported": "以同口徑對照檢查機制能否延續，明列失效條件。",
    "competing": "檢查主因與其他解釋能否同時成立，找出能拆分兩者貢獻的對照。",
    "conflicting": "先對齊不同揭露的期間、單位和樣本範圍，再解釋矛盾。",
    "calibration": "分開驗證必要條件與量價成本的金額，避免只用最終獲利判定原因。",
    "relation": "確認本期雙方及產品範圍，再比對實際訂單、交付和替代解釋。",
}
PRIORITY = (
    "refuted",
    "conflicting",
    "competing",
    "unknown",
    "calibration",
    "supported",
)


def _body(text):
    if text.startswith(("【公告網址，", "【上傳 PDF，", "【使用者貼上文字，")):
        text = text.partition("】\n")[2] or text
    return re.sub(r"\s+", "", normalize("NFKC", text).casefold())


def stamp(db, rid, rev):
    db.execute(
        "INSERT INTO world_clock VALUES (?,?,?)",
        (rid, rev, datetime.now(UTC).isoformat()),
    )


def _source(rid, rev, report, seen):
    return {
        "report_id": rid,
        "revision": rev,
        "as_of": report["as_of"],
        "target": report["target"],
        "stored_at": seen,
    }


def _kind(row):
    if row["mechanism"] in ("refuted", "conflicting", "competing"):
        return row["mechanism"]
    if row["mechanism"] == "supported":
        return "calibration" if row["status"] == "eps_miss_supported" else "supported"
    return "unknown"


def _ref(row):
    return {k: row[k] for k in ("report_id", "revision")}


def _lesson(row):
    kind = _kind(row)
    desired = {
        "refuted": "contradict",
        "conflicting": "conflicting",
        "competing": "support",
        "supported": "support",
        "calibration": "support",
        "unknown": "unknown",
    }[kind]
    role = "alternative" if kind == "competing" else "main"
    pool = [n for n in row["checks"] if n["role"] == role]
    node = min(pool, key=lambda n: (n["status"] != desired, not n["observed"]))
    claim = node["claim"][:240]
    question = {
        "refuted": f"上次「{claim}」遭反證。本期有什麼新證據能推翻先前的判斷？",
        "conflicting": f"「{claim}」曾有衝突證據。改用相同期間與口徑後，兩個來源仍矛盾嗎？",
        "competing": f"扣除「{claim}」也能解釋的部分後，本期還有多少變化可歸於主因？",
        "supported": f"「{claim}」在本期仍成立嗎？與未受影響的可比對象相比有何差異？",
        "calibration": f"上次主因獲支持但金額落空。本期「{claim}」如何逐項傳導至毛利、費用及每股盈餘？",
        "unknown": f"「{claim}」仍缺明確判讀。本期有哪些獨立資料能交叉查核「{node['metric'][:120]}」？",
    }[kind]
    return {
        **_ref(row),
        "kind": kind,
        "key": row["key"],
        "node_id": node["node_id"],
        "question": question,
        "mechanism": GUIDES[kind],
        "rival": "相同變化可能由景氣、樣本範圍或認列時點造成。",
        "source": f"查本期與上期同口徑披露，另找獨立對照。原查法為「{node['check'][:320]}」。",
        "flip": node["falsifier"][:360],
        "evidence_ids": [],
    }


def _relation(row):
    a, b, item = (row[k] for k in ("source", "destination", "product"))
    if row["relation"] == "supply":
        q = f"本期「{a}」仍向「{b}」供應「{item}」嗎？訂單變化來自總需求還是分單比例？"
        check = (
            "配對供需雙方本期揭露、同料號訂單與實際驗收，對照客戶總採購及其他來源份額。"
        )
        rival = "客戶總需求變動、補庫或提早交貨也能改變出貨量。"
    else:
        q = f"本期「{a}」與「{b}」在「{item}」上仍有「{row['label']}」的關聯嗎？哪些訂單或成本因此改變？"
        check = "先核對兩方本期產品範圍、用途與可比客群，再查同一預算下的採購、用量及單價變化。"
        rival = "同業需求或產品組合改變也能造成同步變動。"
    return {
        **_ref(row),
        "kind": "relation",
        "source_evidence_ids": row["evidence_ids"],
        "question": q,
        "mechanism": GUIDES["relation"],
        "source": check,
        "rival": rival,
        "flip": "若本期關係不再成立、範圍不同或沒有淨增量，撤回這條傳導假設。",
        "evidence_ids": [],
    }


def _relations(links, all_links, root):
    """Compare sources of one product and check one extra upstream/downstream step."""
    direct = []
    chains = []
    suppliers = {}
    # Keep two independent witnesses. Neither citation belongs to the current event.
    for edge in links:
        lead = _relation(edge)
        if edge["relation"] != "supply":
            direct.append(lead)
            continue
        up = name_key(edge["destination"]) == root
        if up:
            key = name_key(edge["product"])
            if key in suppliers:
                first, existing = suppliers[key]
                if "via_reference" not in existing:
                    existing.update(
                        route="split",
                        via_reference=edge,
                        question=f"本期「{edge['destination']}」的「{edge['product']}」採購中，「{first['source']}」和「{edge['source']}」供應的規格能互換嗎？若能，兩家份額如何變化？",
                        source="對齊用途、料號、期間和驗收量，分解總採購變動及各家份額。",
                        flip="若產品無法互換、缺少可比採購量，或份額未變，就不能歸因於轉單。",
                    )
            else:
                suppliers[key] = edge, lead
        if not up or suppliers[key][0] is edge:
            direct.append(lead)
        for other in all_links:
            if other["relation"] != "supply" or other["report_id"] == edge["report_id"]:
                continue
            a, b = (other, edge) if up else (edge, other)
            if name_key(a["destination"]) != name_key(b["source"]) or name_key(
                a["source"]
            ) == name_key(b["destination"]):
                continue
            chains.append(
                dict(
                    _relation(edge),
                    route="chain",
                    via_reference=other,
                    question=f"「{a['source']}」的「{a['product']}」是否用在「{b['source']}」交付「{b['destination']}」的「{b['product']}」？若有，本期哪一段先受影響？",
                    source="先查料號、物料清單和終端用途，再核對兩段實際交付及庫存變動。兩份揭露未證實同一筆交易。",
                    rival="兩筆交易可能對應不同產線，或中間商以庫存緩衝。",
                    flip="無法核對終端用途時保留待查。若不同產品線或已改用其他來源，撤回連鎖影響假設。",
                )
            )
            break
    return direct[:1] + chains[:1] + direct[1:]


def _distinct(rows, key, n):
    seen = set()
    out = []
    for row in rows:
        identity = key(row)
        if identity not in seen:
            out.append(row)
            seen.add(identity)
            if len(out) >= n:
                break
    return out


@dataclass
class Snapshot:
    mode: str
    cutoff: datetime
    links: list
    history: list

    def select(self, target, horizon, *, prompt_guidance=()):
        root = name_key(target)
        if not root or root in UNKNOWN:
            root = None
        # Never treat a company's prior outcomes as another issuer's outcomes.
        related = [
            r
            for r in self.links
            if root in (name_key(r["source"]), name_key(r["destination"]))
        ]
        links = _distinct(
            related,
            lambda r: (
                r["relation"],
                *(name_key(r[k]) for k in ("source", "destination", "product")),
            ),
            8,
        )
        prior = [r for r in self.history if name_key(r["target"]) == root]
        prior.sort(key=lambda r: datetime.fromisoformat(r["recorded_at"]), reverse=True)
        # Select the newest verdict for each thesis BEFORE prioritizing earlier errors.
        rows = _distinct(prior, lambda r: _body(r["question"]), 8)
        rows.sort(key=lambda r: PRIORITY.index(_kind(r)))
        tests = [_lesson(r) for r in rows]
        paths = _relations(links, self.links, root)
        leads = _distinct(
            tests[:1] + paths[:1] + tests[1:] + paths[1:],
            lambda r: r["question"],
            LIMIT,
        )
        for q in leads:
            q.update(scope=target, period=horizon)
        data = {
            "version": VERSION,
            "mode": self.mode,
            "as_of": self.cutoff.isoformat(),
            "notice": NOTICE,
            "links": links,
            "lessons": rows,
            "leads": leads,
            "prompt_guidance": list(prompt_guidance),
            "guidance": list(dict.fromkeys(GUIDES[q["kind"]] for q in leads)),
        }
        return {**data, "fingerprint": digest(data)}

    def hints(self, target, text):
        # Auto intake may not have identified a target yet. Only use an unambiguous name.
        if not target or name_key(target) in UNKNOWN:
            names = {r[k] for r in self.links for k in ("source", "destination")} | {
                r["target"] for r in self.history
            }
            body = normalize("NFKC", text).casefold()
            hits = {
                name_key(n): n
                for n in names
                if len(n.strip()) >= 2
                and name_key(n) not in UNKNOWN
                and re.search(
                    r"(?<![a-z0-9])"
                    + re.escape(normalize("NFKC", n).casefold())
                    + r"(?![a-z0-9])",
                    body,
                )
            }
            if len(hits) != 1:
                return []
            target = next(iter(hits.values()))
        return self.select(target, "")["guidance"]

    def cache_key(self, target):
        # The event already carries its requested dates. Hash the visible content, not
        # a moving wall clock when the request is future-dated.
        if target and name_key(target) not in UNKNOWN:
            visible = self.select(target, "")
            return digest(
                [
                    VERSION,
                    self.mode,
                    visible["links"],
                    visible["lessons"],
                    visible["leads"],
                ]
            )
        return digest([VERSION, self.mode, self.links, self.history])


def snapshot(store, event, cutoff):
    """A consistent read before generation. No additional calls while holding the database snapshot."""
    cutoff = min(cutoff, datetime.now(UTC)).astimezone(UTC)
    replay = event.world_memory == "replay"
    links, history = [], []
    with store.connection() as db:
        db.execute("BEGIN")
        # Compare timestamps in Python (offsets and sub-millisecond boundaries).
        sources = db.execute("""
            SELECT r.report_id,r.revision,c.recorded_at,json_extract(r.report,'$.as_of')
            FROM revisions r JOIN world_clock c USING(report_id,revision)
            ORDER BY r.rowid DESC
        """)
        retained = 0
        seen = set()
        for rid, rev, stamp_at, as_of in sources:
            if not as_of or datetime.fromisoformat(as_of) >= cutoff:
                continue
            recorded = datetime.fromisoformat(stamp_at)
            if recorded > cutoff and not replay:
                continue
            # Revisions supersede links, but each has its own immutable ledger.
            if rid in seen and (
                recorded > cutoff
                or not db.execute(
                    "SELECT 1 FROM earnings_log WHERE report_id=? AND revision=? AND kind='v25_update' LIMIT 1",
                    (rid, rev),
                ).fetchone()
            ):
                continue
            report = json.loads(
                db.execute(
                    "SELECT report FROM revisions WHERE report_id=? AND revision=?",
                    (rid, rev),
                ).fetchone()[0]
            )
            latest = rid not in seen
            seen.add(rid)
            if _body(report["event_text"]) == _body(event.event_text):
                continue
            ref = _source(rid, rev, report, stamp_at)
            if latest:
                links.extend({**link, **ref} for link in extract(report, cutoff))
            if recorded <= cutoff:
                history.extend(
                    {**ref, **item, "target": item["issuer"]}
                    for item in lessons(db, rid, rev, cutoff, replay=replay)
                )
            retained += 1
            if retained >= MAX_SOURCES:
                break
    links.sort(key=lambda r: datetime.fromisoformat(r["published_at"]), reverse=True)
    return Snapshot(event.world_memory, cutoff, links, history)


def lines(memory):
    out = ["", "## 跨事件研究記憶", "", NOTICE]
    if not memory["leads"]:
        out.append("在截止時間前找不到相符的公司關係或查證紀錄。")
    for q in memory["leads"]:
        out.extend(
            [
                "",
                f"- {q['question']}",
                f"  - {q['source']}",
                f"  - 來源報告 {q['report_id']}，版本 {q['revision']}",
            ]
        )
        if via := q.get("via_reference"):
            out.append(f"  - 另一來源報告 {via['report_id']}，版本 {via['revision']}")
    return out
