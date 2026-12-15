"""Event-centred exposure paths. Edges are research leads, not order awards."""

import re
from collections import defaultdict, deque
from datetime import datetime
from itertools import chain
from unicodedata import normalize

from .industry_rules import CHIP_PATHS, CHIP_RULES, PROBES, role_routes

VERSION = 1
MAX_HOPS = 3
MAX_NAMED = 18
PROMPT = """
產業關係探索已啟用。industry 內的公司關係、待查角色與路徑都只是研究線索。從中挑出能改判的問題，
另找規則沒有涵蓋的機制。把誰付錢、為哪種用途、哪些產品爭同筆預算、誰能留下利潤寫清楚。
下游需求、庫存、出貨與驗收須分開。逐層檢驗，不可假定客戶共用或訂單轉移。比較同一買方的
舊品用量、總用量與採購價，區別新需求、替代和議價。跨技術比較要固定品質、總持有成本與轉換期。
只可從原始 evidence 引文點名其他公司，不能用角色標籤、同業、已認證或有空產能推定中標。
若有關係線索，至少嘗試核對其中一條具體的經濟機制。找不到可區分解釋的觀察時，在 gaps 說明卡住的環節。
可以提出清單以外的關係，不能為了覆蓋類別放寬證據或反證要求。使用未核實輸入時只提條件式問題，勿自行填入廠商。找不到公開資料請寫缺口。沒有適用關係時回到事件本身。
"""
SEARCH = (
    " Check the strongest alternative explanation for a possible industry link. Search for both positive "
    "and contrary primary evidence about the SAME buyer, use, product generation and period: alternate "
    "technologies competing for the same budget, in-house production, qualification versus actual order "
    "allocation, unchanged procurement, inventory offsets, complementary inputs or a second-tier constraint. "
    "Name both parties and product only when disclosed. Do not assume substitution from a peer list. "
    "Do not use the proposed questions as facts. State any missing link."
)
NOTICE = (
    "路徑從事件標的往外追查，箭頭表示查核順序。具名線索須核對原文與方向，搜尋摘要仍待回查。"
    "角色假設未確認廠商。未披露、無法拆分或口徑不同時保持未知。"
)


def _key(value):
    return "".join(c for c in normalize("NFKC", value).casefold() if c.isalnum())


_UNCERTAIN = re.compile(
    r"尚未|未向|未獲|尚無|未供|否認|並非|不是|不再|無法|可能|擬向|計劃|計畫|"
    r"\b(no|not|may|might|plan(?:s|ned)?|denies|potential)\b",
    re.I,
)


_CUES = {
    "peer": r"同業|競爭|對手|競品|compet|peer|rival",
    "niche": r"預算|同一用途|同類需求|budget|same (?:use|need)",
    "technology": r"替代|取代|轉用|技術|replac|substitut|technolog",
    "integration": r"自行|自製|自研|垂直整合|in[- ]house|insourc|integrat",
    "complement": r"配套|搭配|互補|配合|搭載|complement|bundl|used with",
    "supply": r"供應|供貨|採購|訂購|向.+購買|suppl|purchas|deliver",
}


def _witness(quote, excerpt):
    # Check the surrounding sentence too. A truncated subquote can hide a denial.
    start = quote.find(excerpt)
    if start < 0:
        return False
    before = re.split(r"[。！？\n]|\.\s", quote[:start])[-1]
    after = re.split(r"[。！？\n]|\.\s", quote[start + len(excerpt) :], maxsplit=1)[0]
    if excerpt.endswith(("。", "！", "？", ".")):
        after = ""
    return not _UNCERTAIN.search(before + excerpt + after)


def screened_links(items, quotes):
    """Check the local witness. Even a passing excerpt still needs semantic review."""
    kept = []
    for item in items:
        excerpt = item.excerpt
        if (
            not _witness(quotes.get(item.evidence_id, ""), excerpt)
            or not all(
                name in excerpt and _key(name) for name in (item.source, item.destination, item.product)
            )
            or _key(item.source) == _key(item.destination)
        ):
            continue
        if not re.search(_CUES[item.relation], excerpt, re.I):
            continue
        if item.relation == "supply":
            # Reject obvious reversed subject/object pairs without inferring a missing edge.
            a, b = map(re.escape, (item.source, item.destination))
            if re.search(
                rf"{b}向{a}供[應貨]|{a}向{b}(?:採購|購買|訂購)|" rf"{b} supplies {a}|{a} purchases from {b}",
                excerpt,
                re.I,
            ):
                continue
        kept.append(item.model_dump())
    return kept, len(items) - len(kept)


