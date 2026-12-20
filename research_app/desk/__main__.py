"""Run the loopback-only pilot with an explicit private working directory."""

import argparse
import os
import sqlite3
from pathlib import Path

import uvicorn

from . import backup
from .server import Settings, create_app, initialize


def run():
    args = argparse.ArgumentParser(description="Hypogen Analyst Desk")
    args.add_argument(
        "action", choices=["init", "serve", "backup", "verify", "restore"]
    )
    args.add_argument("--directory", type=Path, default=Path.home() / ".hypogen-desk")
    args.add_argument("--snapshot", type=Path)
    args.add_argument("--port", type=int, default=8731)
    opt = args.parse_args()
    folder = opt.directory.expanduser().resolve()
    if opt.action == "init":
        if folder.exists():
            args.error("目錄已存在，不覆寫現有設定。")
        initialize(folder)
        print("已在私人目錄建立角色憑證，請分別交付後移走 onboarding.json。", folder)
        return
    config = folder / "settings.json"
    if not config.is_file():
        args.error("請先執行 init。")
    if os.name == "posix" and (
        folder.stat().st_mode & 0o077 or config.stat().st_mode & 0o077
    ):
        args.error("私人目錄須為 700，設定檔須為 600。")
    try:
        settings = Settings.model_validate_json(config.read_text(encoding="utf-8"))
    except ValueError:
        args.error("工作區設定不符，請核對角色、憑證摘要和網域。")
    if opt.action in ("backup", "verify", "restore"):
        if opt.snapshot is None:
            args.error("請用 --snapshot 指定備份目錄。")
        source = folder / "desk.sqlite3"
        key = bytes.fromhex(settings.audit_key)
        try:
            if opt.action == "backup":
                receipt = backup.backup(source, opt.snapshot, key)
            elif opt.action == "restore":
                receipt = backup.restore(opt.snapshot, source, key)
            else:
                receipt = backup.verify(opt.snapshot, key)
        except (OSError, ValueError, sqlite3.Error, TypeError):
            args.error(
                "備份作業未完成，請核對目錄、收據、權限及稽核金鑰。不覆寫既有檔案。"
            )
        print(f"驗證通過，共 {receipt['tickets']} 案、{receipt['events']} 筆事件。")
        return
    uvicorn.run(
        create_app(settings, folder / "desk.sqlite3"),
        host="127.0.0.1",
        port=opt.port,
        access_log=False,
        proxy_headers=False,
        server_header=False,
        limit_concurrency=24,
    )


if __name__ == "__main__":
    run()
