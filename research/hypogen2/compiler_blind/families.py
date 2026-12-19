"""A compositional, fictional contract generator. Its reference is scalar Python.

The two selectors in each family alter different parts of the payment rule.
All four combinations are valid contract variants. A row is an independent
nonnegative ledger entry, not a pair of derived columns.
"""

import re
from dataclasses import dataclass
from itertools import product
from random import Random


@dataclass(frozen=True)
class Contract:
    issuer: str
    row: str
    labels: str
    headline: str
    first: tuple[str, str]
    second: tuple[str, str]
    variants: tuple[str, str, str, str]


BOOK = [
    Contract(
        "飛隼理貨",
        "轉運站",
        "裝載費 回程抵用額 站務費 站務抵用額",
        "夜班改線後裝載金額增加，結算單上兩類抵用額也在增加。",
        (
            "兩類帳本不得彼此沖抵，負餘額各自歸零。",
            "兩類收付可通用，合併後仍有結餘才收錢。",
        ),
        (
            "每站獨立關帳，欠額不得由別站吸收。",
            "先匯總全公司的同名款項才清帳，站別僅供追蹤。",
        ),
        (
            "SUM(POS(A-B)+POS(C-D))",
            "POS(SUM(A)-SUM(B))+POS(SUM(C)-SUM(D))",
            "SUM(POS(A-B+C-D))",
            "POS(SUM(A+C)-SUM(B+D))",
        ),
    ),
    Contract(
        "澄港授權",
        "授權區",
        "首播分帳 重播分帳 季保底 協銷扣款",
        "新片庫擴大後，財務擔心總分帳無法反映授權收入。",
        ("首播與重播只承認較高的一筆。", "首播與重播都計入分帳。"),
        (
            "協銷款先從認列分帳扣除，低於保底的差額由平台補足。",
            "先依保底補足認列分帳，平台再扣協銷款，允許負數。",
        ),
        (
            "SUM(MAX(MAX(A,B)-D,C))",
            "SUM(MAX(MAX(A,B),C)-D)",
            "SUM(MAX(A+B-D,C))",
            "SUM(MAX(A+B,C)-D)",
        ),
    ),
    Contract(
        "雲弦算力",
        "機房",
        "平時費 尖時費 緩衝額 加價款",
        "機房開始移峰，帳上只列出可能發生的加價款，本期只關心實收加價。",
        ("門檻以平時費與尖時費之差的絕對值判斷。", "門檻以平時費與尖時費較高者判斷。"),
        (
            "與緩衝額相同視作超標，超標才能請領全筆加價款。",
            "碰到緩衝額仍免收，超過才可請領全筆加價款。",
        ),
        (
            "SUM(GE(MAX(A-B,B-A),C,D))",
            "SUM(GT(MAX(A-B,B-A),C,D))",
            "SUM(GE(MAX(A,B),C,D))",
            "SUM(GT(MAX(A,B),C,D))",
        ),
    ),
    Contract(
        "牧月劇場",
        "巡演團",
        "票房分成 會員分成 買斷報價 退回額",
        "巡演擴區後，劇場想查本期向各團結算的演出費。",
        (
            "劇場支付票房與會員兩項中較少的一筆作為分成。",
            "劇場支付票房與會員兩項落差的絕對值作為分成。",
        ),
        (
            "退款只減少分成方案，買斷方案不受影響，按有利於團方的方案付費。",
            "按有利於團方的方案結算，退回額對兩個方案都有效，可形成負款。",
        ),
        (
            "SUM(MAX(MIN(A,B)-D,C))",
            "SUM(MAX(MIN(A,B),C)-D)",
            "SUM(MAX(MAX(A-B,B-A)-D,C))",
            "SUM(MAX(MAX(A-B,B-A),C)-D)",
        ),
    ),
    Contract(
        "蘭峽修護",
        "工單",
        "工料額 免賠款 分單上限 季度上限",
        "承保人查核維修理賠，總部在季表只登錄各工單分得的季度上限額度。",
        (
            "先從工料扣免賠再套分單上限，負款不理賠。",
            "先套分單上限後扣免賠，負款不理賠。",
        ),
        (
            "各單分得的季度額度可自由流用，但整季合計不可超出。",
            "每筆分得的季度額度均不可流用，用剩作廢。",
        ),
        (
            "MIN(SUM(MIN(POS(A-B),C)),SUM(D))",
            "SUM(MIN(MIN(POS(A-B),C),D))",
            "MIN(SUM(POS(MIN(A,C)-B)),SUM(D))",
            "SUM(MIN(POS(MIN(A,C)-B),D))",
        ),
    ),
    Contract(
        "庭霧清運",
        "服務區",
        "清運款 調整款 警戒額 獎勵額",
        "稽核後獎勵名冊變長，關注最終發出的獎勵總額。",
        ("調整款視為追加清運款。", "調整款是待扣款，帳面清運淨額允許為負。"),
        ("淨額未達警戒額才發該區完整獎勵。", "淨額最多等於警戒額仍發該區完整獎勵。"),
        (
            "SUM(GT(C,A+B,D))",
            "SUM(GE(C,A+B,D))",
            "SUM(GT(C,A-B,D))",
            "SUM(GE(C,A-B,D))",
        ),
    ),
    Contract(
        "稜窗廣告",
        "媒體版位",
        "長約款 快閃款 通路費 最低撥款",
        "新增快閃方案。業者檢查整季撥給媒體的淨額。",
        (
            "兩種投放的款項先相加再算通路費，整季僅需付各版位通路費中最高的那筆。",
            "兩種投放款相加，各版位通路費均須支付。",
        ),
        (
            "扣完通路費後，撥款不得低於整季最低撥款的合計。",
            "最低撥款合計只保護扣費前的投放款，扣完可為負。",
        ),
        (
            "MAX(SUM(A+B)-PEAK(C),SUM(D))",
            "MAX(SUM(A+B),SUM(D))-PEAK(C)",
            "MAX(SUM(A+B)-SUM(C),SUM(D))",
            "MAX(SUM(A+B),SUM(D))-SUM(C)",
        ),
    ),
    Contract(
        "苔泉設備",
        "維運點",
        "維護款 巡檢款 耗材款 自負額",
        "服務範圍重疊。客戶想查整期實付額。",
        ("維護與巡檢只收較低者。", "維護與巡檢只收較高者。"),
        (
            "耗材一律另付，自負額只用來抵減服務款，扣至零為止。",
            "耗材併入服務款後才能扣掉自負額，扣至零為止。",
        ),
        (
            "SUM(POS(MIN(A,B)-D)+C)",
            "SUM(POS(MIN(A,B)+C-D))",
            "SUM(POS(MAX(A,B)-D)+C)",
            "SUM(POS(MAX(A,B)+C-D))",
        ),
    ),
    Contract(
        "岑川分售",
        "寄售櫃",
        "常態佣金 限時佣金 回沖款 超額上限",
        "通路把常態與限時活動合併出表，總部只關心超過上限後應退回的金額。",
        (
            "回沖先抵限時佣金，抵完為零，剩下不能扣常態佣金。",
            "回沖可扣兩種佣金的總和，每櫃扣至零。",
        ),
        (
            "每櫃結餘各比該櫃上限，多收的不得挪給別櫃。",
            "所有櫃的結餘匯總，合計超過總上限的部分才退回。",
        ),
        (
            "SUM(POS(A+POS(B-C)-D))",
            "POS(SUM(A+POS(B-C))-SUM(D))",
            "SUM(POS(POS(A+B-C)-D))",
            "POS(SUM(POS(A+B-C))-SUM(D))",
        ),
    ),
    Contract(
        "杉橋場租",
        "場地",
        "日租款 夜租款 營運門檻 補貼額",
        "運動場改成分段出租，市集只想知道實際應發的補貼總額。",
        ("日夜分開考核，兩者都達標才算達標。", "日夜分開考核，任一達標即達標。"),
        (
            "每段收入達到營運門檻就算，達標場地才領補貼。",
            "每段收入必須高於營運門檻才算，達標場地才領補貼。",
        ),
        (
            "SUM(GE(MIN(A,B),C,D))",
            "SUM(GT(MIN(A,B),C,D))",
            "SUM(GE(MAX(A,B),C,D))",
            "SUM(GT(MAX(A,B),C,D))",
        ),
    ),
    Contract(
        "拓灣堆存",
        "貨棚",
        "在倉費 延存費 回運抵扣 結算上限",
        "貨棚擴建後倉租帳面成長，承租人重算最終現金支出。",
        ("各棚在倉費與延存費只計較高者。", "各棚在倉費與延存費相加。"),
        (
            "先對各棚套用其上限，再扣整季回運抵扣合計，全季最低為零。",
            "各棚先扣本棚回運抵扣至零，再套本棚上限。",
        ),
        (
            "POS(SUM(MIN(MAX(A,B),D))-SUM(C))",
            "SUM(MIN(POS(MAX(A,B)-C),D))",
            "POS(SUM(MIN(A+B,D))-SUM(C))",
            "SUM(MIN(POS(A+B-C),D))",
        ),
    ),
    Contract(
        "紗嶼展務",
        "策展組",
        "展售分紅 線上分紅 應扣費用 免扣額",
        "改用聯合報表後，主辦方核對應付各組分紅總額。",
        ("以展售和線上分紅較小者為底。", "以展售和線上分紅較大者為底。"),
        (
            "費用超過免扣額的部分才能扣，分紅至多扣至零。",
            "費用全扣後分紅至少要補到免扣額。",
        ),
        (
            "SUM(POS(MIN(A,B)-POS(C-D)))",
            "SUM(MAX(MIN(A,B)-C,D))",
            "SUM(POS(MAX(A,B)-POS(C-D)))",
            "SUM(MAX(MAX(A,B)-C,D))",
        ),
    ),
]


