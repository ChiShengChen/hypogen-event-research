"""Bounded, local, post-review repairs. Never ask the generator to change a verdict."""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, localcontext
import json
import os
import re

from . import evidence_verification as ev


def configure(identity):
    def flag(name, default):
        value = os.getenv(name, default).strip().lower()
        if value not in ("true", "false", "on", "off", "1", "0"):
            raise ValueError(f"{name} must be on or off")
        return value in ("true", "on", "1")

    if not flag("RESEARCH_EVIDENCE_REPAIR", "off"):
        return
    if flag("RESEARCH_REPAIR_EXTERNAL_SEARCH", "off"):
        raise ValueError("Evidence repair supports only existing disclosures")
    if not flag("RESEARCH_REPAIR_NUMERICAL_VERIFICATION", "on"):
        raise ValueError("Evidence repair requires numerical verification")
    rounds = int(os.getenv("RESEARCH_REPAIR_MAX_ROUNDS", "2"))
    budget = int(os.getenv("RESEARCH_REPAIR_TOKEN_BUDGET", "3000"))
    if not 0 <= rounds <= 5 or not 0 <= budget <= 1000000:
        raise ValueError("Repair rounds must be 0..5 and token budget 0..1000000")
    identity["evidence_verification"] = ev.PROFILE
    identity["evidence_repair"] = dict(version=1, max_rounds=rounds, token_budget=budget,
                                       local_retrieval=flag("RESEARCH_REPAIR_LOCAL_RETRIEVAL", "on"),
                                       rewrite=flag("RESEARCH_REPAIR_REWRITE", "on"),
                                       external_search=False, numerical_verification=True)


def labels(text):
    result = {m[0].upper() for m in ev.METRIC.finditer(text)}
    if result.intersection({"總營收", "合併營收"}):
        result.add("營收")
    return result


def index_sources(packet):
    cutoff = datetime.fromisoformat(packet["as_of"])
    index = defaultdict(list)
    for row in packet["evidence"]:
        if (row["kind"] != "disclosure" or row["synthetic"]
                or not ev.CITATION.fullmatch(row["id"])
                or any(not row.get(k) or datetime.fromisoformat(row[k]) > cutoff
                       for k in ("published_at", "obtained_at"))):
            continue
        text = ev.normalize(row["quote"], cutoff.year)
        metrics = list(ev.metric_values(text))
        for value in ev.amounts(text):
            # A single digit is too ambiguous for automatic citation recovery.
            if len(re.sub(r"\D", "", value)) < 2:
                continue
            names = {name for name, nums in metrics if value in nums}
            index[value].append((row["id"], names))
    return index


def candidate(value, text, index, documents):
    hits = index.get(value, [])
    if len(hits) != 1:
        return None
    ref, names = hits[0]
    if ref.split(":")[0] not in documents:
        return None
    if names.intersection({"總營收", "合併營收"}):
        names = names | {"營收"}
    # Prefer the metric right next to the value over other measures in the sentence.
    normalized = text.translate(ev.TRANSLATE)
    for metric in ev.METRIC.finditer(normalized):
        tail = normalized[metric.end():]
        if re.match(r"\s*(?:為|達|是|由|[=<>≤≥:：])?\s*" + re.escape(value) + r"(?![\d.%])", tail):
            if metric[0].upper() not in names:
                return None
    return ref if names & labels(text) else None


def clarify(text):
    # Parenthesize a positive subtrahend only after an explicit operating variable.
    # Leave signed observations, inequalities and fully numeric equations intact.
    return re.sub(r"([（(](?:本季|本期|當季)\s*(?:RPM|ASM|合併營收|營業費用|客運收入)\s*[−－-])"
                  r"\s*(\d+(?:\.\d+)?)(?=[）)]\s*[×*/÷／])", r"\1（\2）", text)


IMPLIED_COST_LABEL = "隱含營業總成本及費用"


def bridge(refs, sources):
    """Only derive the implied expense from an explicitly paired comparative baseline."""
    for ref in refs:
        m = re.search(r"((?:上年|去年)第[一二三四]季)基準。合併營收 (\d+(?:\.\d+)?)，營業利益 (-?\d+(?:\.\d+)?)(?=，|。|$)",
                      sources[ref])
        if m and len(m[2]) + len(m[3]) < 40:
            with localcontext() as ctx:
                ctx.prec = 80
                cost = Decimal(m[2]) - Decimal(m[3])
            return f"。依 {ref} 核算{m[1]}{IMPLIED_COST_LABEL}（合併營收減營業利益） {m[2]}－（{m[3]}）＝{cost:f}。"
    return ""