def _visible(report):
    cutoff = datetime.fromisoformat(report["as_of"])
    return {
        r["id"]: r["quote"]
        for r in report["evidence"]
        if r["kind"] == "disclosure"
        and not r["synthetic"]
        and max(datetime.fromisoformat(r[k]) for k in ("obtained_at", "published_at")) <= cutoff
    }


def _links(report, quotes):
    """Keep the four existing inputs separate. A mention supplies a lead, not a truth label."""
    assessment = report.get("assessment", {})

    def supported(ids, *names):
        return (
            bool(ids)
            and set(ids) <= quotes.keys()
            and all(_key(name) and any(_key(name) in _key(quotes[r]) for r in ids) for name in names)
        )

    links = {k: [] for k in ("supply_chain", "supply_edges", "business_linkages", "trade_opportunities")}
    for c in assessment.get("supply_chain", []):
        if not supported(c["evidence_ids"], c["company"]):
            continue
        if c["role"] in {"upstream", "downstream"} and not any(
            _key(c["company"]) in _key(quotes[ref]) and not _UNCERTAIN.search(quotes[ref])
            for ref in c["evidence_ids"]
        ):
            continue
        links["supply_chain"].append(
            {
                k: c[k]
                for k in ("company", "role", "status", "product_scope", "public_check", "gap", "evidence_ids")
            }
        )
    for e in report.get("supply_edges", []):
        if e["status"] == "evidenced" and supported(
            [e["evidence_id"]], e["supplier"], e["customer"], e["product"]
        ):
            if _UNCERTAIN.search(quotes[e["evidence_id"]]):
                continue
            links["supply_edges"].append(
                {k: e[k] for k in ("supplier", "customer", "product", "evidence_id")}
            )
    for h in report.get("business_linkages", []):
        if supported(h["origin_evidence_ids"], h["origin_business"]) and supported(
            h["affected_evidence_ids"], h["affected_business"], h["affected_company"]
        ):
            links["business_linkages"].append(
                {
                    k: h[k]
                    for k in (
                        "scope",
                        "origin_business",
                        "affected_business",
                        "affected_company",
                        "condition",
                        "alternative_explanation",
                        "origin_evidence_ids",
                        "affected_evidence_ids",
                    )
                }
            )
    for t in assessment.get("trade_opportunities", []):
        if supported(t["evidence_ids"], t["company"]):
            links["trade_opportunities"].append(
                {k: t[k] for k in ("company", "catalyst", "invalidation", "evidence_gap", "evidence_ids")}
            )
    links["excerpt_links"] = []
    for item in report.get("competition", {}).get("industry_links", []):
        if item["excerpt"] not in quotes.get(item["evidence_id"], ""):
            continue
        links["excerpt_links"].append(item)
        if item["relation"] == "supply":
            links["supply_edges"].append(
                dict(
                    supplier=item["source"],
                    customer=item["destination"],
                    product=item["product"],
                    evidence_id=item["evidence_id"],
                )
            )
    return links


def _paths(root, links):
    # Shortest simple paths, upstream and downstream independently. Never join
    # the two suppliers of an intermediary as if one supplied the other.
    for src, dst, direct in (("customer", "supplier", "supply"), ("supplier", "customer", "demand")):
        adjacent = defaultdict(list)
        for e in links["supply_edges"]:
            adjacent[_key(e[src])].append((e[dst], e["product"], e["evidence_id"]))
        queue = deque([([root], [], [])])
        expanded = set()
        while queue:
            path, products, ids = queue.popleft()
            node = _key(path[-1])
            if node in expanded or len(ids) == MAX_HOPS:
                continue
            expanded.add(node)
            for name, product, ref in sorted(adjacent[node]):
                if _key(name) in {_key(n) for n in path}:
                    continue
                steps = path + [name]
                labels = products + [product]
                refs = ids + [ref]
                yield (
                    direct if not ids else "cascade",
                    steps,
                    " → ".join(labels),
                    list(dict.fromkeys(refs)),
                    "supply_edges",
                    direct,
                )
                queue.append((steps, labels, refs))


def _shared(root, links):
    """A common supplier or customer is a fork, not two successive sales."""
    for common, party, relation in (
        ("customer", "supplier", "shared_buyer"),
        ("supplier", "customer", "shared_supplier"),
    ):
        partners = defaultdict(list)
        for edge in links["supply_edges"]:
            partners[_key(edge[common])].append(edge)
        for group in partners.values():
            own = [e for e in group if _key(e[party]) == _key(root)]
            others = [e for e in group if _key(e[party]) != _key(root)]
            for first in own:
                for second in others:
                    refs = list(dict.fromkeys([first["evidence_id"], second["evidence_id"]]))
                    yield (
                        relation,
                        [root, first[common], second[party]],
                        first["product"] + "／" + second["product"],
                        refs,
                        "supply_edges",
                    )


