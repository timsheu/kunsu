"""
conftest.py — handoff 腳本測試共用 fixture

統計檔隔離：部分情境會實跑 kunsu-inbox 的 scan-replies.sh，該腳本會把掃描
統計寫入 ~/.claude/kunsu-scan-stats.json。不隔離的話，測試會把暫存 repo 的
路徑寫進使用者的真實統計檔，故所有測試一律把統計導向暫存檔。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from handoff_test_helpers import make_repo  # noqa: E402


@pytest.fixture(autouse=True)
def _isolate_scan_stats(tmp_path, monkeypatch) -> None:
    """所有測試一律把掃描統計導向暫存檔，不觸碰真實 ~/.claude/。"""
    monkeypatch.setenv("KUNSU_SCAN_STATS_FILE", str(tmp_path / "kunsu-scan-stats.json"))


@pytest.fixture
def repo(tmp_path) -> Path:
    return make_repo(tmp_path / "repo")
