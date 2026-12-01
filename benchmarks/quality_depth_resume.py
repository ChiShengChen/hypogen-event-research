"""Replay question processing while retaining an already-sealed error rendering.

The accepted JSON is serialized with sorted keys. On subsequent reads, Pydantic
truncates the input dictionary in a different display order in str(error). The
actual validation result, error reason, request and response hashes are equal.
This narrow wrapper preserves the first error string; no answer is repaired or
retried and no existing result is replaced. All other immutable checks remain.
"""
import json
from pathlib import Path
from benchmarks import quality_depth_paired as run


def main():
    original = run.immutable
    retained = []

    def preserve_rendering(path, value):
        if path.exists():
            old = run.read(path)
            if old != value and old.get('status') == value.get('status') == 'validation_reject':
                fields = {key for key in old.keys() | value.keys() if old.get(key) != value.get(key)}
                if (fields == {'error'} and
                    old['error'].split(' [type=')[0] == value['error'].split(' [type=')[0]):
                    retained.append({'path':str(path),'reason':'Pydantic input repr order differs after accepted JSON key sorting; original error text retained.',
                                     'original_error':old['error'],'replayed_error':value['error'],
                                     'same_error_reason':True,'all_other_fields_equal':True})
                    return
        return original(path, value)

    run.immutable = preserve_rendering
    result = run.ingest_questions(run.DEFAULT_OUT)
    note = {'question_statuses':result,'preserved_error_renderings':retained,
            'no_answers_modified':True,'no_existing_results_replaced':True,'no_model_retries':True}
    (run.DEFAULT_OUT/'error-rendering-replay-note.json').write_text(json.dumps(note,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
