"""V20 offline generation through build_report. Content-addressed deterministic request log."""
import hashlib
import json
from pathlib import Path
import sys
import time
from typing import get_args

from research_app.auto_questions import Axis
from research_app.supply_research import SupplyBatch, Kind

from research.token_efficiency.retrieval import FILES, MODELS
from research_app.adapters import ScenarioCodex, with_generation
from research_app.competing import Proposal, CrossReview
from research_app.research import build_report
from research_app.schema import Event
from research_app.token_efficiency import V2, V5, V6, V7

HERE = Path(__file__).resolve().parent
PROFILES = {"off": None, "v2": V2, "v5": V5, "v6": V6, "v7": V7}


def literal(text):
    return json.dumps(text, ensure_ascii=False)


def enum(values):
    return "(" + " | ".join(literal(literal(x)) for x in values) + ")"


def obj(fields):
    return " ".join([literal("{")] + [literal(("," if i else "") + literal(k) + ":") + " " + v
                                       for i, (k, v) in enumerate(fields.items())] + [literal("}")])


def grammar(schema, data, natural=False):
    if schema is Proposal:
        ids = enum([r["id"] for r in data["evidence"]])
        case = obj(dict(title="txt", driver="txt", conditions='"[" txt "]"', mechanism="txt",
                        financial_metric="txt", direction=enum(["up", "down", "flat", "unknown"]),
                        scale_basis_or_gap="txt", baseline="txt", public_metric="txt",
                        public_source="txt", observation_period="txt",
                        review_by=enum(["2025-01-31", "2025-04-30"]),
                        prediction="txt", falsifier="txt",
                        evidence_ids=f'"[" {ids} ("," {ids})? "]"'))
        root = obj(dict(case=case, gap='"null"'))
        if natural:
            root += " | " + obj(dict(case='"null"', gap="txt"))
    elif schema is SupplyBatch:
        ids = enum([r["id"] for r in data["evidence"]])
        refs = f'"[" {ids}? "]"'
        access = enum(["public", "uncertain"])
        code = '"[" ' + enum(["A", "B"]) + ' "]"'
        level = enum(["low", "medium", "high"])
        test = obj(dict(scope_match=enum(["matched", "aggregate", "unknown"]), access=access,
                        confounder="txt", assumption="txt", control='"null"', primary=code, rival=code, needed="txt"))
        candidate = obj(dict(stance="txt", axis=enum(get_args(Axis)), driver="txt", metric="txt",
                             scope="txt", period="txt", source="txt", baseline="txt", question="txt",
                             counter_question="txt", mechanism="txt", rival="txt", expected="txt",
                             alternative="txt", update="txt", alternative_update="txt", profit_flip="txt",
                             action=enum(["ask", "wait"]), evidence_ids=refs, proxy="boolean",
                             effort=level, impact=level, test=test))
        path = obj(dict(kind=enum(get_args(Kind)), signal="txt", actor="txt", affected="txt",
                        product="txt", mechanism="txt", rival="txt", question="txt", check="txt",
                        when="txt", flip="txt", evidence_ids=refs))
        root = obj(dict(event_type="txt", target=enum([data["target"]]), horizon=enum([data["horizon"]]),
                        summary="txt", candidates='"[" (' + candidate + ')? "]"', gaps='"[" txt "]"',
                        paths='"[" (' + path + ')? "]"'))
    else:
        assert schema is CrossReview
        items = [obj(dict(stance=enum([side]), keep="boolean",
                          axis=enum("price volume mix unit_cost fixed_cost timing financing other".split()),
                          issues='"[]"', reason="txt", patches='"[]"', rival="txt", discriminator="txt",
                          flip="txt", check_now="txt", proxy="boolean", test='"null"'))
                 for side in data["drafts"]]
        root = obj(dict(target=enum([data["target"]]), items='"[" ' + ' "," '.join(items) + ' "]"',
                        supply_chain='"[]"', trade_opportunities='"[]"', business_linkages='"[]"',
                        business_linkage_gap="txt"))
    rules = "root ::= " + root + "\n" + r'''txt ::= "\"" [^"\\\x00-\x1f]{1,28} "\""
boolean ::= "true" | "false"
'''
    return rules.replace("{1,28}", "{1,42}") if natural and schema is Proposal else rules


