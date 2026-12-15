"""Account for rejected number/unit pairs. Never change a vote or an official score."""

from copy import deepcopy
from decimal import Decimal as D
from research_app.auto_questions import quantities, rejection
from research_app.discrimination import evidence_fields
from .design import HERE, RAW, jobs, packet, read, write
from .panels import product, run, display


def numeric_audit():
    records = run()
    output = []
    for name, g, a in jobs():
        p = packet(g, a)
        raw = read(RAW / f"a{name[1:]}.json")
        for case, data in p["data"].items():
            rejected = {q["question"]: q["reason"] for q in records[case][a]["rejected"]}
            for pos, q in enumerate(raw[case]["candidates"]):
                row = q.copy()
                if "test" in row:
                    row["audit_text"] = evidence_fields(row.pop("test"))
                if not rejection(row, data):
                    continue
                assert not data["evidence"] and not q["evidence_ids"]
                basis = (
                    data["event_text"]
                    + " "
                    + " ".join(c["label"] + " " + c["value"] for c in data["finance"]["calculations"])
                )
                text = " ".join(v for v in row.values() if isinstance(v, str))
                missing = quantities(text) - quantities(basis, basis=True)
                assert missing and q["question"] in rejected
                output.append(
                    dict(
                        case=case,
                        arm=a,
                        batch=name,
                        index=pos,
                        question=q["question"],
                        reason=rejected[q["question"]],
                        unmatched=[dict(value=str(v), unit=u) for v, u in sorted(missing)],
                    )
                )
    # Minimal one-field diagnostic, recorded separately from the sealed trial.
    raw = read(RAW / "a9.json")
    revised = deepcopy(raw)
    row = revised["S4"]["candidates"][1]
    changes = []
    for f, v in row.items():
        if isinstance(v, str) and "325 億時" in v:
            changes.append(f)
            row[f] = v.replace("325 億時", "325 億歐元時")
    assert len(changes) == 1

    def counts(reply):
        auto = product(2, "industry", reply)["S4"]
        return dict(
            selected=len(auto["selected"]), shown=len(display(auto, True)), rejected=len(auto["rejected"])
        )

    return dict(
        rejections=output,
        arithmetic_checks=dict(
            deere=str(D("10.45") - D("3.38")),
            bookings_millions=5567 - 2633,
            euv_threshold_millions=1400 + (5567 - 2633) // 2,
            midpoint_gross_profit=str(D("325") * D(".52")),
        ),
        unit_only_sensitivity=dict(
            case="S4",
            arm="industry",
            index=1,
            field=changes[0],
            replace=["325 億時", "325 億歐元時"],
            before=counts(raw),
            after=counts(revised),
        ),
    )


if __name__ == "__main__":
    write(HERE / "numbers.json", numeric_audit())
