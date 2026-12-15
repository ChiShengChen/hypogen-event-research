"""Opt-in V20 allocation of spare slots. No new model call and no decision on a lead."""

from itertools import combinations
import re

from .auto_select import _key, _metric

# One bridge per check. These are questions about a counterfactual, not forecasts.
BRIDGES = {
    "transfer": ("訂單歸屬", "同一買方原訂單減配多少？扣除延期補交與新增需求後，淨轉單量乘單位貢獻是多少？"),
    "substitute": ("需求替代", "同一用途下，扣掉市場擴張後，舊品流失的貢獻能否由同一公司的新品貢獻彌補？"),
    "technology": ("跨技術替代", "固定可用產出與品質後，換技術省下的外購成本能否覆蓋切換與自製成本？"),
    "cannibalization": ("新舊品互蝕", "同一客群的新品貢獻扣掉原本會買舊品的貢獻及新增費用，還剩多少？"),
    "inventory": ("庫存緩衝", "若按原定耗用撐到補貨，少交的量有多少可跨期追回？"),
    "bottleneck": ("可交付量", "只放寬該限制，能新增多少當期驗收量？單位貢獻能否覆蓋排障支出？"),
    "upstream": ("上游投入", "若只消耗既有存貨，供應商相對原排程還有多少新增交貨與貢獻？"),
    "downstream": ("下游驗收", "買方若只延後驗收，當期未認列的收入有多少會永久流失？"),
    "bargaining": ("議價與轉嫁", "固定產品組合，實收單價變動能否抵銷單位成本變動？"),
    "expectations": ("預期差", "同期間的利潤變動有多少已在事前可驗證的預期內？"),
}
# Detect the observable in the question/check, not whichever terms the rationale mentions.
LEVERS = {
    "訂單歸屬": r"轉單|改派|分單|分配量|減配|獲配|改單|訂單轉移|轉供|allocation|order transfer",
    "需求替代": r"替代|取代|排擠|互蝕|蠶食|外購|改用|替換|舊品|substitut|replac|cannibali",
    "實收價格": r"實收價|價格|單價|售價|折扣|議價|調價|價差|漲價|降價|price|discount",
    "單位成本": r"單位成本|每.{1,5}成本|成本轉嫁|採購成本|費率|unit cost|pass.through",
    "庫存緩衝": r"庫存|耗盡|補庫|存貨|在途|備貨|inventory|stockout",
    "當期認列": r"認列|入帳|遞延|驗收|延後|遲交|recognition|acceptance",
    "可交付量": r"產能|良率|交期|瓶頸|合格量|缺料|產量|開工率|稼動率|容量|capacity|yield",
    "銷售量": r"銷量|交付量|出貨|銷售量|台數|件數|數量|訂單|銷售額|需求量|volume|units|shipments",
    "費用": r"折舊|攤銷|固定成本|費用|支出|depreciation|fixed cost",
}
OUTCOME = r"營收|收入|利潤|毛利|獲利|損益|成本|營益|貢獻|淨利|收益|虧損|現金流|profit|margin|revenue|cost"
SOURCE = r"公告|法說|財報|季報|年報|報表|公開說明|交易所|招標|決標|標案|申報|統計|監管|月報|電話會議|附註|10-[kq]|filing|release"
MATCH = r"同一|同批|同客|同廠|同料|同型|同用途|同等|同款|同期|同口徑|同產品|原訂|原定|原單|原排|同價|每單位|same |per unit"
CONTRAST = r"若|倘|如能|假如|低於|高於|不足|抵銷|大於|小於|超過|除非|反轉|推翻|撤回|[><≥≤]|\bif\b"
NOTICE = (
    "損益選題只安排探索順序。保留通過查核的問題，再比較剩餘線索的損益傳導、可查來源與重複性。"
    "分數無法估算金額、機率或報酬。未查明前暫不改判。"
)


def path_lead(path):
    """Cross-list a screened path, with its original uncertainty, never an audit or update."""
    label, counter = BRIDGES[path["kind"]]
    subject = f'{path["actor"]} → {path["affected"]}（關係待查）'
    reason = path["status_label"] + "。尚未驗證公開資料能否區分兩種解釋。"
    lead = dict(
        stance=label,
        baseline="同期間、同一產品若沒有本次事件，按原有安排比較。",
        question=path["question"],
        counter_question=counter,
        mechanism=path["mechanism"],
        rival=path["rival"],
        scope=subject,
        metric=path["product"] + " · " + label,
        period=path["when"],
        source=path["check"],
        profit_flip=path["flip"],
        evidence_ids=path["evidence_ids"],
    )
    return dict(
        question=path["question"],
        lead=lead,
        reason=reason,
        confounder=path["rival"],
        needed=path["check"],
        path=dict(kind=path["kind"], signal=path["signal"]),
    )


def _tags(q, *, path=False):
    tags = {("question", _key(q["question"])), ("mechanism", _key(q["mechanism"]))}
    if not path:
        tags.add(("observable", *(_metric(q[k]) for k in ("scope", "metric", "period"))))
        if control := q.get("audit", {}).get("control"):
            tags.add(("observable", *(_metric(control[k]) for k in ("scope", "metric", "period"))))
    else:
        # A path's check is free text, not a structured metric. Never deduplicate by label alone.
        tags.add(("path_check", _metric(q["source"]), _metric(q["period"])))
    return tags


