"""V27.7. A fixed number of extra observations shared across a historical issuer batch."""

from dataclasses import dataclass
from decimal import Decimal as D
from decimal import localcontext
from random import Random
from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from . import active_forecast as active
from . import adaptive_routing as route
from . import economic_forecast as econ
from . import sequential_forecast as seq
from .earnings import EarningsError
from .earnings_baseline import fmt
from .economic_inputs import PeerPool
from .enrichment import digest
from .evidence_update import combine
from .schema import Schema
from .sec_quarters import Quarter, Snapshot

Policy = Literal["gain", "reserve", "risk", "random"]
NOTICE = (
    "歷史批次試算，美元／股。每家先查營收，再分配指定數目的追加欄位，固定採信一半。"
    "風險為歷史誤差最大兩成權重的平均。固定額度可能選到預期改善為負的項目。"
    "未查到有效數字仍計一次。沒有自動登記或外部搜尋。"
)


class Batch(Schema):
    snapshots: list[Snapshot] = Field(min_length=1, max_length=100)
    pool: PeerPool | None = None
    additional_budget: int = Field(strict=True, ge=0, le=100)
    cutoff: AwareDatetime | None = None
    policy: Policy = "reserve"
    seed: int = Field(default=27, strict=True, ge=0, le=2**32 - 1)

    @model_validator(mode="after")
    def disjoint(self):
        if self.additional_budget > len(self.snapshots):
            raise ValueError("每家公司最多追加一項")
        for field in ("cik", "issuer"):
            keys = {getattr(b, field) for b in self.snapshots}
            if len(keys) != len(self.snapshots):
                raise ValueError("同一公司只能計一次")
            if self.pool and keys.intersection(getattr(p.snapshot, field) for p in self.pool.peers):
                raise ValueError("參考公司與待查公司不可重複")
        return self


def tail_mean(losses):
    """Average the largest fifth of the weight, splitting the boundary observation."""
    mass = sum(w for _, w in losses) / D(5)
    if mass <= 0:
        raise ValueError("Empty loss distribution")
    remaining = mass
    total = D(0)
    for loss, w in sorted(losses, reverse=True):
        take = min(remaining, w)
        total += take * loss
        remaining -= take
        if not remaining:
            break
    return total / mass


def history(replay, signal, base):
    """Only the paid revenue change and older quarters enter the ranking."""
    before = replay.predictions(["revenue"])
    weights = {id(r): w for r, w in seq.weights(replay.rows, {"revenue": signal})}
    rows = [
        (i, s, weights[id(s)])
        for i, s in enumerate(replay.rows)
        if before[i] is not None and id(s) in weights
    ]
    peers = sum(w for _, s, w in rows if s.issuer != replay.issuer)
    scale = econ.scale(base)
    samples = []
    for i, s, w in rows:
        if s.issuer != replay.issuer:
            w = 4 * w / peers
        residual = s.season.target.eps - before[i]
        samples.append((i, residual, econ.scale(s.season.base), w))
    if len(samples) < 3:
        return None, [], len(samples)
    risk = tail_mean([(abs(err) / unit, w) for _, err, unit, w in samples]) * scale
    total = sum(w for _, _, _, w in samples)
    candidates = []
    for key in seq.DRIVERS:
        if key == "revenue":
            continue
        after = replay.predictions(["revenue", key])
        gain = D(0)
        support = 0
        for i, err, unit, w in samples:
            if after[i] is None:
                continue
            support += 1
            revised = err - (after[i] - before[i]) / 2
            change = (abs(err) - abs(revised)) / unit
            gain += w * max(D("-.05"), min(D(".05"), change))
        if support >= 3:
            candidates.append(
                dict(
                    driver=key,
                    label=seq.DRIVERS[key][0],
                    check=seq.DRIVERS[key][2],
                    gain_eps=fmt(gain * scale / total),
                    support=support,
                )
            )
    candidates.sort(key=lambda a: D(a["gain_eps"]), reverse=True)
    return fmt(risk), candidates, len(samples)


@dataclass
class Pending:
    event: Quarter
    previous: Quarter
    base: Quarter
    beta: D
    replay: route.Replay
    inputs: dict
    growth: D


