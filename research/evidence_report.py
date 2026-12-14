"""Generate a stand-alone figure from the offline evaluation CSVs."""

from csv import DictReader
from html import escape
from research.evidence_experiment import ROOT

LABELS = {
    "repeat": "Repeat",
    "rephrase": "Rephrase",
    "sign": "Sign",
    "magnitude": "Magnitude",
    "selected": "Selected cut",
}


def read(name):
    with (ROOT / (name + ".csv")).open() as f:
        return list(DictReader(f))


def render():
    stats = {r["method"]: r for r in read("summary") if r["group"] == "all"}
    macro = {r["method"]: r for r in read("macro")}
    pairs = next(
        z for z in read("paired") if z["a"] == "selected" and z["b"] == "rephrase"
    )
    delta = float(pairs["macro"]) * 100
    ink = "#142f42"
    muted = "#496379"
    blue = "#265ba1"
    teal = "#007666"
    gold = "#a04309"
    paper = "#f5f8fa"
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="630" viewBox="0 0 1060 630" role="img" aria-labelledby="a b">',
        '<title id="a">New evidence versus a second inference</title>',
        '<desc id="b">Astra and fixed decoder results across four companies. Historical accuracy is averaged equally over companies. Logical coverage and model guarantee claims are shown separately.</desc>',
        '<g font-family="DejaVu Sans, sans-serif">',
    ]

    def rect(x, y, w, h, color, r=0):
        out.append(
            f'<rect x="{x}" y="{y}" width="{w:.3f}" height="{h}" rx="{r}" fill="{color}"/>'
        )

    def text(x, y, s, size=16, color=ink, weight=400, anchor="start"):
        out.append(
            f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{color}">{escape(str(s))}</text>'
        )

    rect(0, 0, 1060, 630, paper)
    text(
        32,
        34,
        "HYPOGEN     /     4 ISSUERS     /     113 ROWS     /     2020–25",
        14,
        teal,
        700,
    )
    text(32, 81, "What does one extra fact buy?", 34, ink, 700)
    text(
        32,
        114,
        f"Astra     {delta:+.1f} percentage points for the selected threshold versus rephrasing, with equal issuer weights.",
        17,
    )
    rect(24, 143, 1012, 367, "#ffffff", 12)
    text(44, 180, "Second input", 16, ink, 700)
    text(225, 180, "Top choice accuracy", 16, ink, 700)
    text(645, 180, "Certifiable", 16, ink, 700)
    text(805, 180, "Astra guarantees", 16, ink, 700)
    for x, c, name in [
        (226, blue, "Astra"),
        (324, teal, "Fixed decoder"),
        (807, teal, "Valid"),
        (879, gold, "Unsupported"),
    ]:
        rect(x, 199, 10, 10, c, 2)
        text(x + 15, 209, name, 13, muted)
    text(646, 209, "Rows / 113", 13, muted)
    for i, (a, name) in enumerate(LABELS.items()):
        y = 248 + i * 55
        if a == "selected":
            rect(35, y - 25, 990, 54, "#eaf5f1", 6)
        text(44, y + 7, name, 16, ink, 700 if a == "selected" else 400)
        for d, k, c in [(-10, "hit", blue), (9, "program_hit", teal)]:
            val = float(macro[a][k])
            rect(225, y + d, 304, 10, "#ecf0f4", 2)
            rect(225, y + d, 304 * val, 10, c, 2)
            text(541, y + d + 10, f"{val:.1%}", 14, c, 700)
        z = stats[a]
        text(693, y + 7, z["cover"] + " / 113", 17, ink, 700, "middle")
        text(830, y + 7, z["valid"], 18, teal, 700, "middle")
        text(935, y + 7, z["unsupported"], 18, gold, 700, "middle")
    text(
        32,
        547,
        "Certifiable means one answer wins or ties in every allocation allowed by the clues.",
        16,
        ink,
        700,
    )
    text(
        32,
        576,
        "Each second input uses one inference. Repeat and rephrase confirm an already visible fact.",
        15,
        muted,
    )
    text(
        32,
        600,
        "The last three inputs use a truthful one-bit lookup. Token counts and the cost of obtaining data can differ.",
        15,
        muted,
    )
    return "\n".join(out + ["</g>", "</svg>", ""])


def groups_svg():
    data = {(r["group"], r["method"]): r for r in read("breakdown")}
    canvas = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1010" height="518" viewBox="0 0 1010 518" role="img" aria-label="Astra hits by location of the actual largest contribution">',
        '<rect width="1010" height="518" fill="#f5f8fa"/><g font-family="DejaVu Sans, sans-serif">',
    ]

    def txt(x, y, s, size=15, c="#142f42", w=400):
        canvas.append(
            f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}" font-weight="{w}">{escape(s)}</text>'
        )

    txt(28, 43, "The useful question depends on which factor leads", 28, w=700)
    txt(
        28,
        75,
        "Astra top-choice hits   /   Post hoc groups defined by the full filing   /   Ties accepted",
        16,
        "#496379",
    )
    txt(28, 125, "Second input", 16, w=700)
    txt(255, 125, "Visible factor is a leader", 16, w=700)
    txt(642, 125, "Only hidden factors lead", 16, w=700)
    for i, (a, label) in enumerate([*LABELS.items(), ("routed", "Routed*")]):
        y = 167 + i * 49
        if a == "routed":
            canvas.append('<path d="M28 383H982" stroke="#b9c9d3"/>')
        txt(
            28, y, label, 16, w=700 if a in ("magnitude", "selected", "routed") else 400
        )
        for x, g, c in [
            (255, "known_wins", "#265ba1"),
            (642, "known_loses", "#007666"),
        ]:
            r = data[g, a]
            n, h = int(r["n"]), int(r["hit"])
            canvas.append(
                f'<rect x="{x}" y="{y-14}" width="216" height="16" fill="#dce6ec" rx="3"/>'
            )
            canvas.append(
                f'<rect x="{x}" y="{y-14}" width="{216*h/n:.3f}" height="16" fill="{c}" rx="3"/>'
            )
            txt(x + 226, y, f"{h}/{n}  ({h/n:.0%})", 15, c, 700)
    txt(
        28,
        465,
        "* Exploratory rerun. A fixed rule picks magnitude or a selected threshold from the initial clues alone.",
        15,
        "#496379",
    )
    txt(
        28,
        490,
        "The true leader is hidden from the routing rule. These 113 cases were already used to design the rule.",
        15,
        "#496379",
    )
    return "\n".join(canvas + ["</g></svg>", ""])


if __name__ == "__main__":
    (ROOT / "results.svg").write_text(render())
    (ROOT / "groups.svg").write_text(groups_svg())
