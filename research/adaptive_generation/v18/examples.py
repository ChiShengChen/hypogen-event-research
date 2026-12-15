"""Raw intake, with the actual prompt and schema, no documents, research question or outcome supplied."""

import json, sys
from pathlib import Path
from research_app.auto_intake import AutoInput, to_event
from research_app.auto_questions import AutoBatch, PROMPT, context
from research_app.adapters import ScenarioCodex, with_generation
from research_app.research import build_context, build_report
from .design import HERE, load, write


def sample(name):
    path = (
        HERE.parent / "v17" / "costco.json"
        if name == "costco"
        else HERE.parents[2] / "research_app" / "examples" / "asml-q3.json"
    )
    d = json.loads(path.read_text(encoding="utf-8"))
    text = d["research_target"] + "。" + "\n".join(d["documents"][0]["paragraphs"].values())
    return AutoInput(text=text, as_of=d["as_of"], max_questions=4)


def request(name):
    return dict(
        instruction=PROMPT,
        data=context(build_context(to_event(sample(name))), 4),
        response_schema=AutoBatch.model_json_schema(),
    )


class Example(ScenarioCodex):
    def __init__(self, name):
        self.identity = {"mode": "codex", "prompt_version": 12, "model": "hosted-archive"}
        self.name = name
        self.calls = []

    def _generate(self, schema, instruction, data):
        assert schema is AutoBatch and instruction == PROMPT
        self.calls.append(data)
        return schema.model_validate(load(self.name))


def replay(name):
    engine = with_generation(Example(name), "v18")
    report = build_report(to_event(sample(name)), engine)
    assert engine.calls == [request(name)["data"]]
    return report


def archived_section(report):
    """Freeze the V18 report prefix before later forecast and supply sections."""
    prefix = report["markdown"]
    for heading in ("自動財報基準", "假說與財報預估", "供應鏈公司分析"):
        prefix = prefix.partition(f"\n## {heading}\n")[0]
    return prefix.rstrip() + "\n"


if __name__ == "__main__":
    for name in ("costco", "asml"):
        if len(sys.argv) > 1:
            write(Path(sys.argv[1]) / f"{name}.json", request(name))
        else:
            r = replay(name)
            (HERE / (name + ".md")).write_text(
                archived_section(r), encoding="utf-8"
            )
            print(name, len(r["auto_questions"]["selected"]), r["auto_questions"]["rejected"])