def prepare(batch, as_of):
    """Return separate planning data and private readers. Read one revenue observation per issuer."""
    cards, readers = {}, {}
    with localcontext() as ctx:
        ctx.prec = 60
        for book in sorted(batch.snapshots, key=lambda s: s.cik):
            req = active.Request(strategy="v27", snapshot=book, pool=batch.pool, adoption="half")
            try:
                event, previous, base, past = active.context(active.visible(req, as_of), as_of, None)
            except EarningsError as e:
                raise EarningsError(f"{book.issuer}：{e}") from e
            samples, fit, beta = econ.training_set(req, as_of, event, past)
            replay = route.Replay(samples, book.issuer, fit["industry"], event.filed)
            growth, _ = seq.signal(event, previous, "revenue")
            result = replay.predict(base, previous.revenue, {"revenue": growth}, beta)
            risk, ranking, support = history(replay, growth, base)
            anchor = result["inputs"] if result else active.baseline(base)
            if not result:
                ranking = []
            cards[book.issuer] = dict(
                cik=book.cik,
                period=event.end.isoformat(),
                quarter=event.fp,
                revenue_growth=fmt(growth),
                anchor_eps=fmt(seq.eps(anchor)),
                anchor_applied=bool(result),
                risk_eps=risk,
                history=support,
                candidates=ranking,
            )
            readers[book.issuer] = Pending(event, previous, base, beta, replay, anchor, growth)
    return cards, readers


def allocate(cards, additional_budget, policy: Policy, seed=27):
    """Pure allocator. No reader, filing, second signal or subsequent outcome is accessible."""
    if type(additional_budget) is not int or not 0 <= additional_budget <= len(cards):
        raise ValueError("Invalid additional budget")
    eligible = sorted((k for k, v in cards.items() if v["candidates"]), key=lambda k: cards[k]["cik"])
    limit = min(additional_budget, len(eligible))
    gain = sorted(eligible, key=lambda k: D(cards[k]["candidates"][0]["gain_eps"]), reverse=True)
    risk = sorted(eligible, key=lambda k: D(cards[k]["risk_eps"]), reverse=True)
    if policy == "random":
        return dict.fromkeys(Random(seed).sample(eligible, limit), "random")
    if policy not in ("gain", "reserve", "risk"):
        raise ValueError("Unknown allocation policy")
    reserve = limit if policy == "risk" else (limit + 2) // 3 if policy == "reserve" else 0
    selected = dict.fromkeys(risk[:reserve], "risk")
    for k in gain:
        if len(selected) == limit:
            break
        if k not in selected:
            selected[k] = "gain"
    return selected


def extra(reader, driver):
    """Charge one attempted check. Never try another driver after failure."""
    with localcontext() as ctx:
        ctx.prec = 60
        delta, value = seq.signal(reader.event, reader.previous, driver)
        proposal = None
        if delta is not None:
            proposal = reader.replay.predict(
                reader.base, reader.previous.revenue, {"revenue": reader.growth, driver: delta}, reader.beta
            )
        a = reader.inputs
        b = proposal["inputs"] if proposal else a
        return dict(
            driver=driver,
            applied=bool(proposal),
            observed=value,
            full_eps=fmt(seq.eps(b)),
            eps=fmt(seq.eps(combine(a, b, D(".5")))),
            failure=None if proposal else "缺可比數字" if delta is None else "外推超出可用範圍",
        )


def run(batch, as_of):
    if batch.cutoff is not None:
        if batch.cutoff > as_of:
            raise EarningsError("批次截止時間不得晚於報告截點")
        as_of = batch.cutoff
    cards, readers = prepare(batch, as_of)
    selected = allocate(cards, batch.additional_budget, batch.policy, batch.seed)
    result = {}
    for ticker, card in cards.items():
        check = extra(readers[ticker], card["candidates"][0]["driver"]) if ticker in selected else None
        result[ticker] = dict(
            **card,
            reason=selected.get(ticker),
            followup=check,
            eps=check["eps"] if check else card["anchor_eps"],
        )
    return dict(
        version="27.7",
        as_of=as_of.isoformat(),
        purpose="historical_replay",
        policy=batch.policy,
        seed=batch.seed if batch.policy == "random" else None,
        requested=batch.additional_budget,
        allocated=len(selected),
        unused=batch.additional_budget - len(selected),
        queries=len(cards) + len(selected),
        failed=sum(1 for k in selected if not result[k]["followup"]["applied"]),
        fingerprint=digest(cards),
        selection=selected,
        cases=result,
        notice=NOTICE,
    )
