"""Local point-in-time backup, independent receipt and non-destructive recovery."""

import hmac
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from .workflow import digest, pack


def _read(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA query_only=ON")
    return db


def inspect(path, key):
    with closing(_read(path)) as db:
        db.execute("BEGIN")
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("資料庫結構損壞。")
        triggers = {
            r[0]
            for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='journal'"
            )
        }
        if triggers != {"no_delete", "no_update"}:
            raise ValueError("資料庫寫入防護異常。")
        heads = []
        count = 0
        for row in db.execute("SELECT * FROM journal ORDER BY tenant, ticket, seq"):
            item = dict(row)
            seal = item.pop("seal")
            ticket = (item["tenant"], item["ticket"])
            if not heads or heads[-1][:2] != ticket:
                heads.append((*ticket, 0, ""))
            if (
                heads[-1][2] + 1 != item["seq"]
                or heads[-1][3] != item["previous"]
                or not hmac.compare_digest(
                    seal, hmac.digest(key, pack(item).encode(), "sha256").hex()
                )
            ):
                raise ValueError("稽核鏈無法驗證。")
            heads[-1] = (*ticket, item["seq"], seal)
            count += 1
    snapshot = {"tickets": len(heads), "events": count, "heads_sha256": digest(heads)}
    return {
        **snapshot,
        "seal": hmac.digest(key, pack(snapshot).encode(), "sha256").hex(),
    }


def _copy(source, target):
    # Never overwrite an existing database. Keep incomplete copies out of service.
    staging = target.with_suffix(".partial")
    with closing(_read(source)) as src, closing(sqlite3.connect(staging)) as dst:
        src.backup(dst)
    os.chmod(staging, 0o600)
    return staging


def backup(source, folder, key):
    folder = Path(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    final = folder / "desk.sqlite3"
    temp = _copy(source, final)
    receipt = inspect(temp, key)
    with (folder / "receipt.json").open("x", encoding="utf-8") as out:
        out.write(pack(receipt))
    temp.rename(final)
    return receipt


def verify(folder, key):
    folder = Path(folder)
    value = inspect(folder / "desk.sqlite3", key)
    if value != json.loads((folder / "receipt.json").read_text(encoding="utf-8")):
        raise ValueError("備份與收據不符。")
    return value


def restore(folder, target, key):
    # Operator restores settings from a separate secret store into an empty workspace.
    receipt = verify(folder, key)
    target = Path(target)
    if (
        target.exists()
        or target.is_symlink()
        or any(target.parent.glob(target.name + "-*"))
    ):
        raise FileExistsError("現有資料庫或附屬檔不得覆蓋。")
    partial = target.with_suffix(".partial")
    if partial.exists() or partial.is_symlink():
        raise FileExistsError("暫存檔已存在。")
    temp = _copy(Path(folder) / "desk.sqlite3", target)
    if receipt != inspect(temp, key):
        raise ValueError("還原校驗失敗。")
    os.link(temp, target)
    temp.unlink()
    return receipt