def discover(report):
    """Mixed graph with distinct role-only and named paths, bounded before prompting."""
    quotes = _visible(report)
    links = _links(report, quotes)
    root = report["target"]
    if root == "由事件與可見證據識別" or not root:
        root = "事件標的"
    routes, seen = [], set()

    def add(kind, path, product, refs, origin, lane=None):
        k = (kind, tuple(map(_key, path)), _key(product))
        if k in seen or len(set(k[1])) < len(path):
            return
        seen.add(k)
        chip = origin == "role" and CHIP_PATHS.get(kind) == (path[1:], product)
        rule = CHIP_RULES[kind] if chip else PROBES[kind]
        routes.append(
            dict(
                id=f"R{len(routes)+1}",
                relation=kind,
                context="chip" if chip else "general",
                label=rule.label,
                path=path,
                product=product,
                evidence_ids=refs,
                origin=origin,
                lane=lane or kind,
                basis="role" if origin == "role" else "mention",
                question=rule.question,
                cross_check=rule.cross_check,
            )
        )

    for c in links["supply_chain"]:
        # Even if the model called a competing product 'disclosed', do not
        # promote a firm to a substitute without a separate allocation test.
        kind = {"upstream": "supply", "downstream": "demand", "alternative": "peer"}[c["role"]]
        if c["status"] == "comparable_only":
            kind = "peer"
        add(kind, [root, c["company"]], c["product_scope"], c["evidence_ids"], "supply_chain")
    for h in links["business_linkages"]:
        if h["scope"] == "counterparty":
            refs = list(dict.fromkeys(h["origin_evidence_ids"] + h["affected_evidence_ids"]))
            add(
                "cascade",
                [root, h["affected_company"]],
                h["origin_business"] + " → " + h["affected_business"],
                refs,
                "business_linkages",
            )
    for item in links["excerpt_links"]:
        if len(routes) >= MAX_NAMED:
            break
        a, b = item["source"], item["destination"]
        if item["relation"] != "supply" and _key(root) in {_key(a), _key(b)}:
            other = b if _key(root) == _key(a) else a
            add(item["relation"], [root, other], item["product"], [item["evidence_id"]], "excerpt_links")
    for item in chain(_paths(root, links), _shared(root, links)):
        if len(routes) >= MAX_NAMED:
            break
        add(*item)

    # Each rule must fire in a single passage, never by concatenating unrelated disclosures.
    roles = {}
    event_text = report["event_text"]
    if event_text.startswith(("【公告網址，", "【上傳 PDF，", "【使用者貼上文字，")):
        event_text = event_text.partition("】\n")[2] or event_text
    for ref, text in [*quotes.items(), (None, event_text)]:
        for kind, tail, product in role_routes(text):
            k = (kind, tuple(tail), product)
            ids = roles.setdefault(k, [])
            if ref and ref not in ids and len(ids) < 4:
                ids.append(ref)
    for (kind, tail, product), ids in roles.items():
        add(kind, [root, *tail], product, ids, "role")

    gaps = [] if routes else ["缺少可追溯的產品、客戶或採購變化，暫不延伸產業關係。"]
    if omitted := report.get("competition", {}).get("omitted_links"):
        gaps.append(f"有 {omitted} 條關係未通過原句、名稱或供貨文字檢查，已排除。")
    return dict(version=VERSION, notice=NOTICE, root=root, links=links, routes=routes, gaps=gaps)


