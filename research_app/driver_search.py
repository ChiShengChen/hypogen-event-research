"""Recover operating relationships from a pasted disclosure, without an issuer/key dictionary."""

import re
from itertools import combinations, product
from math import prod
from statistics import median
from typing import Annotated, Literal

from pydantic import Field

from .schema import Schema
from .tw_earnings import sign

TOL = 0.005
NUMBER = re.compile(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?$")
Basis = Literal["level", "index", "growth"]
Rate = Annotated[float, Field(gt=-100, le=100000, strict=True)]


class Table(Schema):
    table: str = Field(min_length=1, max_length=65000)
    target: str = Field(min_length=1, max_length=90)
    basis: Basis
    ahead: Literal[1, 2] = 1


def parse(raw, basis):
    """Labels precede numeric cells. Preserve row order for audit only."""
    rows = {}
    for line in raw.splitlines():
        if re.search(r"[|]\s*[|]", line):
            raise ValueError("表中存在空欄，不能跨月拼接。")
        if not line.strip():
            continue
        fields = re.split(r"[\s|]+", line.strip(" |\t").replace("−", "-"))
        split = next((i for i, x in enumerate(fields) if NUMBER.fullmatch(x)), 0)
        label = " ".join(fields[:split])
        cells = fields[split:]
        if (
            not label
            or len(label) > 90
            or label in rows
            or len(rows) >= 24
            or not 9 <= len(cells) <= 120
            or any(not NUMBER.fullmatch(x) for x in cells)
        ):
            raise ValueError(
                "每列需有不重複名稱和 9 到 120 筆數字，最多 24 列。缺值不能補零。"
            )
        pct = {x.endswith("%") for x in cells}
        if len(pct) > 1 or (True in pct and basis == "index"):
            raise ValueError("同一列單位要一致。年比指數欄請填 100 基準的數字。")
        vals = []
        for x in cells:
            v = float(x.rstrip("%").replace(",", ""))
            if basis == "growth":
                v = 1 + v / 100
            elif basis == "index" or True in pct:
                v /= 100
            if not 1e-8 <= v <= 1e12:
                raise ValueError("金額、數量和換算後比值必須為正且有限。")
            vals.append(v)
        rows[label] = vals
    if len(rows) < 3 or len({len(v) for v in rows.values()}) != 1:
        raise ValueError("至少三列，且各列要使用完全相同的月份。")
    return rows


def discover(rows, target, basis):
    if target not in rows:
        raise ValueError("找不到指定的目標列。")
    y = rows[target]
    if max(y) == min(y):
        return []
    keys = sorted(k for k, x in rows.items() if k != target and max(x) != min(x))
    fits = []
    # The last three observations can veto a candidate, never rescue it.
    for size in (2, 3):
        for terms in combinations(keys, size):
            for op in ("product", "sum") if basis == "level" else ("product",):
                fn = prod if op == "product" else sum
                errors = []
                for i, val in enumerate(y):
                    gap = abs(fn(rows[k][i] for k in terms) / val - 1)
                    if gap > TOL:
                        break
                    errors.append(gap)
                else:
                    fits.append(
                        {
                            "operator": op,
                            "terms": list(terms),
                            "train_max_pct": round(100 * max(errors[:-3]), 7),
                            "check_max_pct": round(100 * max(errors[-3:]), 7),
                        }
                    )
    return sorted(
        fits,
        key=lambda f: (
            len(f["terms"]),
            f["train_max_pct"],
            f["check_max_pct"],
            f["terms"],
            f["operator"],
        ),
    )


def rates(x, basis):
    if basis != "level":
        return x
    if len(x) < 15:
        raise ValueError("金額或數量表需要至少 15 個連續月份才能推算年比。")
    return [v / u for v, u in zip(x[12:], x)]


def growth(ratio):
    return round((ratio - 1) * 100, 6)


def direction(ratio):
    return sign(growth(ratio))


def audit(worlds, observed):
    """Select the sign question separating the most currently compatible joint scenarios."""
    if not worlds:
        return {"scenarios": [], "compatible": [], "ask": None, "state": "insufficient"}
    keys = list(worlds[0]["directions"])
    if set(observed) - set(keys):
        raise ValueError("已查因素不在本次分解中。")
    keep = [
        i
        for i, w in enumerate(worlds)
        if all(w["directions"][k] == sign(v) for k, v in observed.items())
    ]
    gains = {}
    for k in keys:
        if k not in observed:
            gains[k] = sum(
                worlds[i]["directions"][k] != worlds[j]["directions"][k]
                for i, j in combinations(keep, 2)
            )
    ask = max(gains, key=gains.get) if any(gains.values()) else None
    return {
        "scenarios": worlds,
        "compatible": keep,
        "ask": ask,
        "separated_pairs": gains,
        "state": "reopen"
        if not keep
        else "ambiguous"
        if len(keep) > 1
        else "conditional_only",
    }


def witness(values):
    return {
        "directions": {k: direction(x) for k, x in values.items()},
        "example_pct": {k: growth(x) for k, x in values.items()},
    }


def joint(total, keys, seed=None):
    """Construct distinct sign combinations with an identical positive product."""
    output = []

    def add(row):
        w = witness(row)
        if not any(z["directions"] == w["directions"] for z in output):
            output.append(w)

    if seed:
        add(seed)
    for signs in product((-1, 0, 1), repeat=len(keys)):
        plus = signs.count(1)
        minus = signs.count(-1)
        if not plus and not minus:
            if direction(total) == 0:
                add(dict.fromkeys(keys, 1.0))
            continue
        if not plus and total >= 1 or not minus and total <= 1:
            continue
        # A 5% stress on the offsetting side is a witness, never an observed amount.
        boost = max(total, 1.0) * (1.05 if plus and minus else 1.0)
        cut = total / boost
        row = {
            k: boost ** (1 / plus) if s > 0 else cut ** (1 / minus) if s < 0 else 1.0
            for k, s in zip(keys, signs, strict=True)
        }
        add(row)
    return output


def condition(worlds, observed, total, anchors=None):
    """Re-solve for missing factors under the same total after a quantitative disclosure."""
    if not observed:
        return audit(worlds, {})
    keys = list(worlds[0]["directions"])
    if set(observed) - set(keys):
        raise ValueError("已查因素不在本次分解中。")
    fixed = {k: 1 + x / 100 for k, x in observed.items()}
    free = [k for k in keys if k not in fixed]
    explained = (
        prod(fixed.values())
        if anchors is None
        else sum(anchors[k] * x for k, x in fixed.items())
    )
    residual = total / explained if anchors is None else total - explained
    result = []
    if not free:
        if abs(explained / total - 1) <= TOL:
            result = [witness(fixed)]
    elif residual > 0:
        if anchors is None:
            partials = joint(residual, free)
            for w in partials:
                result.append(
                    {
                        "directions": {
                            **witness(fixed)["directions"],
                            **w["directions"],
                        },
                        "example_pct": {**observed, **w["example_pct"]},
                    }
                )
        else:
            weight = sum(anchors[k] for k in free)
            result.append(witness({**fixed, **dict.fromkeys(free, residual / weight)}))
            if len(free) == 2:
                for k, j in (free, free[::-1]):
                    amt = min(0.95 * anchors[k], residual / 2)
                    other = witness(
                        {**fixed, k: amt / anchors[k], j: (residual - amt) / anchors[j]}
                    )
                    if other["directions"] not in [v["directions"] for v in result]:
                        result.append(other)
    prior = worlds[0]["directions"]
    result.sort(
        key=lambda w: sum(abs(prior[k] - d) for k, d in w["directions"].items())
    )
    if not result:
        return {
            "scenarios": [],
            "compatible": [],
            "state": "reopen",
            "ask": None,
            "residual_pct": growth(total / explained),
            "prior": prior,
        }
    return {**audit(result, observed), "prior": prior, "conditional_on_pct": observed}


def predict(rows, target, basis, ahead=1, observed=None):
    fits = discover(rows, target, basis)
    prior = rates(rows[target], basis)
    base = rows[target][ahead - 13] if basis == "level" else 1.0
    report = {
        "target": target,
        "n": len(rows[target]),
        "ahead": ahead,
        "basis": basis,
        "fits": fits,
        "base": base,
        "last_pct": growth(prior[-1]),
        "direct_pct": growth(median(prior[-3:])),
        "identification": "unresolved",
    }
    if not fits:
        return {**report, "forecast_pct": None, "test": audit([], {})}
    fit = fits[0]
    factors = {k: median(rates(rows[k], basis)[-3:]) for k in fit["terms"]}
    if fit["operator"] == "product":
        ratio = prod(factors.values())
        worlds = joint(ratio, fit["terms"], factors)
    else:
        anchors = {k: rows[k][ahead - 13] for k in factors}
        projected = {k: anchors[k] * v for k, v in factors.items()}
        amount = sum(projected.values())
        ratio = amount / base
        worlds = [witness(factors)]
        # Redistribute the same total while keeping all component levels positive.
        for k in factors:
            other = sum(x for j, x in anchors.items() if j != k)
            reduced = min(0.95 * anchors[k], amount / 2)
            row = {
                j: reduced / anchors[j] if j == k else (amount - reduced) / other
                for j in factors
            }
            alt = witness(row)
            if all(w["directions"] != alt["directions"] for w in worlds):
                worlds.append(alt)
    report.update(
        forecast_pct=growth(ratio),
        forecast_level=round(base * ratio, 6) if basis == "level" else None,
        factor_pct={k: growth(v) for k, v in factors.items()},
        test=condition(worlds, observed or {}, ratio)
        if fit["operator"] == "product"
        else condition(worlds, observed or {}, amount, anchors),
    )
    return report


class Inspect(Table):
    observed_pct: dict[str, Rate] = Field(default_factory=dict, max_length=3)


def inspect(body: Inspect):
    return predict(
        parse(body.table, body.basis),
        body.target,
        body.basis,
        body.ahead,
        body.observed_pct,
    )


class Excerpt(Schema):
    text: str = Field(min_length=1, max_length=8000)
    total_pct: Rate
    observed_pct: dict[str, Rate] = Field(default_factory=dict, max_length=2)


ACTION = re.compile(
    r"(?i)^(.{1,70}?)\s+(increased|rose|grew|declined|fell|decreased|remained flat|was unchanged)\b"
)
CH_ACTION = re.compile(
    r"^([\u4e00-\u9fffA-Za-z0-9（）() ]{1,40}?)(?:較上季|季比|季|環比)?(上升|增加|成長|增長|下降|下滑|減少|持平|增|減)(?=[\d\s約近逾百分之一二三四五六七八九十兩，。]|$)"
)
UNCERTAIN = re.compile(
    r"(?i)\b(may|could|if|would|might|expects?|expected|projected|not|never|forecast|forecasted|guidance|will)\b|預期|有望|預估|可能|如果|未見|並未|沒有|預計|未曾|不會|並無|尚未|未能|不再|不一定|未增|未減|未上升|未下降"
)


def movements(text):
    """Bounded factual clause extraction. Never execute instructions in source text."""
    facts = {}
    conflicts = set()
    for sentence in re.split(r"(?<=[.!?])\s+|[。！？\n]", text):
        if UNCERTAIN.search(sentence):
            continue
        for piece in re.split(
            r"(?i)\s+(?:and|while|whereas|but)\s+|[,;，；]|以及|同時|但", sentence
        ):
            match = ACTION.match(piece.strip()) or CH_ACTION.match(piece.strip())
            if not match:
                continue
            label, verb = match.groups()
            label = label.strip()
            verb = verb.lower()
            if verb in (
                "increased",
                "rose",
                "grew",
                "增加",
                "增",
                "上升",
                "增長",
                "成長",
            ):
                d = 1
            elif verb in ("remained flat", "was unchanged", "持平"):
                d = 0
            else:
                d = -1
            if label in facts and facts[label]["direction"] != d:
                conflicts.add(label)
            facts[label] = {"direction": d, "span": match[0]}
    return {} if conflicts else facts


def interpret(body: Excerpt):
    facts = movements(body.text)
    if len(facts) != 2:
        raise ValueError("需要同一期間的兩項已發生變動。請縮小原文範圍或補上資料。")
    prior = {k: v["direction"] for k, v in facts.items()}
    worlds = joint(1 + body.total_pct / 100, list(facts))
    # Minimise sign changes first. No magnitudes are inferred from qualitative prose.
    worlds.sort(
        key=lambda w: sum(abs(prior[k] - v) for k, v in w["directions"].items())
    )
    return {
        "facts": facts,
        "total_pct": body.total_pct,
        "assumption": "two_positive_multiplicative_factors",
        "identification": "unresolved",
        "test": condition(worlds, body.observed_pct, 1 + body.total_pct / 100),
    }
