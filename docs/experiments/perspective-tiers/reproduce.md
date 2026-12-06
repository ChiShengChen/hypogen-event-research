# Reproducing the comparison

Use Python 3.11 or newer, the repository dependencies, NumPy and ReportLab. The reference application version is 2668749cb8f6a48a3c9de7f099ef9a26ef34a589. From this directory, check the design files and unpack the audit records.

```sh
sha256sum -c design.sha256
python -m zipfile -e records.zip .
python analyze.py
```

The analysis reads the archived outputs locally. It recreates the PDF, LaTeX tables, Markdown summary, issuer-level votes, preference estimates and resource table. Files ending in direct or hypogen contain one generated bundle, check status and call-level usage. In dh ballots the left bundle is direct. In hd ballots the left bundle is Hypogen. The reason and resource usage are retained for every judge response.

For fresh generation, use a separate copy without the records directory, sign in to a Codex CLI with access to all four model IDs, then run `PYTHONPATH=../../.. python run.py`. The runner skips completed records. Infrastructure failures are printed, and missing records can be retried by rerunning it. A new run can differ because the model services are stochastic. Times reflect client wall clock and concurrent execution.

The 12 summaries are drawn from the repository's paired earnings study. Input packets retain the original issuer URL, cutoff, excerpt and scope. See [the original study](../paired-earnings-12-issuers/) for their provenance.
