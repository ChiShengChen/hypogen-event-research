"""Allocate an incremental evidence budget across stance drafts after V4."""
from .marginal_value import channels
from .token_efficiency import serialize, V7
from .learned_value import predict


def token_count():
    try:
        import tiktoken
    except ImportError:
        return None
    try:
        encoding = tiktoken.get_encoding("o200k_base")
    except (OSError, ValueError):
        return None
    return lambda text: len(encoding.encode_ordinary(text))


def allocate(packet, initial, identity, *, engine=None, equal=False, force_spend=False):
    """Rank marginal value per token. Equal quotas and forced spending are offline controls."""
    rows = packet["evidence"]
    panels = initial.copy()
    budget = identity.get("token_extra_budget", 128)
    spent = dict.fromkeys(panels, 0)
    log = dict(budget=budget, spent=spent, remaining=budget, steps=[], encoding="o200k_base")
    learned = identity.get("token_efficiency") == V7
    if learned:
        log["cost_per_100"] = identity.get("token_cost_per_100", 0.1)
    if not budget or len(rows) > 64 or all(len(p) == len(rows) for p in panels.values()):
        log["stop"] = "zero_budget" if not budget else "large_packet" if len(rows) > 64 else "full"
        return panels, log

    count = token_count()
    if count is None:
        log["stop"] = "tokenizer_unavailable"
        return panels, log
    from .stance_evidence import SUBSET_NOTE
    from .adapters import Live, Codex
    from .competing import DRAFT, Proposal

    log["format"] = "live" if isinstance(engine, Live) else "codex" if isinstance(engine, Codex) else "generic"
    focus = set() if learned else channels(packet["event_text"])
    tags = {r["id"]: set() if learned else channels(r["quote"]) for r in rows}

    def size(side, panel):
        data = dict(packet, evidence=panel, stance=side)
        instruction = DRAFT + (SUBSET_NOTE if len(panel) < len(rows) else "")
        if isinstance(engine, Live):
            return sum(count(m["content"]) for m in engine._messages(Proposal, instruction, data))
        if isinstance(engine, Codex):
            return count(engine._prompt(instruction, data))
        return count(serialize(data, identity)) + count(instruction)

    baseline = {s: size(s, p) for s, p in panels.items()}
    quota = {s: budget // len(panels) + int(i < budget % len(panels))
             for i, s in enumerate(panels)}

    def options(side):
        ids = {r["id"] for r in panels[side]}
        covered = set().union(*(tags[i] for i in ids))
        for row in rows:
            ref = row["id"]
            signals = tags[ref]
            extra = signals - covered
            if ref in ids or (not learned and not extra):
                continue
            trial = [r for r in rows if r["id"] in ids or r["id"] == ref]
            total = max(0, size(side, trial) - baseline[side])
            delta = total - spent[side]
            if learned:
                gain = predict(rows, panels[side], row)
                net = gain - log["cost_per_100"] * max(0, delta) / 100
                step = dict(stance=side, id=ref, predicted_hits=gain, net=net, tokens=delta)
                yield (net / max(1, delta), net, -delta), step, trial
                continue
            units = len(extra) + len(extra & focus)
            step = dict(stance=side, id=ref, added=sorted(extra), units=units, tokens=delta)
            yield (units / max(1, delta), units, -delta), step, trial

    choices = {s: list(options(s)) for s in panels}
    while True:
        feasible = (item for s, offers in choices.items() for item in offers
                    if item[1]["tokens"] <= (quota[s] - spent[s] if equal else log["remaining"]))
        best = max(feasible, key=lambda item: item[0], default=None)
        if best is None:
            log["stop"] = "budget" if any(choices.values()) else ("full" if learned else "no_new_channel")
            return panels, log
        _, step, trial = best
        side = step["stance"]
        if learned and not force_spend and step["net"] <= 0:
            log.update(stop="nonpositive_gain", rejected=step)
            return panels, log
        panels[side] = trial
        spent[side] += step["tokens"]
        log["remaining"] = budget - sum(spent.values())
        log["steps"].append(step)
        choices[side] = list(options(side))
