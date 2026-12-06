# Reproduce the comparison

Use a Python environment with the repository requirements, NumPy, and a signed-in Codex CLI offering the four generator IDs in bench.py and the gpt-5.6-sol judge. From the extracted audit directory, set PYTHONPATH to the Hypogen repository root at c0d20fe5f9956ab7062767edebae1c89160b95cc. Model aliases can change over time.

To regenerate the tables offline, retain the supplied records, run `sha256sum -c frozen.sha256` followed by `python report.py`. For fresh inference use a separate directory with the scripts, items.json and protocol.md, create an empty records directory, and run `python bench.py` followed by `python report.py`. Generation records include original JSON and per-call usage. An empty production return is scored as an empty candidate set. The judge receives only the shuffled text, the case and reference questions. s{index}_{flip}.json records retain zero-based matches, and bench.py reconstructs candidate ordering.

[ClaimDecomp](https://aclanthology.org/2022.emnlp-main.229/) · [AVeriTeC](https://fever.ai/dataset/averitec.html) · [Qasper](https://aclanthology.org/2021.naacl-main.365/) · [Prior input selection and English prompt benchmark](https://github.com/ChiShengChen/hypogen-event-research/pull/59)
