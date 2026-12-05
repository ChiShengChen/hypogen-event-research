from pathlib import Path
import hashlib
import hmac
import json

root = Path(__file__).resolve().parent.parent
out = root / "rerank"
def read(path):
    return json.loads((root / path).read_text())

def write(name, value):
    (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")

# Reconstructible using the original sealed assignment. Labels and old votes
# never affect either candidate's score, priority or next opponent.
seed = hashlib.sha256((root / "private/key-human.json").read_bytes()).digest()
def order(purpose, case):
    return hmac.digest(seed, (purpose + "|" + case).encode(), "sha256")

native = read("private/native.json")
control = read("private/reflection.json")
decisions = read("rerank/decisions.json")
cases = {r["id"]: r for r in read("input/dev.json")}
changed = [k for k, r in decisions.items() if native[k][r["first_index"]] != native[k][0]]
changed.sort(key=lambda k: order("dev-one-hour-order-v1", k))
left_count = (len(changed) + (order("parity", "")[0] % 2)) // 2
promoted_left = set(sorted(changed, key=lambda k: order("dev-one-hour-side-v1", k))[:left_count])
ballot, key = [], {}
for position, k in enumerate(changed, 1):
    promoted = native[k][decisions[k]["first_index"]]
    reference = control[k][0]
    left, right = (promoted, reference) if k in promoted_left else (reference, promoted)
    ballot.append(dict(position=position, case=k, company=cases[k]["target"], date=cases[k]["date"],
                       evidence=cases[k]["evidence"], A=left, B=right))
    key[k] = "A" if k in promoted_left else "B"
write("ballot.json", ballot)
write("key.json", key)
for item in ballot:
    k = item["case"]
    assert item[key[k]] == native[k][decisions[k]["first_index"]]
    assert item["B" if key[k] == "A" else "A"] == control[k][0]
assert abs(2*len(promoted_left)-len(changed)) <= 1
print(json.dumps(ballot[0], ensure_ascii=False, indent=2))
