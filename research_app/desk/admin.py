"""Offline, local administrator operations. Restart the service after every change."""

import argparse
import hashlib
import json
import os
import secrets
from pathlib import Path
from uuid import uuid4

from .server import ROLES, Account, Settings


def _private_write(path, data):
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
        "w",
        encoding="utf-8",
    ) as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())


def manage(folder, action, tenant, name, role=None):
    folder = Path(folder).expanduser().resolve()
    config = folder / "settings.json"
    if config.is_symlink() or (
        os.name == "posix"
        and (folder.stat().st_mode & 0o077 or config.stat().st_mode & 0o077)
    ):
        raise ValueError("不接受共享目錄或連結設定檔。")
    lock = folder / "admin.lock"
    lock.mkdir(mode=0o700)
    try:
        raw = Settings.model_validate_json(config.read_bytes()).model_dump(mode="json")
        selected = next(
            (a for a in raw["accounts"] if a["tenant"] == tenant and a["name"] == name),
            None,
        )
        token = secrets.token_urlsafe(32)
        fingerprint = hashlib.sha256(token.encode()).hexdigest()
        if action == "issue" and selected is None:
            acc = Account(tenant=tenant, name=name, role=role, key_hash=fingerprint)
            selected = acc.model_dump()
            raw["accounts"].append(selected)
        elif (
            selected
            and not selected["disabled"]
            and role is None
            and action in ("revoke", "rotate")
        ):
            selected.update(key_hash=fingerprint, disabled=action == "revoke")
        else:
            raise ValueError("帳號、工作區或角色不符。")
        safe = Settings.model_validate(raw)
        receipt = None
        if action != "revoke":
            receipt = folder / ("enroll-" + uuid4().hex + ".json")
            _private_write(
                receipt,
                {
                    "name": name,
                    "workspace": tenant,
                    "role": selected["role"],
                    "token": token,
                },
            )
        staging = lock / "next.json"
        try:
            _private_write(staging, safe.model_dump(mode="json"))
            os.replace(staging, config)
        except BaseException:
            if receipt:
                receipt.unlink(missing_ok=True)
            raise
        return receipt
    finally:
        (lock / "next.json").unlink(missing_ok=True)
        lock.rmdir()


def run():
    parser = argparse.ArgumentParser(
        description="Hypogen Desk offline access administration"
    )
    parser.add_argument("action", choices=("issue", "rotate", "revoke"))
    parser.add_argument("--name", required=True)
    parser.add_argument("--role", choices=ROLES)
    parser.add_argument("--workspace", default="pilot")
    parser.add_argument("--directory", type=Path, default=Path.home() / ".hypogen-desk")
    opt = parser.parse_args()
    try:
        result = manage(opt.directory, opt.action, opt.workspace, opt.name, opt.role)
    except (ValueError, OSError):
        parser.error(
            "更新失敗。請確認權限、名稱與角色。只有新增時須指定角色，停用的帳號不可重用。"
        )
    if result:
        print("請將私人金鑰交付該使用者，交付後移走檔案。", result)
    print("請重啟研究台，使新設定生效。")


if __name__ == "__main__":
    run()
