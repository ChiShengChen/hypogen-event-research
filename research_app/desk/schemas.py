"""Export standalone JSON Schema documents without reading local credentials."""

import json

from ..analyst_core import AnalystRequest, AnalystResult
from .workflow import Decision, Settlement, Submission


def contracts():
    return {
        t.__name__: t.model_json_schema()
        for t in (Submission, Decision, Settlement, AnalystRequest, AnalystResult)
    }


if __name__ == "__main__":
    print(json.dumps(contracts(), ensure_ascii=False, indent=2))
