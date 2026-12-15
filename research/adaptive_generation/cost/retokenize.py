"""Optional independent verification of the saved input and output token IDs."""

import json
import sys

from design import HERE, MODELS, V4, prompt, tasks

sys.path.insert(0, str(V4))
import llama_cpp
from fetch import get
from zipfile import ZipFile

out = {}
with ZipFile(HERE / "results/tokens.zip") as z:
    for k in MODELS:
        model = llama_cpp.Llama(
            model_path=get(sys.argv[1], k), n_ctx=256, n_threads=1, verbose=False
        )
        tok = lambda s: model.tokenize(s.encode(), add_bos=False, special=True)
        count = 0
        for name in z.namelist():
            if name.startswith(k + "-"):
                for row in json.loads(z.read(name))["rows"]:
                    a, b = prompt(k, tasks()[row["task"]], row["arm"])
                    ids = tok(a) + tok(" ") * row["pad"] + tok(b)
                    assert row["input"] == ids and len(ids) == 192
                    assert model.token_eos() == row["eos"]
                    assert [
                        model.detokenize([t], special=True).hex() for t in row["output"]
                    ] == row["pieces"]
                    assert (
                        model.detokenize(row["output"], special=True).decode(
                            "utf-8", "replace"
                        )
                        == row["raw"]
                    )
                    count += 1
        assert count == 180
        out[k] = dict(calls=count, input_ids=count * 192, output_ids=count * 24)
        model.close()
(HERE / "results/token_audit.json").write_text(json.dumps(out, indent=2) + "\n")
print(out)
