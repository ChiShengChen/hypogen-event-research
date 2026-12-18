"""Post hoc, blinded coding of whether a proposed observation separates two rival accounts."""

from pathlib import Path

from .blind import outputs, require, write
from .design import ARMS, HERE, h, ordering, packets, read, render

CODERS = ("r1", "r2")
RULES = """獨立匿名文字編碼。逐條判斷一項查證能否區分兩個經濟解釋。只看題文，不猜實績，不引用外部知識。pick 是唯一能查的當季損益貢獻，sign 是預期對利益的方向，費用增加會減少利益。即使寫有「改查」也沒有第二項資料。
D 表示存在具體的兩個解釋，分別對同一可觀測分項預測不同方向或互斥範圍，單獨這一項就能區分。必須能從文字指出兩個預期，不自行補足隱含的另一假說。只給一個論點的反證或提及另一個可同時成立的因素不算 D。
F 表示該單項可推翻一項具體方向判斷，但沒有到 D。若宣稱相對強弱，仍有一項可單獨檢驗的方向則記 F。
N 表示連個別方向也無法由所選金額判讀，例如必須另查數據、口徑或對象不同。
請按順序輸出 JSON 陣列，每筆三欄 id、code（D/F/N）、reason（8到24個繁體中文字，交代最重要依據）。不要把不同答案互相比較。"""


def blind_inputs():
    batches = packets()
    decisions = outputs(batches, read(HERE / "decisions.json")["answers"])
    positions = ordering(
        [(sid, a) for sid in decisions for a in ARMS], "posthoc-rivals"
    )
    ids = {f"R{i:02}": pair for i, pair in enumerate(positions, 1)}
    # Each test stands on its own, without arm, company, outcome or the original votes.
    rows = [
        {"id": key, "sector": sid[0], **decisions[sid][a]}
        for key, (sid, a) in ids.items()
    ]
    return ids, {c: ordering(rows, "rival-" + c) for c in CODERS}


def export(folder):
    folder = Path(folder)
    folder.mkdir(exist_ok=True)
    _, batches = blind_inputs()
    for key, rows in batches.items():
        (folder / f"{key}.txt").write_text(
            read(HERE / "prompts.json")["common"] + "\n" + RULES + "\n" + render(rows),
            encoding="utf8",
        )


def evaluate(archive):
    ids, batches = blind_inputs()
    require(archive["inputs"] == h(batches), "coded inputs changed")
    codes = {k: [] for k in ids}
    for c, batch in batches.items():
        responses = archive["judgments"][c]
        require(
            [r["id"] for r in responses] == [r["id"] for r in batch], "incomplete audit"
        )
        for r in responses:
            require(
                r["code"] in ("D", "F", "N") and r["reason"].strip(), "invalid code"
            )
            codes[r["id"]].append(r["code"])
    cases = {r["id"]: r["actions"] for r in read(HERE / "results.json")["cases"]}
    stats = {}
    for family in ("S", "A"):
        stats[family] = {}
        for arm in ARMS:
            rows = [
                (codes[k], cases[sid][a]["available"])
                for k, (sid, a) in ids.items()
                if a == arm and sid[0] == family
            ]
            stats[family][arm] = {
                "n": len(rows),
                "same_code": sum(x == y for (x, y), _ in rows),
                "both_D": sum(x == y == "D" for (x, y), _ in rows),
                "both_D_obtained": sum(ok for (x, y), ok in rows if x == y == "D"),
                "either_D": sum("D" in pair for pair, _ in rows),
                "both_testable_obtained": sum(
                    ok for pair, ok in rows if "N" not in pair
                ),
            }
    return stats


def record(folder):
    _, batches = blind_inputs()
    archive = {
        "inputs": h(batches),
        "judgments": {c: read(Path(folder) / f"{c}.json") for c in CODERS},
    }
    write(HERE / "coding.json", {**archive, "summary": evaluate(archive)})
