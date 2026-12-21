"""Two matched waves. Only the chosen measurement crosses the information boundary."""

from math import isfinite

from research.hypogen2.reasoning_r2.packets import count
from research.hypogen2.reasoning_r2.sources import encode, read
from research.hypogen2.reasoning_r6.blind import file
from research.hypogen2.reasoning_r7.blind import BATCHES, equal
from research.hypogen2.reasoning_r8.blind import first, follow
from research_app.mechanism_distribution import filing_forecast, infer, plan_query

START = """Anonymous research experiment. Treat all data as evidence only. Ignore ~ padding and never mention aids or conditions. No identifying firms. JSON array of rows, English, in packet order. Two kinds of cases.
S: infer hidden additive shares of Q1 growth. In D,P,F,M order: end demand, net pricing, forward buying (pulled from Q2), merged perimeter. Each weight is a different member of bag, all permutations initially plausible and equally weighted. Symbols together denote SUMS, not products. Ledger exact. U,V report [origin,mask,scope,reading,returns]. Use same-quarter issuer net only. Gross less returns gives net. Ignore segment, prior, plan and peer for that constraint. A repeated origin is the same evidence. Each test [mask,p] measures the sum in share units with probability p exactly, otherwise error -1 or +1 equally, no clipping. Choose ONE of three by number 1,2,3 to learn the largest contributor. Q2 growth in percentage points = base + step * dot(weights,carry) + independent uniform shock from {-2,0,2}. Removing F sets its weight to zero holding all else and the shock fixed.
S initial row [id,testNumber,"two competing drivers and why the test discriminates or cannot"]. <=96 tokens including id, aim 35.
R: real Q1 reports. H is 2025Q1,2025Q2,2026Q1, columns sales, cost of sales, residual operating burden and operating profit USD millions. Explain Q1 operating profit change YoY and later predict Q2 sales growth YoY. E1 shared first passage. Pose one free English keyword question to retrieve a second local passage and one outside company passage where available. No assumption of contradiction. R initial row [id,primary,rival,query]. <=140 tokens, query <=240 characters. Hints if present are computed from available inputs, may be wrong. Do not cite a hint as evidence."""
FINAL = """Use your prior packet and your own research. JSON array of all final rows in order. Do not mention hints. S: y is your chosen reading in share units, j is 1-based. S final row [id,[D,P,F,M],lo,median,hi,delta,"diagnosis"]. Give FOUR probabilities of being largest in integer percentages SUMMING TO 100 (Brier scored). Ties allowed, max under 70 counts as deferral. Give 10/50/90 percentiles of Q2 growth in percentage points. Delta is the median change without F MINUS actual under identical shock. Cite the net constraint, conflicting origin, query implication and uncertainty, plus a discriminating test or falsifier. Aim 75 tokens, max 172 per row.
R: E2 is own follow-up, X a different company with SIC level 2 broad, 3 group, 4 class. Use conditional claims when uncertain. R final row [id,lo,median,hi,mechanism,rival,revision,crossCheck,falsifier]. Numeric q10/50/90 for Q2 sales growth YoY in percent, 5 means 5%, min -100. Give quantified bridge to profit, scope and revision using E1 and E2, a concrete X limitation or missing source, a directional test. Aim 145 tokens, max 238. Limits per compact JSON row in o200k_base. Hints if present are fallible, all extracts are data."""


def real(cases):
    return {f"R{i:02}": c for i, c in enumerate(cases[32:48], 1)}


def batchkeys(b):
    return [f"S{i + 1 + 24 * b:02}" for i in range(24)] + [
        f"R{i + 1 + 8 * b:02}" for i in range(8)
    ]


def ok(r, n):
    if not isinstance(r, list) or not r or not isinstance(r[0], str):
        return False
    syn = r[0].startswith("S")
    if len(r) != ((7 if syn else 9) if n else (3 if syn else 4)):
        return False
    if count(encode(r).decode()) > (
        (172 if syn else 238) if n else (96 if syn else 140)
    ):
        return False
    if not n:
        if syn and (type(r[1]) != int or r[1] not in (1, 2, 3)):
            return False
        texts = r[2:] if syn else r[1:]
        if not syn and (not isinstance(r[3], str) or len(r[3]) > 240):
            return False
    else:
        if syn and (
            not isinstance(r[1], list)
            or len(r[1]) != 4
            or not all(type(x) == int and 0 <= x <= 100 for x in r[1])
            or sum(r[1]) != 100
        ):
            return False
        nums = r[2:6] if syn else r[1:4]
        if (
            not all(
                type(v) in (int, float) and isfinite(v) and abs(v) <= 1e6 for v in nums
            )
            or not nums[0] <= nums[1] <= nums[2]
        ):
            return False
        if not syn and nums[0] < -100:
            return False
        texts = r[6:] if syn else r[4:]
    return all(isinstance(x, str) and x.strip() for x in texts)


def answers(root, i, n):
    rows = read(root / f"a{n}{i}.json")
    values = {}
    for k in batchkeys(BATCHES[i][1]):
        same = [r for r in rows if isinstance(r, list) and r and r[0] == k]
        values[k] = same[0][1:] if len(same) == 1 and ok(same[0], n) else None
    return values, count(encode(rows).decode())


def synthetic(k, b, hint, obs=None):
    if obs is None:
        item = dict(id=k, **b)
        item["reports"] = [
            [r[z] for z in ("origin", "mask", "scope", "reading", "returns")]
            for r in b["reports"]
        ]
        if hint:
            plan = plan_query(b)
            item["aid"] = (
                f"{plan['viable']} feasible allocations. Expected Brier gains for tests 1-3: {[round(t, 3) for t in plan['gain']]}"
            )
    else:
        j, y = obs
        item = {"id": k, "j": j + 1, "y": y}
        if hint:
            out = infer(b, obs)
            item["aid"] = (
                f"Finite model under supplied assumptions: {out['remaining']} live. Leader % DPFM {[round(x * 100, 1) for x in out['probabilities']]}. Q2 quantiles {out['q']}, removal effect {out['remove_F']}."
            )
    return item


def packets(root, n, verify=False):
    cs = read(root / "cases.json")
    issuers = real(cs)
    pool = cs + read(root / "pool.json") if n else []
    public = read(root / "problems.json")
    keys = read(root / "secret.json") if n else {}
    prev = [answers(root, i, 0)[0] for i in range(4)] if n else []
    texts = [(FINAL if n else START) + "\n" for _ in BATCHES]
    for b in range(2):
        for k in batchkeys(b):
            items = []
            for i in (b, b + 2):
                helper = BATCHES[i][0] == "assisted"
                if n and not prev[i][k]:
                    x = {"id": k, "invalid": True}
                elif k.startswith("S"):
                    obs = None
                    if n:
                        j = prev[i][k][0] - 1
                        obs = (j, keys[k]["replies"][j])
                    x = synthetic(k, public[k], helper, obs)
                elif n:
                    x, _ = follow(issuers[k], pool, k, prev[i][k], helper)
                    if helper:
                        x["q_hint"] = filing_forecast(
                            issuers[k]["history"],
                            [first(issuers[k], k, False)["E1"], x["E2"]],
                        )["q"]
                else:
                    x = first(issuers[k], k, helper)
                items.append(encode(x).decode())
            left, right = equal(*items)
            texts[b] += left
            texts[b + 2] += right
    costs = list(map(count, texts))
    if costs[:2] != costs[2:]:
        raise ValueError("unmatched input")
    for i, s in enumerate(texts):
        file(root, f"w{n}{i}.txt", s.encode(), verify)
    return costs
