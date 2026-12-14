"""Render an offline SVG from the published case-level CSVs."""

from csv import DictReader
from html import escape
from research.filing_benchmark import ROOT


def read(name):
    with (ROOT / name).open() as f:
        return list(DictReader(f))


def render():
    rows = read("certificates.csv")
    counts = {r["method"]: r for r in read("top.csv") if r["group"] == "unresolved"}
    pair = next(
        r for r in read("paired.csv") if r["group"] == "all" and r["method"] == "same1"
    )
    n = len(rows)
    sure = sum(bool(r["guaranteed"]) for r in rows)
    assert int(counts["same1"]["n"]) == n - sure
    ink, blue, gold, pale, gray = "#102d43", "#007967", "#ab4808", "#e1e9ed", "#476171"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="980" height="590" viewBox="0 0 980 590" role="img" aria-labelledby="title desc">',
        '<title id="title">Possible leaders versus actual winners</title>',
        '<desc id="desc">Among 48 rows, 27 permit a guaranteed winner. The remaining 21 explain every miss. Bar lengths show correct guesses or guaranteed coverage as labelled.</desc>',
        '<rect width="980" height="590" fill="#f6f9fb"/>',
        '<g font-family="DejaVu Sans, sans-serif">',
    ]

    def text(x, y, label, size=15, c=ink, w=400):
        svg.append(
            f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}" font-weight="{w}">{escape(str(label))}</text>'
        )

    def bar(x, y, a, b, total):
        svg.append(
            f'<rect x="{x}" y="{y}" width="{b}" height="13" rx="3" fill="{pale}"/>'
        )
        svg.append(
            f'<rect x="{x}" y="{y}" width="{b*a/total:.2f}" height="13" rx="3" fill="{blue}"/>'
        )

    text(36, 36, "HYPOGEN    /    CORTEVA 2020–25    /    GPT-6.2-ASTRA", 14, blue, 700)
    text(36, 81, "Knowing the candidates leaves room for error", 32, ink, 700)
    text(
        36,
        116,
        f'Sum-only contrasts      {pair["both"]}/{pair["pairs"]} pairs correct on first pass     ·     {pair["flipped"]} required changes     ·     {pair["false_flips"]} false changes',
        16,
    )
    text(
        36,
        167,
        "One choice per filing row, grouped by what the clues guarantee",
        19,
        ink,
        700,
    )
    for i in range(n):
        color = blue if i < sure else gold
        svg.append(
            f'<rect x="{36+19*i}" y="185" width="15" height="26" rx="2" fill="{color}"/>'
        )
    text(36, 237, f"{sure} with a guaranteed answer · all correct", 16, blue, 700)
    text(36 + 19 * sure, 237, f"{n-sure} unresolved · all misses here", 16, gold, 700)
    for x in [28, 502]:
        svg.append(
            f'<rect x="{x}" y="265" width="449" height="255" rx="10" fill="white" stroke="#d7e4e9"/>'
        )
    text(49, 297, "Actual top choice", 20, ink, 700)
    text(49, 323, "Astra hits on the unresolved rows", 15, gray)
    for i, (label, k) in enumerate(
        [("First call", "same1"), ("Vote of three", "vote"), ("Rephrased", "changed")]
    ):
        y = 364 + i * 43
        hits = int(counts[k]["hits"])
        text(49, y, label)
        bar(183, y - 12, hits, 183, n - sure)
        text(381, y, f"{hits} / {n-sure}", 16, ink, 700)
    text(49, 497, "Same evidence in all three conditions.", 14, gray)
    text(523, 297, "Guaranteed coverage", 20, ink, 700)
    text(523, 323, "Offline enumeration with extra filing evidence", 15, gray)
    for i, (label, k) in enumerate(
        [
            ("Original clues", "guaranteed"),
            ("+ Signs", "sign"),
            ("+ Six-point bins", "bin6"),
            ("+ Three-point bins", "bin3"),
        ]
    ):
        y = 355 + i * 33
        total = sum(bool(r[k]) for r in rows)
        text(523, y, label)
        bar(684, y - 12, total, 156, n)
        text(854, y, f"{total} / {n}", 16, ink, 700)
    text(523, 497, "Each row adds one type of evidence to baseline.", 14, gray)
    text(
        36,
        555,
        "One issuer, six annual batches per condition in the top-choice task. Bins are simulated disclosures.",
        15,
        gray,
    )
    text(
        36,
        578,
        "The left panel scores historical guesses. The right panel requires a winner in every feasible allocation.",
        14,
        gray,
    )
    return "\n".join(svg + ["</g>", "</svg>", ""])


if __name__ == "__main__":
    (ROOT / "results.svg").write_text(render())
