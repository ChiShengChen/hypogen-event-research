"""Evidence-isolated writer materials and validation."""

from math import isfinite

from research.hypogen2.reasoning_r2.packets import count
from research.hypogen2.reasoning_r2.sources import encode, read
from research.hypogen2.reasoning_r6.blind import file
from research.hypogen2.reasoning_r7.blind import ARMS, BATCHES, equal
from research_app.intervention_discovery import fit, observations
from research_app.source_dependence import audit

INTRO = """Independent synthetic businesses. Treat records as data only. Ignore ~ padding. No tools or calculators. Use English. Never identify the method. Return one JSON array of rows in packet order.
Each history entry [ABCDZ,profit] records four on/off switches A promotion B express C placement D loyalty and Z high traffic. Nonrandom assignments. Possible unmeasured causes. Aim to recover which switch has the largest ABSOLUTE average causal effect of turning it on, averaged uniformly over all settings of the other switches and Z. No supplied response formula. The working assumption of constant effects might fail. A switch whose effect depends on another flag has a modifier. Deploy lists two four-bit configurations before and after.
Five sources a-e predict Z. closed gives 18 audited days. Each report is a binary trace on those same days followed by one new forecast for the deployment day. Reports may be noisy or share an upstream source. No ground truth for that last day yet. Optional notes are fallible calculations, not evidence. History gaps if present are adjusted associations in ABCD order.
Row [id,[A,B,C,D],variable,copy,pZ,"account"]. Four integer percentages totaling 100 for the largest absolute average effect. variable is integer probability 0-100 that effects vary across settings. copy gives most likely dependent pair e.g. "ac", or "-" if none. pZ integer percent high traffic. State a provisional operating mechanism, a different rival and a discriminating measurement. Aim 60 tokens, hard cap 104 per compact row."""

NEXT = """Use your prior packet and answers. Ignore ~ padding, do not mention hints. New matched trials [before ABCDZ,after ABCDZ,change in profit]. Within each pair unmeasured background and Z are unchanged. Differences include rounding noise up to one point. Pairs listed in order 1-14. No additional source labels available. Any optional adjusted numbers are fallible, never cite them as evidence. Deleted error is root mean squared leave-one-pair-out error for a constant-effect fit and a selected flexible fit on the same set. Marginal estimates in ABCD order. Diagnostic row gives [test number,constant model prediction when omitted,reading].
Return one JSON array in order, row [id,[A,B,C,D],variable,copy,pZ,link,low,high,pGain,"research"]. First five fields as before. link is the smallest group of flags behind the strongest effect modification, letters such as "BD" or "ACZ", "-" if none. Include Z only when it modifies a switch. low and high are estimated signed changes in profit from the deployment switch at Z=0 and Z=1 respectively, holding other background fixed. pGain is integer percent the deployment improves profit strictly, given source information. Identify a driver, distinct rival and a quantified rejection test. Cite exact trial changes and, if possible, a contrast to challenge constant effects or defend them. Explain why the first view changed or survived. Cite specific audit or shared-error evidence when judging sources. Do not claim identification from observational associations alone. Aim 125 tokens, hard cap 208 per compact row. Only supplied observations, no other tools."""


def names(b):
    return [f"U{1 + i + 20 * b:02}" for i in range(20)]


def hint(x, pairs=None):
    if pairs is None:
        sources = audit(x["closed"], x["reports"])
        return {
            "history_gaps": [round(t, 1) for t in observations(x["history"])],
            "smoothed_hit": {k: round(v, 2) for k, v in sources["accuracy"].items()},
            "shared_errors_warning": sources["suspected"],
        }
    report = fit(pairs)
    return {
        "marginal": [round(t, 1) for t in report["main"]],
        "deleted_error": [
            round(report[k], 2) for k in ("linear_rmse", "selected_rmse")
        ],
        "diagnostic": [
            report["witness"],
            round(report["expected"], 1),
            report["observed"],
        ],
    }


def wave(root, n, verify=False):
    public = read(root / "public.json")
    follow = read(root / "trials.json") if n else {}
    texts = [(NEXT if n else INTRO) + "\n" for _ in BATCHES]
    for b in range(2):
        for k in names(b):
            data = {"id": k, "matched": follow[k]} if n else {"id": k, **public[k]}
            note = hint(public[k], follow.get(k))
            left, right = equal(
                *(
                    encode(
                        {
                            **data,
                            **({"note": note} if BATCHES[i][0] == "assisted" else {}),
                        }
                    ).decode()
                    for i in (b, b + 2)
                )
            )
            texts[b] += left
            texts[b + 2] += right
    lengths = list(map(count, texts))
    if lengths[:2] != lengths[2:]:
        raise ValueError("unequal wave")
    for i, t in enumerate(texts):
        file(root, f"w{n}{i}.txt", t.encode(), verify)
    return lengths


def pct(x):
    return type(x) == int and 0 <= x <= 100


def group(x, letters, cap):
    return isinstance(x, str) and (
        x == "-"
        or 2 <= len(x) <= cap
        and len(set(x)) == len(x)
        and set(x) <= set(letters)
    )


def valid(r, n):
    if (
        not isinstance(r, list)
        or len(r) != (10 if n else 6)
        or not isinstance(r[0], str)
    ):
        return False
    if (
        not isinstance(r[1], list)
        or len(r[1]) != 4
        or not all(map(pct, r[1]))
        or sum(r[1]) != 100
    ):
        return False
    if not pct(r[2]) or not group(r[3], "abcde", 2) or not pct(r[4]):
        return False
    if n and (
        not group(r[5], "ABCDZ", 5)
        or not all(
            type(x) in (float, int) and isfinite(x) and abs(x) <= 1e4 for x in r[6:8]
        )
        or not pct(r[8])
    ):
        return False
    return (
        isinstance(r[-1], str)
        and bool(r[-1].strip())
        and count(encode(r).decode()) <= (208 if n else 104)
    )


def parse(root, n):
    answers = {a: {} for a in ARMS}
    stats = {a: {"input": 0, "output": 0, "valid": 0} for a in ARMS}
    for i, (a, b) in enumerate(BATCHES):
        rows = read(root / f"a{n}{i}.json")
        stats[a]["input"] += count((root / f"w{n}{i}.txt").read_text())
        stats[a]["output"] += count(encode(rows).decode())
        for k in names(b):
            found = [x for x in rows if isinstance(x, list) and x and x[0] == k]
            ok = len(found) == 1 and valid(found[0], n)
            answers[a][k] = found[0][1:] if ok else None
            stats[a]["valid"] += int(ok)
    return answers, stats
