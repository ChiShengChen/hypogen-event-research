"""Archive only the whitelisted, final model receipts for independent scoring."""

import json, zipfile
from interface import RECORDS, HERE, CAP
from language import call, ARMS_LM


def main():
    files = sorted(RECORDS.glob("*.json"))
    assert 72 <= len(files) <= CAP
    for i in range(12):
        first = call(i, "initial")["answer"]
        for arm in ARMS_LM:
            call(i, arm, first)
    fields = {
        "model",
        "effort",
        "prompt",
        "schema",
        "utc",
        "cli",
        "status",
        "tool_events",
        "answer",
        "usage",
        "elapsed",
    }
    with zipfile.ZipFile(HERE / "results" / "receipts.zip", "w") as z:
        for file in files:
            entry = json.loads(file.read_text())
            assert set(entry) <= fields and entry["tool_events"] == 0
            assert entry["status"] != "started"
            if "answer" in entry:
                assert set(entry["answer"]) == set("pqrs")
            if "usage" in entry:
                assert all(isinstance(v, (float, int)) for v in entry["usage"].values())
            info = zipfile.ZipInfo(file.name)
            z.writestr(info, file.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)


if __name__ == "__main__":
    main()
