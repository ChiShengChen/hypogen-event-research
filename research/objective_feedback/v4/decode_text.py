"""Read the logged pieces without a model or tokenization dependency."""


def unpack(r):
    bb = b""
    used = 0
    reason = "limit"
    for bit, tok in zip(r["pieces"], r["output"]):
        if tok == r["eos"]:
            reason = "eos"
            break
        piece = bytes.fromhex(bit)
        if b"\n" in piece or b"\r" in piece:
            reason = "newline"
            pre = piece.split(b"\n")[0].split(b"\r")[0]
            used += int(bool(pre))
            bb += pre
            break
        bb += piece
        used += 1
    return dict(
        answer=bb.decode("utf-8", "replace").strip(),
        used=used,
        stop=reason,
        raw=b"".join(bytes.fromhex(bit) for bit in r["pieces"]).decode(
            "utf-8", "replace"
        ),
    )
