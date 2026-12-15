"""Post-hoc sensitivity only. Never alter the original grades or generate new answers."""
from collections import Counter
import re
from unittest.mock import patch
from research_app import competing
from research_app.scenario_research import ScenarioCase
from .design import HERE, events, packet, ARMS, save
from .judge import load

original = competing.numbers


def contextual_numbers(text, year):
    # Only remove Form 10-Q and explicit prior-year period labels, never bare amounts.
    text = re.sub(r"(?<![A-Za-z0-9])10[-‐‑–]Q(?![A-Za-z0-9])", "", text, flags=re.I)
    text = re.sub(rf"(?<![0-9]){year - 1}(?=\s*(?:年|Q[1-4]|第[一二三四]季))", "", text)
    return original(text)


def diagnose():
    stats, details = {}, {}
    for case, event in events():
        data = packet(event)
        sources = {r["id"]: r["quote"] for r in data["evidence"]}
        for arm in ARMS[1:]:
            row = load(case, arm)
            audit = row["audit"]
            counts = stats.setdefault(arm, Counter())
            counts.update(slots=4, drafts=len(audit["drafts"]), accepted=len(row["cards"]))
            for side, obj in audit["drafts"].items():
                if side not in audit["review"]:
                    counts["no_review"] += 1
                    continue
                proposal = ScenarioCase.model_validate(obj)
                decision = competing.Decision.model_validate(audit["review"][side])
                if not decision.keep:
                    counts["review_rejected"] += 1
                    continue
                counts["kept"] += 1
                _, reason = competing.grade(proposal, decision.model_copy(deep=True), data, sources)
                if reason != "修補後仍有未能對應引文的數字":
                    continue
                counts["numeric_rejected"] += 1
                extra = (decision.rival, decision.discriminator, decision.check_now, decision.flip)
                updated = proposal.model_copy(update={p.field: p.value for p in decision.patches})
                before = competing.unsupported(updated, sources, data, extra)
                with patch.object(competing, "numbers", lambda t: contextual_numbers(t, event.as_of.year)):
                    after = competing.unsupported(updated, sources, data, extra)
                    final, _ = competing.grade(proposal, decision, data, sources)
                with patch.object(competing, "numbers", lambda t: contextual_numbers(
                        re.sub(r"(?<![a-zA-Z])Q[1-4](?![0-9])", "", t, flags=re.I), event.as_of.year)):
                    no_quarters = competing.unsupported(updated, sources, data, extra)
                    body_only = competing.unsupported(updated, sources, data)
                    widened, _ = competing.grade(proposal, decision.model_copy(deep=True), data, sources)
                if no_quarters and not body_only:
                    counts["extra_only_after_periods"] += 1
                if widened:
                    counts["pass_including_quarter_labels"] += 1
                if final:
                    counts["pass_individual_after"] += 1
                details[f"{case}/{arm}/{side}"] = dict(before=before, after=after, pass_individual=bool(final),
                    after_quarters=no_quarters, body_only=body_only, pass_quarters=bool(widened))
    return dict(stats=stats, details=details)


if __name__ == "__main__":
    save(HERE / "diagnostics.json", diagnose())
