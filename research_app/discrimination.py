"""V19. Conditional tests of competing mechanisms with explicit counterexamples."""

from typing import Literal

from pydantic import Field

from .auto_questions import AutoBatch, Candidate, PROMPT as START
from .schema import Nonempty, Schema

Access = Literal["public", "uncertain"]
Code = Literal["A", "B", "AY", "AN", "BY", "BN"]


class Control(Schema):
    metric: Nonempty
    scope: Nonempty
    period: Nonempty
    source: Nonempty
    yes: Nonempty
    no: Nonempty
    access: Access


class TestPlan(Schema):
    scope_match: Literal["matched", "aggregate", "unknown"]
    access: Access
    confounder: Nonempty
    assumption: Nonempty
    control: Control | None
    primary: list[Code] = Field(min_length=1, max_length=4)
    rival: list[Code] = Field(min_length=1, max_length=4)
    needed: Nonempty


class TestedCandidate(Candidate):
    test: TestPlan


class TestedBatch(AutoBatch):
    candidates: list[TestedCandidate] = Field(max_length=8)


PROMPT = (
    START
    + """
本次先試著推翻每道題的辨識力，再交付。若同一觀察可由另一種機制造成，不能只寫方向相反就說能改判。優先找可公開核對且能改變利潤估算的窄問題，例如同一客群實收費率、同口徑分部損益橋、可拆出的成本變動。明列影響利潤的中間環節及反事實。不可把營運結果的正負本身重新命名成兩種原因。若能區分的只是會計貢獻，限縮結論並說明無法推出的因果。涉及供應鏈或替代時，區分市場共振、競品奪單、客戶延後和本身供給瓶頸，避免捏造廠商。
每題 test 寫出一個最強反例 confounder、區分兩種解釋所需的可檢驗假設 assumption、若假設不成立還要補的資料 needed。scope_match 指主指標能否直接量到問題所指的客群、產品、時段和口徑，總體代理細項填 aggregate，不確定填 unknown。access 指在期限內有具體公開取數或計算途徑才填 public，不假設未承諾的細項披露。未來是否公布不確定則填 uncertain。proxy 要如實填。
A 代表 expected，B 代表 alternative。這兩欄只能寫互補不等式，如 >0 與 <=0，或 =1 與 !=1。指標文字與單位、二元旗標的經濟意義寫在 metric。若主觀察重疊，可加一個可公開取得、不同且對準同一事件的查核 control，Y 代表 yes，N 代表 no，同樣只寫互補不等式。否則 control 填 null。
test.primary 列出主解釋可能發生的全部結果代碼，test.rival 列出競爭解釋的全部可能結果。無 control 時只用 A、B，有 control 時只用 AY、AN、BY、BN。主解釋至少含 A 開頭的結果，競爭解釋至少含 B 開頭的結果。不可只列最可能情況。兩者允許重疊。若另一業務可抵銷、口徑不同或只是代理，保留主觀察可能相同的情況。有共同結果時承認尚不可區分。不可為過關捏造互斥性。update、alternative_update 分別寫主解釋與競爭解釋單獨成立時損益如何改估。若需兩項查核，兩者都要在問題中說清楚。"""
)


def evidence_fields(test):
    """Include all new free text in V18's amount and source guard."""
    words = [test[k] for k in ("assumption", "confounder", "needed")]
    if test["control"]:
        words.extend(test["control"].values())
    return " ".join(words)


def complementary(a, b):
    """Require a single explicit, exhaustive split of one variable."""
    from .auto_select import _bound, _key

    opposite = {">": "<=", "<=": ">", "<": ">=", ">=": "<", "=": "!=", "!=": "="}
    x, y = _key(a), _key(b)
    if not x.startswith(tuple(opposite)) or not y.startswith(tuple(opposite)):
        return False
    left, right = _bound(x), _bound(y)
    return bool(left and right and left[1:] == right[1:] and opposite[left[0]] == right[0])


ROUTES = {"single": "查主要指標", "control": "只需查對照指標", "paired": "兩項須合併判讀"}
LIMIT = "只能在所列假設與兩種解釋下判讀。未取得必要資料時暫不改判。未涵蓋的觀察須重查假設，不能據此證明因果。"


