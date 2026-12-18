"""Shared issuer budgets with fixed allocation, sequential stopping and optional evidence reweighting."""

from dataclasses import dataclass
from decimal import Decimal as D
from decimal import localcontext
from random import Random
from typing import Literal

from pydantic import AwareDatetime, Field, StrictBool, model_validator

from . import active_forecast as active
from . import adaptive_routing as route
from . import economic_forecast as econ
from . import sequential_forecast as seq
from .base_filing import BaseFiling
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


STOP_NOTICE = (
    "歷史批次試算，美元／股。每家先查營收，只有預期降低的 EPS 絕對誤差高於門檻才追加。"
    "每次採信調整的一半。未查到有效數字仍計一次，並停止查該公司。"
    "門檻代表查證成本的等值誤差，並非實際收費。沒有自動登記或外部搜尋。"
)


class Batch(Schema):
    snapshots: list[Snapshot] = Field(min_length=1, max_length=100)
    pool: PeerPool | None = None
    additional_budget: int = Field(strict=True, ge=0, le=200)
    cutoff: AwareDatetime | None = None
    policy: Policy | Literal["stop", "adaptive", "think_or_ask"] = "reserve"
    cost_eps: D | None = Field(default=None, ge=0, max_digits=16, decimal_places=8)
    rethink_cost_eps: D | None = Field(default=None, ge=0, max_digits=16, decimal_places=8)
    baseline_mode: Literal["unchanged", "statistical", "tagged", "adaptive", "seasonal"] = "unchanged"
    acquisition_guard: Literal["off", "downside", "veto", "calibrated", "multistep"] = "off"
    compare_reuse: StrictBool = False
    audit_order: StrictBool = False
    base_filings: dict[str, BaseFiling] = Field(default_factory=dict, max_length=100)
    seed: int = Field(default=27, strict=True, ge=0, le=2**32 - 1)

    @model_validator(mode="after")
    def disjoint(self):
        limit = 2 if self.policy in ("adaptive", "think_or_ask") else 1
        if self.additional_budget > limit * len(self.snapshots):
            raise ValueError(f"每家公司最多追加 {limit} 項")
        if self.cost_eps is not None and self.policy not in ("stop", "adaptive", "think_or_ask"):
            raise ValueError("只有可提早停止的策略能設定查證門檻")
        if self.acquisition_guard != "off" and self.policy != "think_or_ask":
            raise ValueError("查證風險控制限停手、重估或查新欄位策略使用")
        if self.audit_order and self.policy != "think_or_ask":
            raise ValueError("查證順序檢查限停手、重估或查新欄位策略使用")
        if self.rethink_cost_eps is not None and self.policy != "think_or_ask":
            raise ValueError("只有重估策略能設定重估成本")
        if self.baseline_mode != "unchanged" and self.policy != "think_or_ask":
            raise ValueError("基準檢查限停手、重估或查新欄位策略使用")
        if (self.base_filings or self.compare_reuse) and self.baseline_mode == "unchanged":
            raise ValueError("請先啟用基準檢查")
        if not self.base_filings.keys() <= {book.issuer for book in self.snapshots}:
            raise ValueError("基準科目含未選取的公司")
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


def prefix_samples(replay, signal, *, paid=None):
    """Replay the paid prefix, with up to one additional scaled signal after revenue."""
    observed = {"revenue": signal}
    before = replay.predictions(["revenue"])
    if paid:
        if len(paid) != 1 or "revenue" in paid or not paid.keys() <= seq.DRIVERS.keys():
            raise ValueError("Invalid additional signal")
        observed.update(paid)
        full = replay.predictions(observed)
        before = [(a + b) / 2 if a is not None and b is not None else None for a, b in zip(before, full)]
    weights = {id(r): w for r, w in seq.weights(replay.rows, observed)}
    rows = [
        (i, s, weights[id(s)])
        for i, s in enumerate(replay.rows)
        if before[i] is not None and id(s) in weights
    ]
    peers = sum(w for _, s, w in rows if s.issuer != replay.issuer)
    samples = []
    for i, s, w in rows:
        if s.issuer != replay.issuer:
            w = 4 * w / peers
        residual = s.season.target.eps - before[i]
        samples.append((i, residual, econ.scale(s.season.base), w))
    return observed, before, samples


def expected_gain(before, samples, proposal, fraction, scale):
    """Unavailable proposals retain their sample weight and contribute zero improvement."""
    gain = D(0)
    support = 0
    total = sum(w for _, _, _, w in samples)
    for i, err, unit, w in samples:
        if proposal[i] is None:
            continue
        support += 1
        revised = err - fraction * (proposal[i] - before[i])
        change = (abs(err) - abs(revised)) / unit
        gain += w * max(D("-.05"), min(D(".05"), change))
    return (gain * scale / total if total else D(0)), support


