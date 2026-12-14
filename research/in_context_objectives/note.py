"""Build the English technical note after both complete replays. Requires Liberation fonts."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.lib.utils import ImageReader
from figures import (
    HERE,
    RESULTS,
    MODEL,
    NAMES,
    read,
    overall,
    paired_plot,
    gaps,
    TEAL,
    INK,
    MUTED,
)

LINK = "https://github.com/ChiShengChen/hypogen-event-research"
CODE = LINK + "/tree/main/research/in_context_objectives"
FONTS = Path("/usr/share/fonts/truetype/liberation")
for name, f in [
    ("Body", "Serif-Regular"),
    ("Bold", "Serif-Bold"),
    ("UI", "Sans-Regular"),
    ("Title", "Sans-Bold"),
]:
    pdfmetrics.registerFont(TTFont(name, str(FONTS / f"Liberation{f}.ttf")))
pdfmetrics.registerFontFamily("Body", normal="Body", bold="Bold")
W, H = letter
M = 40
CW = W - 2 * M
c = canvas.Canvas(
    str(HERE / "Hypogen_Objectives.pdf"),
    pagesize=letter,
    pageCompression=1,
    invariant=1,
)
c.setTitle("When should a language model revise its hypothesis?")
c.setAuthor("Hypogen research project")
c.setSubject("Inference-time objectives, packet-level comparisons and an exact solver")
summ = [read(m) for m in MODEL]
contr = [read(m, "comparisons") for m in MODEL]
sel = [read(m, "selector") for m in MODEL]
budget = [json.loads((RESULTS / m / "usage.json").read_text()) for m in MODEL]
wit = [json.loads((RESULTS / m / "witnesses.json").read_text()) for m in MODEL]
case = json.loads((RESULTS / "asml.json").read_text())["result"]


def text(x, y, t, font="UI", size=10, color=INK, right=False):
    c.setFont(font, size)
    c.setFillColor(HexColor(color))
    draw = c.drawRightString if right else c.drawString
    draw(x, H - y, t)


def rule(y):
    c.setStrokeColor(HexColor("#CCDADD"))
    c.setLineWidth(0.65)
    c.line(M, H - y, W - M, H - y)


def page(n, k, title):
    text(M, 32, "HYPOGEN    /    RESEARCH NOTE     •     15 DEC 2026", "Title", 9, TEAL)
    text(W - M, 32, k.upper(), "Title", 9, MUTED, True)
    rule(42)
    text(M, 76, title, "Title", 21)
    rule(753)
    text(M, 771, "Methods, checksums and model responses on GitHub", "UI", 9, TEAL)
    c.linkURL(CODE, (M, H - 774, M + 245, H - 761), relative=0)
    text(
        W - M,
        771,
        f"INFERENCE-TIME OBJECTIVES      /      {n} of 5",
        "Title",
        8.7,
        MUTED,
        True,
    )


def section(y, title):
    text(M, y + 13, title, "Title", 13, TEAL)
    return y + 20


def body(y, txt, size=11.4):
    par = Paragraph(
        txt,
        ParagraphStyle(
            "p",
            fontName="Body",
            fontSize=size,
            leading=size * 1.265,
            textColor=HexColor(INK),
        ),
    )
    _, h = par.wrap(CW, 800)
    par.drawOn(c, M, H - y - h)
    return y + h + 7


def band(y, s):
    c.setFillColor(HexColor("#ECF5F3"))
    c.rect(M, H - y - 28, CW, 28, fill=1, stroke=0)
    text(M + 9, y + 18, s, "Title", 10.5, TEAL)
    return y + 36


def table(y, rows, widths, step=20, left=(0,), size=9.4):
    assert sum(widths) == CW
    for i, row in enumerate(rows):
        c.setFillColor(HexColor(INK if i == 0 else ("#F0F5F6" if i % 2 else "#FFFFFF")))
        c.rect(M, H - y - step, CW, step, fill=1, stroke=0)
        x = M
        for j, (s, w) in enumerate(zip(row, widths, strict=True)):
            font = "Title" if i == 0 or j == 0 else "UI"
            if pdfmetrics.stringWidth(s, font, size) > w - 8:
                raise ValueError((s, w))
            text(
                x + 6 if j in left else x + w - 6,
                y + 0.5 * step + 0.34 * size,
                s,
                font,
                size,
                "#FFFFFF" if i == 0 else INK,
                j not in left,
            )
            x += w
        y += step
    rule(y)
    return y + 10


def img(y, name):
    image = ImageReader(str(tmp / (name + ".png")))
    w, h = image.getSize()
    h = h * CW / w
    c.drawImage(image, M, H - y - h, width=CW, height=h)
    return y + h + 6


def finish(y):
    print("content bottom", int(y))
    if y > 748:
        raise ValueError("content overrun")
    c.showPage()


def f(s):
    return f"{float(s):.2f}"


def signed(s):
    return f"{float(s):+.2f}"


def interval(row):
    return f"[{f(row['lo'])}, {f(row['hi'])}]"


def decision(row):
    return "met" if float(row["lo"]) > 0 and float(row["p"]) < 0.05 else "missed"


def start():
    page(1, "Evidence summary", "When should a language model revise its hypothesis?")
    y = body(
        94,
        "<b>Question.</b> A model compresses a known economic mechanism into a rule that can be falsified by future observations. Can a verifier improve that rule by showing the model exactly where it fails? A5 and A6 share their initial draft. We vary feedback over two revisions and apply the same final selection policy to every arm.",
    )
    y = band(
        y,
        "48 synthetic tasks     /     12 paired packets     /     3 drafts per arm     /     2 model aliases",
    )
    y = img(y, "overview")
    y = section(
        y, "Primary endpoint   /   score alone versus score plus counterexamples"
    )
    rows = [
        [
            "Model",
            "A5 error",
            "A6 error",
            "Benefit (pp)",
            "95% interval",
            "Exact p",
            "Criterion",
        ]
    ]
    for name, ss, cc in zip(NAMES, summ, contr):
        t = cc[0]
        rows.append(
            [
                name,
                f(ss[5]["T3"]) + "%",
                f(ss[6]["T3"]) + "%",
                signed(t["gain_pp"]),
                interval(t),
                f"{float(t['p']):.4f}",
                decision(t),
            ]
        )
    y = table(y, rows, [71, 63, 63, 77, 102, 75, 81])
    y = body(
        y,
        "Positive differences favor targeted feedback. Astra is the primary run. Terra is a separate descriptive replication. A positive result requires the paired interval to lie above zero and a two-sided sign-flip p-value below 0.05. We do not pool the runs.",
    )
    y = body(
        y,
        "<b>Finding.</b> Astra did not meet the primary criterion. All 48 initial A6 rules already minimized error over the known uniform domain. Selecting on a subset created incentives to trade unseen mistakes for visible gains.",
    )
    y = body(
        y,
        "<b>Scope.</b> All mechanisms are supplied or recoverable from words. A direct solver can use the known distribution. These measurements concern rule approximation and selection. They do not establish open-ended discovery, trading performance or a change to model weights.",
    )
    finish(y)


def design():
    page(2, "Design and estimand", "What changes between model calls?")
    y = body(
        94,
        "Each packet contains one independently parameterized event per family. Future indices x and y are uniform integers from 0 to 10. Positive consequences require a strictly positive net effect. In each event, 60 of 121 grid points form the visible verifier set S. The remaining 61 form the held-out set T. No model receives the partition or a test score.",
    )
    y = table(
        y,
        [
            ["Family", "Net effect", "Comparison"],
            ["Supply", "(a + x)(b + y) − k", "Shipment contribution vs. overhead"],
            [
                "Outsourcing",
                "k − (a + x)(b − y)",
                "Avoided overhead vs. external premium",
            ],
            [
                "Refinancing",
                "a(b + y) − c(d − x) − k",
                "Interest saved vs. new interest and fees",
            ],
            [
                "Compute",
                "min(a + x, c)(b + y) − k",
                "Savings at available capacity vs. fixed cost",
            ],
        ],
        [108, 172, 252],
        left=(0, 1, 2),
    )
    y = body(
        y,
        "A card has three integers. It predicts a benefit when y reaches the left threshold if x is below split s, and the right threshold otherwise. Ten splits and twelve options for each threshold give 1,440 cards. Zero always triggers and eleven never does. The loss is the fraction of incorrect binary predictions.",
    )
    y = section(y, "Three proposals per task, one common rule for choosing a draft")
    y = table(
        y,
        [
            ["Arm", "Context at inference time", "Question addressed"],
            [
                "A0",
                "Independent native responses",
                "How much can resampling accomplish?",
            ],
            ["A1", "Verbal instructions and prior draft", "Does self-revision help?"],
            ["A2", "A1 plus the equation", "Does explicit notation help?"],
            ["A3", "A2 plus two solved examples", "Do demonstrations help?"],
            ["A4", "A2 plus three computed points", "Do exact probes help?"],
            ["A5", "A4 plus prior mistake count on S", "Is a scalar objective enough?"],
            ["A6", "A5 plus targeted errors on S", "Does targeting mistakes help?"],
            [
                "R",
                "A5 plus as many random points as A6",
                "Is there value beyond more examples?",
            ],
        ],
        [52, 240, 240],
        step=18.5,
        left=(0, 1, 2),
    )
    y = body(
        y,
        "A4, A5, A6 and R start from the same draw. Revisions use each arm’s latest draft. A6 receives at most one false positive and one false negative, chosen by largest absolute effect within type. R samples from S with the same count, independently of its own errors. A3 and A4 branch separately from A2.",
    )
    y = body(
        y,
        "<b>Selection.</b> Keep the earliest card with minimum visible error. A candidate can be rejected for selection and still become the next context. The verifier therefore changes both the distribution of proposals and the final choice. All runs use low reasoning effort, structured output, fresh calls and no external tools during generation.",
    )
    y = body(
        y,
        "<b>Reproducibility.</b> The protocol was committed at 261e2ab and the generator, scorer and schedule at 7a5023f before scored inference. This records chronology within Git. It does not provide independent registration.",
        10.6,
    )
    y = section(y, "Worked example   /   capacity-limited savings")
    y = body(
        y,
        "In packet 8, item a, net savings equal min(10 + x, 18) times (11 + y), less 228. The initial Astra rule (4, 9, 3) predicts savings when y reaches 9 for x below 4 and 3 otherwise. A6 changed it to (3, 10, 3). This cut visible errors from 5 to 4. Unseen errors rose from 9 to 11. The sum went from 14 to 15.",
    )
    finish(y)


def inference():
    page(3, "Inference and controls", "Do improvements recur across packets?")
    y = body(
        94,
        "Each contrast uses 12 paired differences. A packet contains four tasks answered in a single call. Its error denominator is 244 held-out predictions. Intervals use 20,000 paired packet resamples. The exact test enumerates all 4,096 sign assignments under within-pair exchangeability.",
    )
    y = img(y, "paired")
    rows = [
        [
            "Contrast",
            "Astra gain",
            "95% interval",
            "W / T / L",
            "Terra gain",
            "95% interval",
            "W / T / L",
        ]
    ]
    for k in [0, 1, 2, 5, 6, 7, 8]:
        a, b = [x[k] for x in contr]
        cells = [a["ref"] + " minus " + a["variant"]]
        for v in (a, b):
            cells.extend(
                [
                    signed(v["gain_pp"]),
                    interval(v),
                    f"{v['win']} / {v['tie']} / {v['loss']}",
                ]
            )
        rows.append(cells)
    y = table(y, rows, [89, 66, 96, 59, 65, 97, 60], step=18.5, size=9.1)
    y = body(
        y,
        "W / T / L counts packets favoring the second arm, tied, or favoring the first. Only the first row for Astra is primary. The other rows are descriptive. The small packet count and single draw per revision limit claims about consistency.",
    )
    y = body(
        y,
        "<b>Matching check.</b> "
        + " ".join(
            f"{name} returned {w['A6_total']} additional examples per arm. Of these, {w['A6_new']} targeted and {w['R_new']} random points were new within task. Random sampling also found {w.get('R_violations',0)} mistakes."
            for name, w in zip(NAMES, wit)
        ),
        10.9,
    )
    finish(y)


def theory():
    page(4, "Finite-class analysis", "Proposal failures and selection failures")
    y = body(
        94,
        "Let B be the error on T of the selected proposal, P the best test error among the three proposals, and O the best test error among all 1,440 possible rules. The chosen proposal belongs to the pool, which is a subset of the rule class. Consequently both terms below are nonnegative.",
    )
    y = band(
        y,
        "B − O   =   (B − P)   +   (P − O)                    selection gap   +   proposal gap",
    )
    y = img(y, "gaps")
    y = body(
        y,
        "Enlarging the proposal pool can only decrease or preserve P. The selection gap can grow. Access to T is required for this diagnostic and is excluded from both generation and selection.",
    )
    y = section(y, "An exact solver without access to the split")
    y = body(
        y,
        "All four effects are increasing in y. Let k(x) count the nonpositive values of y at fixed x. For a proposed cutoff t the two threshold rules disagree at exactly |t − k(x)| points. For a fixed split, minimizing the sum of absolute deviations independently on each side gives a median on each side. Taking the lower medians and scanning the ten splits yields the lexicographically earliest global minimizer. Exhaustive enumeration confirms this on all 48 tasks.",
    )
    y = table(
        y,
        [
            [
                "Rule selection",
                "Data available to the solver",
                "Visible",
                "Held out",
                "All points",
            ],
            ["Empirical minimizer", "Only S labels", "6.08%", "13.93%", "10.04%"],
            [
                "Median solver",
                "Known equation and uniform grid",
                "8.02%",
                "9.12%",
                "8.57%",
            ],
            [
                "Test oracle",
                "Hidden labels, diagnostic only",
                "13.85%",
                "6.73%",
                "10.26%",
            ],
        ],
        [130, 193, 65, 75, 69],
        left=(0, 1),
    )
    y = body(
        y,
        "The shared Astra draft attained the global minimum on all 48 tasks. At a global minimum any strict reduction in visible mistakes must increase held-out mistakes. A6 accepted two such updates. Across the two it fixed two visible mistakes and added three held-out mistakes.",
        10.9,
    )
    finish(y)


def limits():
    page(5, "Translation and limits", "How much can the verifier establish?")
    y = section(91, "A fixed-pool diagnostic")
    y = body(
        y,
        "After generation, we also chose the best of the same three drafts by analytic risk on the known uniform domain. This exploratory change uses the public formula without knowledge of the split. It requires no new model calls. The comparison isolates selection while preserving all previously generated drafts.",
    )
    rows = [
        [
            "Model",
            "A6 first",
            "A6 final draft",
            "Visible pick",
            "Analytic pick",
            "Pick changed",
        ]
    ]
    for i, name in enumerate(NAMES):
        a, t = summ[i][6], sel[i][6]
        rows.append(
            [
                name,
                f(a["T1"]) + "%",
                f(a["last_T"]) + "%",
                f(a["T3"]) + "%",
                f(t["analytic_pick_T"]) + "%",
                t["different"] + " / 48",
            ]
        )
    y = table(y, rows, [68, 74, 94, 94, 94, 108])
    y = body(
        y,
        "All rates above use held-out data. The change count compares selected rules. For any two drafts the reduction in total mistakes is the sum of reductions on S and T. A visible improvement harms held-out performance exactly when it exceeds the reduction on the full grid.",
    )
    y = section(y, "Historical replay   /   ASML")
    y = body(
        y,
        "On a frozen disclosure snapshot, the workbench recomputed seven eligible cards. It rewarded filled fields, an exact excerpt and target alignment. It charged per card and penalized citation overlap. The score moved from 20.00 to 22.33 to 25.33 in two revisions. The initial selection and new proposals are stored separately from the original report.",
    )
    y = body(
        y,
        "One revision distinguishes customers returning after a delay from a shift toward costlier equipment. Both can raise bookings. The revision asks whether management attributes the increase to the previously delayed orders. A higher structural score cannot establish that management will report this attribution or that the forecast is correct.",
    )
    y = section(y, "Resource accounting")
    rows = [
        [
            "Requested alias",
            "Calls",
            "Failed tries",
            "Input tokens",
            "Cached input",
            "Output tokens",
        ]
    ]
    for b in budget:
        u = b["usage"]
        rows.append(
            [
                b["model"],
                str(b["successful_calls"]),
                str(len(b["failed_attempts"])),
                *[
                    f"{u[k]:,}"
                    for k in ("input_tokens", "cached_input_tokens", "output_tokens")
                ],
            ]
        )
    y = table(y, rows, [111, 51, 72, 96, 100, 102])
    y = body(
        y,
        "Counts include CLI overhead and shared calls once. They exclude two ASML calls and any unrecorded work when Terra was interrupted after 141 responses. Cache-based resumption preserved completed responses. Aliases can change. Matched rounds do not ensure matched tokens.",
        10.9,
    )
    y = section(y, "What a stronger study would require")
    y = body(
        y,
        "Freeze a new protocol on unseen mechanism families, independent tasks and repeated seeds. Compare matched inference budgets and direct solvers. Separate counterexample targeting from example novelty. Include outcomes whose mechanisms are unknown, dated external checks and independent blind ratings of falsifiability and factual support.",
    )
    y = body(
        y,
        "<b>Related work.</b> The protocol links demonstrations, program-aided inference, Self-Refine, CRITIC, OPRO and counterexample-guided learning. The research question concerns the incremental value of feedback under a constrained rule class. The loop itself has prior art.",
        10.8,
    )
    finish(y)


if __name__ == "__main__":
    with TemporaryDirectory() as d:
        tmp = Path(d)
        for fn in [overall, paired_plot, gaps]:
            fn(tmp)
        for fn in [start, design, inference, theory, limits]:
            fn()
        c.save()