def audit(row, test):
    """Resolve observable requirements before ranking. Unknown accessibility is a gap."""
    from .auto_select import _metric, _observable
    from .support_sets import analyze

    control = test["control"]
    first, second = test["primary"], test["rival"]
    try:
        result = analyze(first, second, controlled=bool(control))
    except ValueError as exc:
        return None, str(exc)
    if not any(s[0] == "A" for s in first) or not any(s[0] == "B" for s in second):
        return None, "預期方向與兩份可能結果清單不一致"
    if not complementary(row["expected"], row["alternative"]):
        return None, "主指標缺少同一門檻的互補條件"
    if _metric(test["confounder"]) == _metric(test["assumption"]):
        return None, "混淆因素未與識別假設區分"
    if control:
        if not complementary(control["yes"], control["no"]):
            return None, "對照指標缺少同一門檻的互補條件"
        if _observable(control) == _observable(row):
            return None, "對照與原查核完全相同"
    route = result["route"]
    if route == "unresolved":

        def describe(code):
            text = row["metric"] + " " + (row["expected"] if code[0] == "A" else row["alternative"])
            if control:
                text += (
                    " 且 "
                    + control["metric"]
                    + " "
                    + (control["yes"] if code[1] == "Y" else control["no"])
                )
            return text

        return result, "相同觀察仍符合兩種解釋，例如「" + describe(result["overlap"][0]) + "」。"
    if route == "single" and (row["proxy"] or test["scope_match"] != "matched"):
        return result, "總體、間接或口徑不明的指標無法單獨排除另一種解釋"
    if route != "control" and test["access"] != "public":
        return result, "主指標欠缺可確認的公開查核途徑"
    if route != "single" and control["access"] != "public":
        return result, "必要的對照指標尚無明確公開途徑"
    if route == "paired" and test["scope_match"] == "unknown":
        return result, "合併查核前須先釐清主指標口徑"

    # Full cells retain contradictions even when one marginal is sufficient.
    updates = dict(
        mechanism=row["update"],
        rival=row["alternative_update"],
        both="保留兩種解釋，補資料後再判讀。",
        neither="超出兩份結果清單，重查假設與資料口徑。",
    )
    observations = {"A": "主指標 " + row["expected"], "B": "主指標 " + row["alternative"]}
    if control:
        observations.update(Y="對照 " + control["yes"], N="對照 " + control["no"])
    for cell in result["cells"]:
        cell["observation"] = " 且 ".join(observations[c] for c in cell["code"])
        cell["update"] = updates[cell["decision"]]
    return {**test, **result}, None


def project(row, group):
    """Never send a single-reading decision when the plan requires a second reading."""
    plan = row["audit"]
    control = plan["control"]
    if plan["route"] == "single":
        return group
    check = group["check"]
    for k in ("metric", "source", "period"):
        value = control["scope"] + "／" + control[k] if k == "metric" else control[k]
        check[k] = check[k] + "；對照 " + value if plan["route"] == "paired" else value
    for exp, decision in zip(group["expectations"], ("mechanism", "rival"), strict=True):
        valid = [cell for cell in plan["cells"] if cell["decision"] == decision]
        if plan["route"] == "paired":
            exp["expected"] = " 或 ".join("（" + cell["observation"] + "）" for cell in valid)
        else:
            exp["expected"] = control["yes" if valid[0]["code"][1] == "Y" else "no"]
    return group


def lines(row):
    plan = row["audit"]
    out = [
        "- 判讀方式　" + ROUTES[plan["route"]],
        "- 主解釋　" + row["mechanism"],
        "- 競爭解釋　" + row["rival"],
        "- 混淆因素　" + plan["confounder"],
        "- 成立假設　" + plan["assumption"],
    ]
    if c := plan["control"]:
        out.append("- 對照　" + " · ".join(c[k] for k in ("scope", "metric", "period", "source")))
    names = dict(mechanism="主解釋", rival="競爭解釋", neither="兩者皆不符", both="兩者皆可")
    for cell in plan["cells"]:
        out.append(f"- {cell['observation']} → {names[cell['decision']]}。{cell['update']}")
    out.append("- 若假設不成立，還需查核　" + plan["needed"])
    return out


def leads(provisional, result, limit):
    """Use free display slots for research leads. Never store a conditional verdict on a lead."""
    from .auto_select import _grade, _key, _observable, _display

    def tags(row):
        yield ("question", _key(row["question"]))
        yield ("mechanism", _key(row["mechanism"]), _key(row["driver"]))
        yield ("check", _observable(row))
        if control := row.get("audit", {}).get("control"):
            yield ("check", _observable(control))

    seen = {tag for q in result["selected"] for tag in tags(q)}
    slots = limit - len(result["selected"])
    pending = []
    for row, test, reason in sorted(provisional, key=lambda item: _display(item[0])):
        score, problem = _grade(row)
        checks = set(tags(row))
        if not score or seen.intersection(checks):
            result["rejected"].append(
                dict(question=row["question"], reason=problem if not score else "重複查核或解釋")
            )
            continue
        seen.update(checks)
        item = dict(
            question=row["question"],
            reason=reason,
            confounder=test["confounder"],
            needed=test["needed"],
        )
        if len(pending) < slots:
            item["lead"] = {
                k: row[k]
                for k in (
                    "stance",
                    "question",
                    "baseline",
                    "counter_question",
                    "mechanism",
                    "rival",
                    "scope",
                    "metric",
                    "period",
                    "source",
                    "profit_flip",
                    "evidence_ids",
                )
            }
        pending.append(item)
    return pending


def lead_lines(q):
    return [
        "- 探索線索，尚不能據此改判。",
        "- 基準　" + q["baseline"],
        "- 反問　" + q["counter_question"],
        "- 可能解釋　" + q["mechanism"],
        "- 另一種可能　" + q["rival"],
        "- 待核查　" + " · ".join(q[k] for k in ("scope", "metric", "period", "source")),
        "- 損益翻轉　" + q["profit_flip"],
    ]