def oracle(family, flags, ledger):
    """Independent arithmetic on the original (unshuffled) columns."""
    i, j = flags
    if family == 0:

        def pay(row):
            a, b, c, d = row
            return max(0, a + c - b - d) if i else max(0, a - b) + max(0, c - d)

        return pay(map(sum, zip(*ledger))) if j else sum(map(pay, ledger))
    if family == 4:
        claims = [
            max(0, min(a, c) - b) if i else min(c, max(0, a - b))
            for a, b, c, d in ledger
        ]
        limits = [d for a, b, c, d in ledger]
        return sum(map(min, claims, limits)) if j else min(sum(claims), sum(limits))
    if family == 6:
        x, y, z, w = zip(*ledger)
        fees = sum(z) if i else max(z)
        base = sum(x) + sum(y)
        return max(base, sum(w)) - fees if j else max(base - fees, sum(w))
    if family == 8:
        booked = [
            max(0, a + b - c) if i else a + max(0, b - c) for a, b, c, d in ledger
        ]
        excess = [z - r[-1] for z, r in zip(booked, ledger, strict=True)]
        return max(0, sum(excess)) if j else sum(max(x, 0) for x in excess)
    if family == 10:
        cash = [((a + b if i else max(a, b)), c, d) for a, b, c, d in ledger]
        if j:
            return sum(min(d, max(0, x - c)) for x, c, d in cash)
        return max(0, sum(min(x, d) - c for x, c, d in cash))
    total = 0
    for a, b, c, d in ledger:
        if family in (1, 3):
            x = (
                (a + b if i else max(a, b))
                if family == 1
                else (abs(a - b) if i else min(a, b))
            )
            total += max(x, c) - d if j else max(x - d, c)
        elif family == 2:
            x = max(a, b) if i else abs(a - b)
            if x > c or (x == c and not j):
                total += d
        elif family == 5:
            x = a - b if i else a + b
            if x < c or (x == c and j):
                total += d
        elif family == 7:
            x = max(a, b) if i else min(a, b)
            total += max(0, x + c - d) if j else max(0, x - d) + c
        elif family == 9:
            ok = [x > c if j else x >= c for x in (a, b)]
            if any(ok) if i else all(ok):
                total += d
        elif family == 11:
            x = max(a, b) if i else min(a, b)
            total += max(x - c, d) if j else max(0, x - max(0, c - d))
        else:
            raise ValueError("unknown contract")
    return total