class Local(ScenarioCodex):
    def __init__(self, name, cache, net=None, natural=False):
        self.natural = natural
        self.identity = {"mode": "offline", "provider": "offline", "model": "qwen-1.5b-q4"}
        if PROFILES[name]:
            self.identity["token_efficiency"] = PROFILES[name]
        self.cache, self.net, self.trace = cache, net, []

    def _generate(self, schema, instruction, data):
        if schema is Proposal and not self.natural:
            instruction = instruction.replace("無足夠根據時 case=null 並填 gap。否則 gap=null。",
                                              "此為壓力測試，請提出一條條件式草稿，缺口寫在規模欄，交由覆核決定是否淘汰。")
        prompt = ("<|im_start|>system\nYou are a financial research analyst. Use Traditional Chinese."
                  "<|im_end|>\n<|im_start|>user\n" + self._prompt(instruction, data) +
                  "<|im_end|>\n<|im_start|>assistant\n")
        rules = grammar(schema, data, self.natural)
        digest = hashlib.sha256((prompt + "\0" + rules).encode()).hexdigest()
        self.trace.append(digest)
        if digest not in self.cache and self.net is not None and not self.natural and log_path(True).exists():
            # A shared final question pass is identical when no proposals survived either arm.
            for line in log_path(True).read_text().splitlines():
                if digest in line and json.loads(line)["key"] == digest:
                    self.cache[digest] = json.loads(line)
                    with log_path(False).open("a") as stream:
                        print(line, file=stream)
                    break
        if digest not in self.cache:
            from llama_cpp import LlamaGrammar
            assert self.net is not None
            start = time.monotonic()
            tokens = self.net.tokenize(prompt.encode(), special=True, add_bos=False)
            print("start", data.get("stance", schema.__name__), len(tokens), digest[:10], flush=True)
            output = self.net.create_completion(tokens, max_tokens=1500, temperature=0, repeat_penalty=1,
                                                seed=42, grammar=LlamaGrammar.from_string(rules, verbose=False))
            answer = output["choices"][0]["text"]
            record = dict(key=digest, stage=data.get("stance", schema.__name__), usage=output["usage"],
                          answer=answer, finish=output["choices"][0]["finish_reason"])
            print("done", round(time.monotonic() - start, 1), record["usage"], answer[:90], flush=True)
            self.cache[digest] = record
            with log_path(self.natural).open("a") as stream:
                print(json.dumps(record, ensure_ascii=False), file=stream)
        return schema.model_validate_json(self.cache[digest]["answer"])


def log_path(natural):
    return HERE / ("natural.jsonl" if natural else "calls.jsonl")


def evaluate(net=None, natural=False):
    path = log_path(natural)
    cache = {r["key"]: r for r in map(json.loads, path.read_text().splitlines())} if path.exists() else {}
    results = {}
    event = Event.model_validate_json(FILES[0].read_bytes())
    assert FILES[0].stem == "asml-earnings"
    for name in PROFILES:
        engine = with_generation(Local(name, cache, net, natural), "v20")
        report = build_report(event, engine)
        usage = {k: sum(cache[d]["usage"][k] for d in engine.trace)
                 for k in ("prompt_tokens", "completion_tokens", "total_tokens")}
        results[name] = dict(trace=engine.trace, usage=usage, audit=report["competition"],
                             final=report["stance_cases"], questions=report["auto_questions"])
        print(name, usage, report["competition"]["accepted"], flush=True)
    return results


if __name__ == "__main__":
    natural = "--natural" in sys.argv
    if natural:
        sys.argv.remove("--natural")
    if len(sys.argv) > 1:
        from llama_cpp import Llama
        with open(sys.argv[1], "rb") as weights:
            assert hashlib.file_digest(weights, "sha256").hexdigest() == MODELS["qwen"][-1]
        net = Llama(model_path=sys.argv[1], n_ctx=8192, n_batch=512, n_threads=4,
                    n_threads_batch=4, verbose=False)
        try:
            results = evaluate(net, natural)
        finally:
            net.close()
    else:
        results = evaluate(natural=natural)
    (HERE / ("natural.json" if natural else "results.json")).write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