def expense_bridge(refs, sources):
    """A narrow bridge for paired quarterly amounts, never mix filings or units."""
    paired = defaultdict(dict)
    patterns = {
        "total": r"本年(第[一二三四]季)成本風險。合併營業費用由上年 (\d{1,18}) 變為 (\d{1,18})。",
        "fuel": r"(第[一二三四]季)燃油費用上年 (\d{1,18})，本年 (\d{1,18})。",
    }
    for ref in sorted(refs):
        for key, pattern in patterns.items():
            m = re.fullmatch(pattern, sources.get(ref, ""))
            if m:
                pair = paired[(ref.split(":")[0], m[1])]
                if key in pair:
                    return ""
                pair[key] = (int(m[2]), int(m[3]))
    complete = [(quarter, pair) for (_, quarter), pair in paired.items() if len(pair) == 2]
    if len(complete) != 1:
        return ""
    quarter, pair = complete[0]
    a, b = pair["total"]
    x, y = pair["fuel"]
    if x > a or y > b:
        return ""
    return (f"。{quarter}同口徑年增額拆解。總營業費用變化 {b}－{a}＝{b-a}。"
            f"燃油費用變化 {y}－{x}＝{y-x}。"
            f"非燃油營業費用變化 （{b}－{y}）－（{a}－{x}）＝{(b-y)-(a-x)}。")


def propose(case, decision, fields, index, sources, config):
    """Apply one round to copies, preserving reviewer patches and original constraints."""
    draft, review = case.model_copy(deep=True), decision.model_copy(deep=True)
    refs = list(draft.evidence_ids)
    documents = {ref.split(":")[0] for ref in refs}
    patches = {p.field: p for p in review.patches}
    changes = {}
    for key, problem in fields.items():
        if not problem["errors"]:
            continue
        name = key.split(".")[-1]
        is_review = key.startswith("review.")
        if name.startswith("conditions["):
            text = draft.conditions[int(name[11:-1])]
        elif is_review:
            text = getattr(review, name)
        else:
            text = patches[name].value if name in patches else getattr(draft, name)
        rewrite = config["rewrite"]
        updated = clarify(text) if rewrite and name in ("scale_basis_or_gap", "mechanism", "baseline") else text
        if updated != text:
            if name in patches:
                patches[name].value = updated
            else:
                setattr(draft, name, updated)
            changes[key] = updated
        if not config["local_retrieval"]:
            continue
        missing = [v for v, linked in problem["links"].items() if not linked]
        found = {candidate(v, text, index, documents) for v in missing}
        if not found or None in found:
            continue
        if is_review:
            if not rewrite:
                continue
            # An explicit list must also retain earlier implicit supporting paragraphs.
            linked = {ref for ids in problem["links"].values() for ref in ids}
            add = sorted((found | linked) - set(problem["citations"]))
            if add:
                updated = text + "（補引 " + "、".join(add) + "）"
                setattr(review, name, updated)
                changes[key] = updated
        elif len(set(refs) | found) <= 4:
            refs.extend(sorted(found - set(refs)))
    if refs != draft.evidence_ids:
        draft.evidence_ids = refs
        changes["evidence_ids"] = refs
        if config["rewrite"]:
            name = "scale_basis_or_gap"
            previous = patches[name].value if name in patches else draft.scale_basis_or_gap
            note = bridge(refs, sources)
            if note and note not in previous:
                updated = previous.rstrip("。") + note
                if name in patches:
                    patches[name].value = updated
                else:
                    draft.scale_basis_or_gap = updated
                changes[name] = updated
    if changes and config["rewrite"]:
        # Only strengthen a check that already mentions both components.
        text = review.check_now
        if "燃油" in text and "費用" in text:
            note = expense_bridge(set(ev.CITATION.findall(text)) or refs, sources)
            if note and note not in text:
                review.check_now = text.rstrip("。") + note
                changes["review.check_now"] = review.check_now
    return draft, review, changes


class Loop:
    def __init__(self, config, packet):
        self.config = config
        self.index = index_sources(packet) if (config["local_retrieval"] and config["max_rounds"] and config["token_budget"]) else {}
        self.audit = dict(config=config, spent=0, unit="utf8_byte_upper_bound", calls=0, attempts={})

    def run(self, side, case, decision, fields, packet, sources, grade):
        log = self.audit["attempts"][side] = dict(rounds=[], stop="round_limit",
                                                 initial_errors=ev.errors(fields))
        draft, review = case, decision
        for _ in range(self.config["max_rounds"]):
            if self.audit["spent"] >= self.config["token_budget"]:
                log["stop"] = "budget"
                break
            draft, review, edits = propose(draft, review, fields, self.index, sources, self.config)
            if not edits:
                log["stop"] = "no_progress"
                break
            ids = set(draft.evidence_ids)
            for name, value in edits.items():
                if name.startswith("review."):
                    ids.update(ev.CITATION.findall(value))
            payload = [edits, {k: sources[k] for k in sorted(ids) if k in sources}]
            size = len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode())
            if self.audit["spent"] + size > self.config["token_budget"]:
                log["stop"] = "budget"
                break
            self.audit["spent"] += size
            fields = {}
            final, gap = grade(draft, review, packet, sources, verification=fields)
            log["rounds"].append(dict(edits=edits, cost=size, errors=ev.errors(fields), gap=gap))
            if final:
                log["stop"] = "verified"
                log["original_review"] = decision.model_dump(mode="json")
                return final, review, fields
            if not ev.errors(fields):
                log["stop"] = "other_gate"
                break
        log["unresolved_fields"] = sorted(name for name, info in fields.items() if info["errors"])
        return None
