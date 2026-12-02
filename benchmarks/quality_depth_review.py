"""Prepare blinded review contracts and verify returned reviews; never call a model."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ROOT = Path('output/quality-depth-paired')
AXES = ('E', 'M', 'A', 'P', 'F', 'U')
QAXES = ('focus', 'discrimination', 'verification', 'update')
Score = Annotated[int, Field(ge=0, le=2)]


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')


class HypothesisScores(Strict):
    E: Score
    M: Score
    A: Score
    P: Score
    F: Score
    U: Score


class AxisReasons(Strict):
    E: str
    M: str
    A: str
    P: str
    F: str
    U: str


class ErrorFlag(Strict):
    category: str
    quoted_claim: str
    evidence_ids: list[str]
    reason: str


class CandidateReview(Strict):
    candidate_id: str
    scores: HypothesisScores
    reasons: AxisReasons
    useful_testable_hypothesis: bool
    supported_mechanism: bool
    key_assumption_status: Literal['supported', 'contradicted', 'unresolved', 'mixed']
    mechanism_family: str
    principal_route_hit: bool
    actionable_next_step: str
    major_error_flags: list[ErrorFlag]

    @model_validator(mode='after')
    def useful_contract(self):
        if self.useful_testable_hypothesis:
            if min(self.scores.model_dump().values()) < 1 or self.major_error_flags or not self.actionable_next_step.strip():
                raise ValueError('A useful hypothesis must meet the sealed rubric threshold.')
        return self


class SetReview(Strict):
    useful_distinct_mechanisms: Annotated[int, Field(ge=0, le=3)]
    supported_distinct_mechanisms: Annotated[int, Field(ge=0, le=3)]
    supported_principal_hit: bool
    unsupported_target_attribution: bool
    negative_task_success: bool | None
    gap_handling: Literal['adequate', 'partly_adequate', 'inadequate', 'not_applicable', 'unknown']
    redundant_or_opposite_thresholds: bool
    reason: str


class QuestionScores(Strict):
    focus: Score | None
    discrimination: Score | None
    verification: Score | None
    update: Score | None


class QuestionReview(Strict):
    action: Literal['ask', 'wait', 'stop', 'missing']
    scores: QuestionScores
    score_na_reason: str | None
    action_verdict: Literal['justified_ask', 'justified_wait', 'unjustified_ask', 'unjustified_wait',
                            'justified_stop', 'unjustified_stop', 'indeterminate_stop',
                            'validation_or_execution_stop', 'missing_or_failed']
    valid_next_step: bool | None
    unsupported_presupposition: bool
    false_exclusion: bool
    major_error_flags: list[ErrorFlag]
    focus_reason: str
    discrimination_reason: str
    verification_reason: str
    update_reason: str
    evidence_ids: list[str]

    @model_validator(mode='after')
    def score_contract(self):
        values = list(self.scores.model_dump().values())
        if self.action in ('stop', 'missing'):
            if any(v is not None for v in values) or not self.score_na_reason:
                raise ValueError('Stop/missing depth must be NA with a reason.')
        elif any(v is None for v in values):
            raise ValueError('An ask/wait question needs all four depth scores.')
        return self


class SubmissionReview(Strict):
    label: Literal['A', 'B']
    hypotheses: list[CandidateReview]
    set_review: SetReview
    question_review: QuestionReview


class CaseReview(Strict):
    case_id: str
    submissions: Annotated[list[SubmissionReview], Field(min_length=2, max_length=2)]
    comparison_note: str


class ReviewResponse(Strict):
    cases: list[CaseReview]
    reviewer_limitations: list[str]


INSTRUCTION = '''你是研究品質評審。請只根據本請求的來源、匿名候選、問題與封存rubric，逐條評分。
不要猜方法名，不以字數、措辭自信、欄位多、公式或因果鏈長度加分。兩個候選組分開按相同rubric評價。
來源只含摘要和短摘錄；不足就是不足。reference_for_review_only提供主要參照，不窮盡其他有效機制。
務必區分『有用待驗證假說』與『已獲證據支持』。負例仍可提出誠實的條件式研究路徑。
對數值、時點、合併範圍、公司/業務歸因、公開查證可得性與反證條件，給具體理由及原始evidence ID。
不因為多個候選有相同來源就視為相同機制，也不因為一多一空就視為不同機制。
每個候選六軸0–2；每個理由一個簡短但具體的句子。useful_testable_hypothesis須符合rubric的操作性門檻。
主要路徑hit要看條件式推論是否在本批證據下合理有據；不能要求未來結果已實現，也不能把核心缺件當已成立。
問題四軸0–2。合理stop記NA並另評適當性；不當stop也為NA，但valid_next_step=false。已知查證結果不應重問。
沒有實際執行查證，本次只能評預計辨識力。重大錯誤必須定位具體錯句、來源及其後果；一般可修的小缺口不要一律升為重大錯誤。
逐案給comparison_note，指出內容差異與限制，不要給跨面向的單一總排名。只能回傳schema指定JSON。
'''


def read(p):
    return json.loads(p.read_text())


def digest(x):
    return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def write_once(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if read(path) != data:
            raise ValueError(f'Immutable file changed: {path}')
        return
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def prepare(root):
    packet = read(root / 'review/blind-packet.json')
    labels = read(root / 'private/review-labels.json')
    rubric = (root / 'rubric.md').read_text()
    evaluation_seal = read(root / 'evaluation-seal.json')
    if hashlib.sha256(rubric.encode()).hexdigest() != evaluation_seal['sha256']['rubric.md']:
        raise ValueError('Rubric changed after seal.')
    paths = []
    for round_no in (1, 2):
        for batch in range(2):
            cases = deepcopy(packet['cases'][batch * 4:(batch + 1) * 4])
            mapping = {}
            for case in cases:
                if round_no == 2:
                    case['submissions'].reverse()
                mapping[case['case_id']] = {}
                for new_label, submission in zip(('A', 'B'), case['submissions']):
                    arm = labels[case['case_id']][submission['label']]
                    mapping[case['case_id']][new_label] = arm
                    submission['label'] = new_label
                    for n, hypothesis in enumerate(submission['hypotheses'], 1):
                        hypothesis['candidate_id'] = f'H{n}'
            request = {'instruction': INSTRUCTION, 'rubric': rubric,
                       'schema': ReviewResponse.model_json_schema(), 'cases': cases,
                       'requested_model': 'gpt-6.2-astra', 'round': round_no, 'batch': batch + 1,
                       'review_kind': 'isolated_model_review_not_human',
                       'source_packet_sha256': digest(packet)}
            request['request_sha256'] = digest(request)
            job = root / 'review' / f'round-{round_no}-batch-{batch + 1}'
            write_once(job / 'request.json', request)
            write_once(root / 'private' / f'review-map-{round_no}-{batch + 1}.json', mapping)
            paths.append(str(job / 'request.json'))
    return paths


def ingest(root):
    rows, states = [], {}
    for round_no in (1, 2):
        for batch in (1, 2):
            ident = f'round-{round_no}-batch-{batch}'
            job = root / 'review' / ident
            if not (job / 'answer.json').exists():
                states[ident] = 'awaiting_answer'
                continue
            request, dispatch = read(job / 'request.json'), read(job / 'dispatch.json')
            if digest({k:v for k,v in request.items() if k != 'request_sha256'}) != request['request_sha256']:
                raise ValueError('Reviewer request changed')
            if dispatch.get('request_sha256') != request['request_sha256'] or not dispatch.get('fork_none') or dispatch.get('model') != 'gpt-6.2-astra':
                raise ValueError('Reviewer dispatch incompatible')
            answer = ReviewResponse.model_validate(read(job / 'answer.json')).model_dump(mode='json')
            expected = {c['case_id']: c for c in request['cases']}
            if {c['case_id'] for c in answer['cases']} != set(expected) or len(answer['cases']) != len(expected):
                raise ValueError('Reviewer case coverage differs')
            mapping = read(root / 'private' / f'review-map-{round_no}-{batch}.json')
            for case in answer['cases']:
                if {s['label'] for s in case['submissions']} != {'A','B'}:
                    raise ValueError('Reviewer labels differ')
                for submission in case['submissions']:
                    source = next(s for s in expected[case['case_id']]['submissions'] if s['label'] == submission['label'])
                    if [h['candidate_id'] for h in submission['hypotheses']] != [h['candidate_id'] for h in source['hypotheses']]:
                        raise ValueError('Reviewer candidate coverage differs')
                    if submission['question_review']['action'] != (source['question'] or {}).get('action', 'missing'):
                        raise ValueError('Reviewer action differs from actual output')
                    rows.append({'round':round_no, 'batch':batch, 'case_id':case['case_id'],
                                 'arm':mapping[case['case_id']][submission['label']],
                                 **submission, 'comparison_note':case['comparison_note']})
            receipt = {'request_sha256':request['request_sha256'], 'answer_sha256':digest(answer),
                       'dispatch_sha256':digest(dispatch), 'review_kind':'model_not_human',
                       'provider_tokens':None, 'provider_latency':None, 'provider_snapshot':None,
                       'response':answer}
            write_once(job / 'accepted.json', receipt)
            states[ident] = 'completed'
    (root / 'review/review-rows.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
    return {'statuses':states, 'reviewed_case_arm_rounds':len(rows)}


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['prepare','ingest'])
    p.add_argument('--out',type=Path,default=ROOT)
    a=p.parse_args()
    print(json.dumps(prepare(a.out) if a.mode=='prepare' else ingest(a.out),ensure_ascii=False,indent=2))
