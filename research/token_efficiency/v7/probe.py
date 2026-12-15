"""New synthetic holdout. Enumerate every subset of two unprotected disclosures."""
import hashlib
import json
from pathlib import Path
import sys

from research.token_efficiency.retrieval import MODELS, prefix, suffix
from research_app.token_efficiency import serialize, V2

HERE = Path(__file__).resolve().parent
# Synthetic fixtures only. Rotate the two optional rows across label positions.
FIXTURES = {
    "rail": ("車隊交付對收入認列有何影響？", (1, 5), [
        "上季基準為一百輛新車，收入主要來自都會區的通勤列車業務。",
        "每輛車必須在終點站完成夜間試運轉，交付後才可認列整筆尾款。",
        "北區訂單需求回升，兩家地方營運商已經簽回新車增購合約。",
        "車廠人員短缺造成成本上升風險，旺季可能改採週末兩班制。",
        "公司預計下月公告確認時程，現階段行車測試由客戶負責安排。",
        "外地供應商的牽引馬達已經運抵組裝廠，首批零件將先用於維修備品庫存，後續批次才會分配到新造列車。"]),
    "retail": ("門市價格變化能否改善獲利？", (0, 4), [
        "旗艦店的售價在週末改採分區計算，會員折扣由品牌與門市平均分攤，網路通路沿用舊有計畫。",
        "去年同期基準包含一間已結束營業的車站門市以及兩間臨時店。",
        "近期團購需求成長，新開設的社區店也收到多筆企業訂單。",
        "冷藏設備租金上漲帶來成本風險，續約條件將按店面面積調整。",
        "自有品牌取得更多貨架空間，市佔變動仍需參照同店銷售資料。",
        "財務部下月公告確認時程，第一次披露將涵蓋所有直營店面。"]),
    "power": ("發電產能如何轉化為收入？", (2, 3), [
        "上季基準包含沿海風場的售電收入，內陸專案仍在建設階段。",
        "工業用戶的綠電需求回升，新簽訂單主要集中在北部工業區。",
        "新案場的產能必須在完成電網同步測試以後才能納入營運統計。",
        "地方單位只核發臨時許可，正式併網文件仍須經過環境審查及公聽程序才會生效。",
        "融資成本上升風險集中在浮動利率借款，既有債券維持固定息票。",
        "管理層將公告確認時程，第一份月報預計在試營運結束後發布。"]),
}


def packet(case):
    event, _, texts = FIXTURES[case]
    rows = [dict(id=f"{case}-{i}", quote=text, kind="disclosure", synthetic=False,
                 source="fictional fixture", document_id=f"doc-{i}") for i, text in enumerate(texts)]
    return dict(event_text="虛構測試。" + event, as_of="2025-01-01", target=case, horizon="下季", evidence=rows)


def panels():
    for case, (_, optional, _) in FIXTURES.items():
        rows = packet(case)["evidence"]
        for mask in range(4):
            labels = [i for i in range(len(rows)) if i not in optional or mask & (1 << optional.index(i))]
            yield case, labels, [dict(rows[i], label=i) for i in labels]


def run(weights, model):
    from llama_cpp import Llama, llama_get_logits_ith

    path = weights / f"{model}.gguf"
    with path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == MODELS[model][-1]
    net = Llama(model_path=str(path), n_ctx=4096, n_batch=512, n_threads=4, n_threads_batch=4, verbose=False)

    def tokens(text):
        return net.tokenize(text.encode(), special=True, add_bos=False)

    try:
        with (HERE / (model + ".jsonl")).open("x") as out:
            for case, labels, rows in panels():
                data = serialize({"evidence": rows}, {"token_efficiency": V2})
                shared = tokens(prefix(model, data))
                net.reset()
                net.eval(shared)
                for row in rows:
                    quote = row["quote"]
                    start = (len(quote) - 24) // 2
                    excerpt = quote[start:start + 24]
                    assert len(excerpt) == 24 and sum(excerpt in r["quote"] for r in rows) == 1
                    net.n_tokens = len(shared)
                    net.eval(tokens(suffix(model, excerpt)))
                    logits = llama_get_logits_ith(net._ctx.ctx, -1)
                    scores = []
                    for label in labels:
                        token, = tokens(str(label))
                        scores.append(float(logits[token]))
                    print(json.dumps(dict(case=case, labels=labels, gold=row["label"], scores=scores),
                                     allow_nan=False), file=out, flush=True)
    finally:
        net.close()


if __name__ == "__main__":
    for key in MODELS:
        run(Path(sys.argv[1]), key)