def probe(route):
    """Build a conditional question. A source is a channel to check, never a promised disclosure."""
    rule = (CHIP_RULES if route["context"] == "chip" else PROBES)[route["relation"]]
    scope = " → ".join(route["path"][1:]) + "（" + route["product"].rstrip("。") + "）"
    role = route["basis"] == "role"
    cue = "角色待查" if role else "具名待核"
    # The first make-or-buy decision is more directly exposed than conjectured
    # second-tier links. This is a fixed triage assumption, never a probability.
    primary = route["relation"] in {"integration", "transfer", "substitute", "allocation"}
    if role:
        impact = "high" if primary else "medium"
    else:
        impact = "medium" if route["relation"] in {"peer", "cascade"} else "high"
    direction = {"demand": "下游", "supply": "上游"}.get(route["lane"], "")
    question = f"若事件屬實，針對「{scope}」，{rule.question}"
    if route["context"] == "chip":
        question = "若自研晶片投入使用，" + rule.question
    return dict(
        route_id=route["id"],
        relation=route["relation"],
        basis=route["basis"],
        stance=rule.label + " · " + cue,
        axis=rule.axis,
        driver=rule.label if role else rule.label + " · " + route["path"][-1],
        scope=scope,
        metric=rule.metric,
        period="事件後首個完整披露期，與事前同口徑計畫比較",
        source=rule.source + "。若無相符分項，保留未知。",
        baseline="無事件時同一用途、範圍及期間的原計畫",
        question=question,
        counter_question="能否排除另一個解釋？" + rule.rival,
        mechanism=direction + rule.label + "需交叉核對。" + rule.cross_check,
        rival=rule.rival,
        expected="> 0",
        alternative="≤ 0",
        update=rule.positive,
        alternative_update=rule.other,
        profit_flip=rule.flip,
        action="wait",
        evidence_ids=route["evidence_ids"],
        proxy=True,
        effort="high" if role or len(route["path"]) > 2 else "medium",
        impact=impact,
    )


def select_mixed(rows, limit, slots):
    """Protect the top company checks and cap displacement from relationship coverage.

    Rank each pool with V18's original selector. Deduplicate observations across
    pools, company first, before filling a shortfall from the other pool.
    """
    from .auto_select import _key as plain, _observable, select

    core = [r for r in rows if "route_id" not in r]
    relation = [r for r in rows if "route_id" in r]
    if not relation or not core:
        return select(rows, limit)
    company = select(core, limit)
    paths = select(relation, limit)
    rejected = company["rejected"] + paths["rejected"]
    selected, seen = [], set()

    def take(pool, cap, reserved=False):
        while pool and len(selected) < cap:
            q = pool.pop(0)
            tags = {
                ("metric", _observable(q)),
                ("question", plain(q["question"])),
                ("driver", plain(q["driver"]), plain(q["mechanism"])),
            }
            if seen.intersection(tags):
                rejected.append(dict(question=q["question"], reason="跨組查核重複"))
                continue
            seen.update(tags)
            if reserved:
                q["rationale"] = "產業優先名額，" + q["rationale"]
            selected.append(q)

    primary, extra = company["selected"], paths["selected"]
    take(primary, limit - slots)
    take(extra, limit, True)
    take(primary, limit)
    if not selected:
        return select(rows, limit)
    selected.sort(key=lambda x: -x["score"])
    for i, q in enumerate(selected):
        q["rank"] = selected[i - 1]["rank"] if i and selected[i - 1]["score"] == q["score"] else i + 1
    cutoff_tied = False
    for r in primary + extra:
        tied = any(q["score"] == r["score"] and ("route_id" in r) == ("route_id" in q) for q in selected)
        cutoff_tied |= tied
        rejected.append(dict(question=r["question"], reason="同分超出分組名額" if tied else "超出分組名額"))
    return dict(
        selected=selected,
        rejected=rejected,
        top_tied=sum(q["rank"] == 1 for q in selected) > 1
        or any(r["score"] == selected[0]["score"] for r in primary + extra),
        cutoff_tied=cutoff_tied or company["cutoff_tied"] or paths["cutoff_tied"],
    )


def lines(graph):
    output = [
        "",
        "## 產業關係探索",
        "",
        graph["notice"],
        (
            f"產業題預留 {graph['priority_slots']} 個名額，空缺可遞補。以下列出所有待核路徑。"
            if graph["priority_slots"]
            else "以下線索尚未通過反證查核，不能單憑指標正負改判。"
        ),
        *graph["gaps"],
    ]
    for r in graph["routes"]:
        q = r["check"]
        output.extend(
            [
                "",
                f"### {r['id']} · {q['stance']} · {' → '.join(r['path'])}",
                "",
                q["question"],
                "",
                f"- 另一種解釋　{q['rival']}",
                f"- 查核　{q['metric']}。{q['period']}。{q['source']}",
                f"- 交叉核對　{r['cross_check']}",
                *(
                    [f"- 大於零　{q['update']}。零或負值　{q['alternative_update']}。"]
                    if graph["priority_slots"]
                    else []
                ),
                f"- 損益翻轉　{q['profit_flip']}",
                "- 線索來源　" + ("、".join(r["evidence_ids"]) or "輸入待核，僅供找資料"),
            ]
        )
    return output
