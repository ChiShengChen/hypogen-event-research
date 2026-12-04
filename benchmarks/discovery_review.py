"""Create masked review packets and join external ballots to the v1 scorer."""
from collections import Counter
import random

from benchmarks.hypothesis_discovery_v1 import ARMS, D, Q, score


def blind_maps(case_ids, seeds):
    if len(seeds) != 2 or seeds[0] == seeds[1]:
        raise ValueError("two distinct prespecified review seeds required")
    maps = []
    for seed in seeds:
        rng = random.Random(seed)
        mapping = {}
        for case_id in case_ids:
            order = list(ARMS)
            rng.shuffle(order)
            mapping[case_id] = dict(zip("ABCD", order))
        maps.append(mapping)
    return maps


def blind_packet(cases, responses, mapping):
    ids = {case["id"] for case in cases}
    if set(mapping) != ids or set(responses) != set(ARMS):
        raise ValueError("incomplete mapping or arm inventory")
    for arm in ARMS:
        if set(responses[arm]) != ids:
            raise ValueError("incomplete case inventory")
    packet = []
    for case in cases:
        case_id = case["id"]
        assignment = mapping[case_id]
        if set(assignment) != set("ABCD") or set(assignment.values()) != set(ARMS):
            raise ValueError("invalid blind mapping")
        packet.append({"case": case, "responses": {
            label: responses[arm][case_id] for label, arm in assignment.items()}})
    return packet


def report(rows, case_ids):
    result = score(rows, case_ids)
    if not result["complete"]:
        return result
    totals = {arm: {review: Counter() for review in (1, 2)} for arm in ARMS}
    for row in rows:
        distinct = row["distinct"]
        if type(distinct) is not int or not 0 <= distinct <= 3:
            raise ValueError("distinct mechanism count must be 0 through 3")
        total = totals[row["arm"]][row["review"]]
        total.update({key: row[key] for key in Q + D + ("distinct", "major_error", "delivered")})
        total["Q"] += sum(row[k] for k in Q)
        total["D"] += sum(row[k] for k in D)
    return {**result, "totals": totals}
