"""Synthetic question-selection pairs. Every answer is decided by enumeration."""

from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
V4 = HERE.parents[2] / "objective_feedback" / "v4"
MODELS = ("qwen", "llama")
BUDGET = 192
INSTRUCTIONS = {
    "direct": "Choose the one public metric that best determines if operating profit rose or fell.",
    "contrast": "Choose the one public metric that separates profit gains from losses across all cases.",
}
# event, two measures X/Y, per-unit gain/loss, two possible half-widths for X/Y
# Nominal contributions cancel. Regime 0 gives X the larger weighted range,
# regime 1 gives Y the larger weighted range. Never expose the regime to a model.
EVENTS = (
    ("A retailer starts a promotion.", "new orders", "lost orders", 4, 2, ((8, 10), (6, 16))),
    ("A bank tests a rewards plan.", "new accounts", "reward payments", 2, 5, ((25, 6), (12, 10))),
    ("A streaming firm adds a tier.", "upgrades", "cancellations", 3, 6, ((24, 10), (14, 9))),
    ("A courier changes its routes.", "hours saved", "extra trips", 5, 1, ((6, 24), (4, 36))),
    ("A hotel changes its packages.", "new bookings", "refunds", 3, 4, ((12, 7), (16, 13))),
    ("A factory changes its process.", "hours saved", "defective parts", 2, 2, ((20, 8), (6, 16))),
)


def identify(ax, ay, xs, ys):
    outcomes = [(x, y, ax * x - ay * y) for x, y in product(xs, ys)]
    assert len(outcomes) == 4 and all(p != 0 for _, _, p in outcomes)
    assert {p > 0 for _, _, p in outcomes} == {True, False}
    # An answer resolves the sign iff both values of the hidden field imply the same sign.
    winners = []
    for i, options in enumerate((xs, ys)):
        if all(len({row[2] > 0 for row in outcomes if row[i] == v}) == 1 for v in options):
            winners.append("XY"[i])
    assert len(winners) == 1
    return winners[0]


def trials():
    for i, (event, x, y, ax, ay, widths) in enumerate(EVENTS):
        for j, (sx, sy) in enumerate(widths):
            xs = (240 // ax - sx, 240 // ax + sx)
            ys = (240 // ay - sy, 240 // ay + sy)
            answer = identify(ax, ay, xs, ys)
            assert answer == "XY"[j]
            for flip, order in enumerate(("XY", "YX")):
                for arm, instruction in INSTRUCTIONS.items():
                    prompt = (
                        f"{instruction}\n{event} The change in operating profit is exactly "
                        f"{ax} * X - {ay} * Y dollars. X is {x}, either {xs[0]} or {xs[1]}. "
                        f"Y is {y}, either {ys[0]} or {ys[1]}. All four combinations are possible. "
                        "You can check just one public figure.\n"
                        f"A: What is the reported value of {order[0]}?\n"
                        f"B: What is the reported value of {order[1]}?\nAnswer A or B only."
                    )
                    yield dict(event=i, regime=j, flip=flip, arm=arm,
                               gold="AB"[order.index(answer)], prompt=prompt)


def frame(model, text):
    if model == "llama":
        return ("<|begin_of_text|><|start_header_id|>system<|end_header_id|>\n\n"
                "Choose one label.<|eot_id|><|start_header_id|>user<|end_header_id|>\n\n" + text,
                "<|eot_id|><|start_header_id|>assistant<|end_header_id|>\n\n")
    assert model == "qwen"
    return ("<|im_start|>system\nChoose one label.<|im_end|>\n<|im_start|>user\n" + text,
            "<|im_end|>\n<|im_start|>assistant\n")