def pool(selected, pending, paths, data, rejected):
    """Keep V19 audit gates authoritative even when a model repeats a failed question as a path."""
    fixed = {tag for q in selected for tag in _tags(q)}
    blocked = {_key(p["question"]) for p in pending + rejected}
    result = []
    for path in paths:
        if _key(path["question"]) in blocked or (data["evidence"] and not path["evidence_ids"]):
            continue
        item = path_lead(path)
        if not fixed.intersection(_tags(item["lead"], path=True)):
            result.append(item)
    return result + [p for p in pending if p.get("lead") and not fixed.intersection(_tags(p["lead"]))]


def _lever(q, kind=None):
    """Resolve the main question before considering terms in a secondary check."""
    main = q["question"] + (" " + q["metric"] if not kind else "")
    source = q["source"] if kind else ""
    preferred = {
        "transfer": "訂單歸屬",
        "substitute": "需求替代",
        "cannibalization": "需求替代",
        "technology": "需求替代",
        "inventory": "庫存緩衝",
        "bottleneck": "可交付量",
        "bargaining": "實收價格",
    }.get(kind)

    def matches(text):
        words = {
            "訂單歸屬": r"改配|改向|轉入|撤單|轉移採購|減單|reallocat",
            "需求替代": r"改買|改由|改採|新舊|遷移|移轉|切換|轉用|switching",
            "實收價格": r"續約價|折讓|讓利|讓價|牌價|費率|每件收入|月費|定價",
            "單位成本": r"運算費|每件支出|單位費用|每台費用",
        }
        return [
            name
            for name, regex in LEVERS.items()
            if re.search(regex, text, re.I) or (name in words and re.search(words[name], text, re.I))
        ]

    primary = matches(main)
    secondary = matches(source)
    # A path type cannot establish a relationship. It may only disambiguate matching observations.
    if preferred in primary or preferred in secondary:
        return preferred
    return next(iter(primary or secondary), "其他")


def _profile(item):
    q = item["lead"]
    kind = item.get("path", {}).get("kind")
    lever = _lever(q, kind)
    check = q["question"] + " " + q["source"] + ("" if kind else " " + q["metric"] + " " + q["scope"])
    # Cap each feature once. Generated bridge copy and labels receive no credit.
    features = {
        "傳導至損益": 3 * bool(re.search(OUTCOME, q["mechanism"] + q["profit_flip"], re.I)),
        "具體變數": 2 * (lever != "其他"),
        "同口徑": 2 * bool(re.search(MATCH, check, re.I)),
        "來源線索": 2 * bool(re.search(SOURCE, q["source"], re.I)),
        "翻轉條件": 1 * bool(re.search(CONTRAST, q["profit_flip"], re.I)),
        "引文": 1 * bool(q["evidence_ids"]),
    }
    # For switch claims look for *both* sides of a flow, not just a qualification or new launch.
    if lever in ("訂單歸屬", "需求替代"):
        original = re.search(
            r"原單|原訂|原供|既有|原有|外購|舊|減配|取消|原廠|incumbent|prior order", check, re.I
        )
        alternate = re.search(
            r"新增|新單|新供|備援|第二|替代|分單|轉單|自研|自製|改派|改用|second|switch", check, re.I
        )
        features["雙邊核對"] = 2 if original and alternate else 0
    features = {k: v for k, v in features.items() if v}
    return dict(lever=lever, base=sum(features.values()), features=features)


def allocate(selected, pending, paths, limit, data, rejected):
    """Exact subset search over at most 8 proposals and 6 paths, with at most 6 slots."""
    items = pool(selected, pending, paths, data, rejected)
    items.sort(key=lambda x: (_key(x["question"]), x["question"]))
    profiles = [_profile(p) for p in items]
    tags = [_tags(p["lead"], path="path" in p) for p in items]
    fixed = {_lever(q) for q in selected}
    slots = limit - len(selected)
    best, winners, ties = (0, 0), (), 0
    for n in range(min(slots, len(items)) + 1):
        for subset in combinations(range(len(items)), n):
            if any(tags[i] & tags[j] for i, j in combinations(subset, 2)):
                continue
            extra = {profiles[i]["lever"] for i in subset} - fixed - {"其他"}
            known = sum(profiles[i]["lever"] != "其他" for i in subset)
            value = sum(profiles[i]["base"] for i in subset) - 4 * (known - len(extra))
            # Never add an item with zero marginal utility only to fill a slot.
            score = (value, -n)
            if score > best:
                best, winners, ties = score, subset, 1
            elif score == best:
                ties += 1
    chosen = []
    for i in sorted(winners, key=lambda i: (-profiles[i]["base"], i)):
        profile = profiles[i]
        source = "產業線索" if "path" in items[i] else "原探索題"
        reason = f'{source} · {profile["lever"]} · ' + "、".join(profile["features"])
        chosen.append(dict(items[i], priority=dict(**profile, reason=reason)))
    # Keep the original gaps available, without presenting additional full question cards.
    kept = {p["question"] for p in chosen}
    gaps = [{k: v for k, v in p.items() if k != "lead"} for p in pending if p["question"] not in kept]
    notice = NOTICE + f" 共有 {len(items)} 條可比較線索，在 {slots} 個空位展示 {len(chosen)} 題。"
    if ties > 1:
        notice += f" 共 {ties} 種組合同分，依題面固定次序選取一組。"
    audit = dict(
        notice=notice,
        eligible=len(items),
        industry_eligible=sum("path" in p for p in items),
        slots=slots,
        shown=len(chosen),
        value=best[0],
        tied_sets=ties,
        ranking=[
            dict(question=item["question"], **profile, chosen=i in winners)
            for i, (item, profile) in enumerate(zip(items, profiles, strict=True))
        ],
    )
    return chosen + gaps, audit
