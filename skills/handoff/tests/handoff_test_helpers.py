"""handoff 腳本測試的共用輔助函式（暫存 git repo 的建立與操作）。

放在唯一名稱的模組而非 conftest.py：三個 skill 的 tests 目錄各有一份 conftest.py，
`from conftest import …` 會依 pytest 收集順序取到別的目錄那一份而匯入失敗。
"""

from __future__ import annotations

import subprocess
from pathlib import Path


def git(repo: Path, *args: str) -> str:
    """在暫存 repo 內執行 git，失敗即拋例外，回傳 stdout。"""
    proc = subprocess.run(
        ["git", "-C", str(repo), "-c", "core.quotepath=false", *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def make_repo(path: Path) -> Path:
    """建立含 docs/handoffs/ 三個目錄與一筆初始 commit 的暫存 git repo。"""
    path.mkdir(parents=True)
    # 實體路徑：macOS 的暫存目錄經 symlink，腳本以 pwd -P 輸出實體路徑
    path = path.resolve()
    git(path, "init", "-q")
    git(path, "config", "user.name", "測試者")
    git(path, "config", "user.email", "tester@example.invalid")
    git(path, "config", "commit.gpgsign", "false")
    (path / "CLAUDE.md").write_text("# 測試軍師\n", encoding="utf-8")
    for sub in ("docs/handoffs", "docs/handoffs/replies", "docs/handoffs/archive"):
        (path / sub).mkdir(parents=True, exist_ok=True)
    git(path, "add", "CLAUDE.md")
    git(path, "commit", "-q", "-m", "init")
    return path