def history(replay, signal, base, *, paid=None):
    observed, before, samples = prefix_samples(replay, signal, paid=paid)
    if len(samples) < 3:
        return None, [], len(samples)
    scale = econ.scale(base)
    risk = tail_mean([(abs(err) / unit, w) for _, err, unit, w in samples]) * scale
    candidates = []
    for key in seq.DRIVERS:
        if key in observed:
            continue
        after = replay.predictions([*observed, key])
        gain, support = expected_gain(before, samples, after, D(".5"), scale)
        if support >= 3:
            candidates.append(
                dict(
                    driver=key,
                    label=seq.DRIVERS[key][0],
                    check=seq.DRIVERS[key][2],
                    gain_eps=fmt(gain),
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


@dataclass
class Update:
    answer: dict
    inputs: dict
    paid: dict
    proposal: dict


def attempt(reader, driver, prior=None):
    """Read exactly one event field and move halfway from the current to the full proposal."""
    if driver == "revenue" or driver not in seq.DRIVERS:
        raise ValueError("Invalid follow-up")
    if prior is not None and (not prior.answer["applied"] or len(prior.paid) != 1 or driver in prior.paid):
        raise ValueError("Invalid or repeated follow-up")
    paid = prior.paid.copy() if prior else {}
    with localcontext() as ctx:
        ctx.prec = 60
        delta, value = seq.signal(reader.event, reader.previous, driver)
        proposal = None
        if delta is not None:
            paid[driver] = delta
            proposal = reader.replay.predict(
                reader.base, reader.previous.revenue, {"revenue": reader.growth, **paid}, reader.beta
            )
        a = prior.inputs if prior else reader.inputs
        b = proposal["inputs"] if proposal else a
        updated = combine(a, b, D(".5"))
        answer = dict(
            driver=driver,
            applied=bool(proposal),
            observed=value,
            full_eps=fmt(seq.eps(b)),
            eps=fmt(seq.eps(updated)),
            failure=None if proposal else "缺可比數字" if delta is None else "外推超出可用範圍",
        )

        return Update(answer, updated, paid, b)


def extra(reader, driver):
    return attempt(reader, driver).answer


def rerank(reader, update):
    """Condition the next ranking only on the paid observation and pre-event history."""
    if not update.answer["applied"] or len(update.paid) != 1:
        return []
    with localcontext() as ctx:
        ctx.prec = 60
        scaled = seq.scaled(update.paid, reader.previous.revenue)
        return history(reader.replay, reader.growth, reader.base, paid=scaled)[1]


def bid(item):
    return D(item.get("adjusted_gain_eps", item["gain_eps"]))


def incremental(item, alternative):
    if "total_value_eps" in item:
        return D(item["total_value_eps"])
    if "calibration" in item:
        return D(item["calibration"]["value_eps"])
    return bid(item) - (D(alternative["opportunity_eps"]) if alternative else D(0))


def best_action(cards, menus, fallbacks=None):
    """Only visible bids and the cost of forgoing each fallback. No event readers."""
    eligible = (k for k, menu in menus.items() if menu)

    def priority(k):
        return -incremental(menus[k][0], fallbacks[k] if fallbacks else None), cards[k]["cik"]

    issuer = min(eligible, key=priority, default=None)
    if issuer is None:
        return None
    return {"issuer": issuer, **menus[issuer][0]}


def schedule(
    cards,
    readers,
    budget,
    *,
    revisit,
    cost,
    fallback=None,
    guard="off",
    baseline_mode="unchanged",
    rethink_cost=D(0),
    common_bonus=False,
    audit_order=False,
):
    """None disables stopping for the forced research control. The product always supplies a price."""
    if type(budget) is not int or not 0 <= budget <= len(cards) * (2 if revisit else 1):
        raise ValueError("Invalid additional budget")
    if cost is not None and (not cost.is_finite() or cost < 0):
        raise ValueError("Invalid price")
    menus = {k: v["candidates"] for k, v in cards.items()}
    if fallback and cost is None:
        raise ValueError("Rethinking requires an explicit ask price")
    fallbacks = {k: fallback(k, None) for k in cards} if fallback else {}
    if guard not in ("off", "downside", "veto", "calibrated", "multistep") or (
        guard != "off" and not fallback
    ):
        raise ValueError("Invalid acquisition guard")
    multistep = guard == "multistep"
    if (multistep and not revisit) or (common_bonus and not multistep):
        raise ValueError("Continuation requires a two-step policy")
    checks = {k: [] for k in cards}
    one_slot = {}

    def guarded(k, prior):
        from . import acquisition_guard as ag

        if not menus[k]:
            return
        reader = readers[k]
        if guard == "calibrated" or multistep:
            from . import voi_calibration as voi

            context = dict(
                cik=cards[k]["cik"],
                cutoff=reader.event.filed.isoformat(),
                scale=D(fmt(econ.scale(reader.base))),
                mode=baseline_mode,
                cost=cost,
                rethink_cost=rethink_cost,
            )
            menus[k] = voi.rank(menus[k], fallbacks[k], stage=2 if prior else 1, **context)
            if multistep and prior is None and budget >= 2 and not cards[k].get("focus_driver"):
                from . import multistep_voi

                one_slot[k] = menus[k]
                menus[k] = multistep_voi.plan(menus[k], common_bonus=common_bonus, **context)
            checks[k].append(ag.describe(menus[k]))
            return
        with localcontext() as ctx:
            ctx.prec = 60
            paid = seq.scaled(prior.paid, reader.previous.revenue) if prior else None
            menus[k] = ag.rank(
                reader.replay,
                reader.growth,
                econ.scale(reader.base),
                paid,
                menus[k],
                fallbacks[k],
                cost,
                substitute=guard == "downside",
            )
        checks[k].append(ag.describe(menus[k]))

    if guard != "off":
        for k in cards:
            guarded(k, None)
        initial = menus.copy()
    states = {}
    steps = []
    reserved = None
    while True:
        # A first purchase cannot earn continuation credit after the last pair of slots is gone.
        if one_slot and budget - len(steps) < 2:
            from . import acquisition_guard as ag

            for k, menu in one_slot.items():
                if k not in states:
                    initial[k] = menus[k] = menu
                    checks[k][0] = ag.describe(menu)
            one_slot.clear()
        bids = {reserved: menus[reserved]} if reserved is not None else menus
        best = best_action(cards, bids, fallbacks)
        reserved = None
        if best and fallback:
            alternative = fallbacks[best["issuer"]]
            surplus = incremental(best, alternative) - cost
            best.update(fallback=alternative, surplus_eps=fmt(surplus))
        if len(steps) >= budget:
            reason = "budget"
            break
        if not best:
            reason = "exhausted"
            break
        if cost is not None and (D(best["surplus_eps"]) <= 0 if fallback else D(best["gain_eps"]) <= cost):
            reason = "alternative" if fallback else "cost"
            break
        issuer = best["issuer"]
        prior = states.get(issuer)
        reader = readers[issuer]
        update = attempt(reader, best["driver"], prior)
        states[issuer] = update
        # An explicit one-field hypothesis cannot justify an unrelated continuation.
        again = revisit and prior is None and not cards[issuer].get("focus_driver")
        menus[issuer] = rerank(reader, update) if again else []
        if fallback:
            fallbacks[issuer] = fallback(issuer, update)
            if guard != "off":
                guarded(issuer, update)
        if multistep and prior is None and len(steps) + 1 < budget and menus[issuer]:
            # The realized second bid is recomputed only after buying the actual first field.
            if D(menus[issuer][0]["surplus_eps"]) > 0:
                reserved = issuer
        steps.append(
            dict(
                step=len(steps) + 1,
                **best,
                before_eps=prior.answer["eps"] if prior else cards[issuer]["anchor_eps"],
                answer=update.answer,
                next_candidates=menus[issuer],
            )
        )
    path = dict(steps=steps, stopped=reason, next_action=best)
    if fallback:
        path["terminal"] = fallbacks
    if guard != "off":
        path.update(initial=initial, guard_checks=checks)
    if audit_order:
        from . import order_audit

        path["order_checks"] = {
            k: order_audit.evaluate(readers[k], state.paid)
            for k, state in states.items()
            if len(state.paid) == 2 and state.answer["applied"]
        }
    return path


def sequential(batch, as_of, cards, readers, *, common_bonus=False):
    cost = D(".01") if batch.cost_eps is None else batch.cost_eps
    revisit = batch.policy != "stop"
    options = {}
    fallback = None
    notice = STOP_NOTICE
    if batch.policy == "think_or_ask":
        from . import think_or_ask

        rethink_cost = batch.rethink_cost_eps or D(0)
        fallback = think_or_ask.choices(cards, readers, rethink_cost)
        notice = think_or_ask.NOTICE
        options["rethink_cost_eps"] = fmt(rethink_cost)
    path = schedule(
        cards,
        readers,
        batch.additional_budget,
        revisit=revisit,
        cost=cost,
        fallback=fallback,
        guard=batch.acquisition_guard,
        baseline_mode=batch.baseline_mode,
        rethink_cost=batch.rethink_cost_eps or D(0),
        common_bonus=common_bonus,
        audit_order=batch.audit_order,
    )
    steps = path["steps"]
    selected = {}
    result = {k: dict(**v, reason=None, followups=[], eps=v["anchor_eps"]) for k, v in cards.items()}
    if batch.acquisition_guard != "off":
        from . import acquisition_guard as ag

        initial, checks = path.pop("initial"), path.pop("guard_checks")
        for k, row in result.items():
            row.update(candidates=initial[k], guard_checks=checks[k])
        options.update(
            acquisition_guard=batch.acquisition_guard,
            blocked_bids=sum(c["blocked"] for v in checks.values() for c in v),
            substituted=sum(s["original_rank"] != 1 for s in steps),
            guard_fingerprint=digest(dict(initial=initial, checks=checks)),
        )
        if batch.acquisition_guard in ("calibrated", "multistep"):
            from . import voi_calibration as voi

            options.update(
                calibration_archive=voi.ARCHIVE,
                promoted_bids=sum(
                    D(c["raw_surplus_eps"]) <= 0 < D(c["surplus_eps"]) for v in checks.values() for c in v
                ),
            )
            if batch.acquisition_guard == "multistep":
                from . import multistep_voi

                notice += multistep_voi.NOTICE
                planned = [s for s in steps if "continuation" in s]
                options.update(
                    planned_first=len(planned),
                    switched_first=sum(s["v32_rank"] != 1 for s in planned),
                    enabled_first=sum(D(s["calibration"]["value_eps"]) <= cost for s in planned),
                )
            else:
                notice += voi.NOTICE
        else:
            notice += ag.NOTICE
    for step in steps:
        issuer = step["issuer"]
        selected.setdefault(issuer, []).append(step["step"])
        item = result[issuer]
        item["reason"] = batch.policy
        item["followups"].append(step["step"])
        item["eps"] = step["answer"]["eps"]
    if fallback:
        for k, choice in path.pop("terminal").items():
            result[k].update(decision=choice, eps=choice["eps"])
        options["rethought"] = sum(r["decision"]["action"] == "rethink" for r in result.values())
    return dict(
        version="27.9" if fallback else "27.8",
        **options,
        as_of=as_of.isoformat(),
        purpose="historical_replay",
        policy=batch.policy,
        cost_eps=fmt(cost),
        requested=batch.additional_budget,
        allocated=len(steps),
        unused=batch.additional_budget - len(steps),
        queries=len(cards) + len(steps),
        failed=sum(not s["answer"]["applied"] for s in steps),
        fingerprint=digest(cards),
        selection=selected,
        cases=result,
        **path,
        notice=notice,
    )


def run(batch, as_of, *, focus=None):
    if batch.cutoff is not None:
        if batch.cutoff > as_of:
            raise EarningsError("批次截止時間不得晚於報告截點")
        as_of = batch.cutoff
    cards, readers = prepare(batch, as_of)
    if focus is not None:
        issuer, driver = focus
        if issuer not in cards or driver not in ("gross_margin", "opex", "tax_rate"):
            raise EarningsError("原題查證的公司或財報欄位不適用")
        card = cards[issuer]
        card["focus_driver"] = driver
        card["candidates"] = [row for row in card["candidates"] if row["driver"] == driver]
    if batch.policy in ("stop", "adaptive", "think_or_ask"):
        result = sequential(batch, as_of, cards, readers)
        if batch.baseline_mode != "unchanged":
            from . import comparable_baseline

            result = comparable_baseline.apply(result, batch, readers)
        if batch.acquisition_guard != "off":
            result["version"] = {"multistep": "33", "calibrated": "32"}.get(batch.acquisition_guard, "31")
        if batch.audit_order:
            from . import order_audit

            checks = result.pop("order_checks")
            for k, row in result["cases"].items():
                check = checks.get(k)
                if not check:
                    row["order_audit"] = dict(status="unavailable" if k in checks else "needs_two")
                    continue
                shift = D(row["eps"]) - D(row["decision"]["eps"])
                pair = order_audit.adjusted(check, shift)
                if pair["forward"] != row["eps"]:
                    row["order_audit"] = dict(status="unavailable")
                    continue
                row["order_audit"] = dict(
                    status="ok",
                    pair=pair["pair"],
                    forward=pair["forward"],
                    reverse=pair["reverse"],
                    symmetric=pair["symmetric"],
                    difference=fmt(D(pair["reverse"]) - D(pair["forward"])),
                )
        return result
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