SYMBOLS = "ABCD"


def instantiate(family, flags, permutation):
    contract = BOOK[family]
    i, j = flags
    order = dict(zip(SYMBOLS, permutation, strict=True))
    labels = dict(zip(permutation, contract.labels.split(), strict=True))
    schema = {k: [labels[k], "元"] for k in SYMBOLS}
    event = "".join(
        [
            contract.headline,
            "每列為一個",
            contract.row,
            "，各列獨立記錄非負金額，單位均為元。",
            "、".join(k + "為" + labels[k] for k in SYMBOLS),
            "。",
            contract.first[i],
            contract.second[j],
            "未明訂跨列合併的項目逐列結清後加總。兩期都採本條款，與去年同季的相同母體比較。",
        ]
    )

    def translate(formula):
        return re.sub(r"\b[A-D]\b", lambda m: order[m[0]], formula)

    variants = [translate(f) for f in contract.variants]
    return (
        {
            "issuer": contract.issuer,
            "period": "2026Q3",
            "event": event,
        },
        schema,
        variants,
    )


def target(family, flags, permutation, ledger):
    return oracle(
        family,
        flags,
        [tuple(row[SYMBOLS.index(k)] for k in permutation) for row in ledger],
    )


def settlement_form(expression, fields):
    """Express caps and floors as adjustments, and gates as retained amounts."""
    from .probes import columns, math

    def render(node):
        if not node.args:
            return node.op
        xs = [render(child) for child in node.args]
        op = node.op
        if op in ("MIN", "MAX"):
            x, y = xs
            # Keep short terms once when a larger subexpression is involved.
            if len(x) > len(y):
                x, y = y, x
            return f"({x}+POS({y}-{x}))" if op == "MAX" else f"({x}-POS({x}-{y}))"
        if op in ("GE", "GT"):
            a, b, fee = xs
            gate = "GT" if op == "GE" else "GE"
            return f"({fee}-{gate}({b},{a},{fee}))"
        if op in ("+", "-", "*", "/"):
            return f"({xs[0]}{op}{xs[1]})"
        return op + "(" + ",".join(xs) + ")"

    return render(math.parse(expression, columns(fields)))


def check_catalog():
    from .probes import columns, math, signature

    ran = 0
    rng = Random(1121)
    for family in range(len(BOOK)):
        for flags in product((0, 1), repeat=2):
            perm = "".join(rng.sample(SYMBOLS, 4))
            _, schema, options = instantiate(family, flags, perm)
            source = options[flags[0] * 2 + flags[1]]
            trees = [
                math.parse(f, columns(schema))
                for f in (source, settlement_form(source, schema))
            ]
            for rows in product((0, 1, 3), repeat=4):
                for ledger in (
                    (rows,),
                    (rows, (1, 2, 0, 3)),
                    (rows, (3, 3, 1, 2), (2, 0, 3, 1)),
                ):
                    expected = target(family, flags, perm, ledger)
                    if signature(trees, schema, ledger) != (expected, expected):
                        raise ValueError("inconsistent contract")
                    ran += 1
    return ran
