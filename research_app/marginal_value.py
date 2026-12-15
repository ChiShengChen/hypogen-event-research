"""Greedy add-back of previously unseen economic mechanisms after V4 selection."""
import re

# Overlapping channels are intentional. Count each channel once per stance.
CHANNELS = {
    "demand": r"需求|訂單|接單|\bdemand\b|\borders?\b",
    "supply": r"供應鏈|supply chain|供應商|瓶頸|短缺|供應能力|supplier|bottleneck|shortage",
    "competition": r"競爭|替代|市佔|competit|substitut|market share",
    "price": r"價格|售價|提價|降價|單價|\bpric(?:es?|ing)\b",
    "margin": r"毛利|成本|利潤|\bmargins?\b|\bcosts?\b|\bprofits?\b",
    "recognition": r"認列|交付|驗收|recognition|delivery|acceptance",
    "regulation": r"許可|管制|監管|license|regulat|export control",
    "capacity": r"產能|量產|擴產|capacity|mass production",
}


def channels(text):
    return {key for key, pattern in CHANNELS.items() if re.search(pattern, text, re.I)}


def expand(packet, panels, measure, price):
    """Restore one ID across all stances per step, including changes in cache sharing."""
    rows = packet["evidence"]
    # Exact reserialization per offer is expensive for large disclosure packets.
    if not price or len(rows) > 64:
        return panels, dict(value_chars=price, steps=[], final=measure(panels),
                            skipped="zero_value" if not price else "large_packet")
    signals = {r["id"]: channels(r["quote"]) for r in rows}
    focus = channels(packet["event_text"])
    history = []
    current = measure(panels)
    while True:
        ids = {s: {r["id"] for r in panel} for s, panel in panels.items()}
        covered = {s: set().union(*(signals[i] for i in refs)) for s, refs in ids.items()}
        offers = []
        best = None
        for ref, tags in signals.items():
            if all(ref in refs for refs in ids.values()):
                continue
            new = {s: sorted(tags - covered[s]) for s in panels if ref not in ids[s]}
            units = sum(1 + int(tag in focus) for extra in new.values() for tag in extra)
            trial = {s: [r for r in rows if r["id"] in refs or r["id"] == ref]
                     for s, refs in ids.items()}
            cost = measure(trial)
            delta = cost["score"] - current["score"]
            gain = price * units - delta
            offers.append(dict(id=ref, new=new, units=units, delta_score=delta, net=gain))
            if gain > 0 and (best is None or gain > best[0]):
                best = gain, ref, trial, cost
        if offers:
            history.append(dict(offers=offers, restored=best[1] if best else None))
        if best is None:
            break
        _, _, panels, current = best
    return panels, dict(value_chars=price, steps=history, final=current)
