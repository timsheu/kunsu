"""
test_handoff_graph_cli.py — scripts/handoff-graph.py CLI 測試（計畫 U5）

  - 暫存軍師含依賴 → DEP:B\twaiting\tA
  - --role 過濾只列 to: 該角色
  - 無依賴 → DEP_NONE
  - 目錄不存在 → DEP_NONE、exit 0
  - 沙盤模組匯入失敗（腳本複製到暫存目錄執行，路徑推算落空）→ DEP_ERROR、exit 0
  - 循環／無法解析／異常行
  - 頂層待上線 → PARKED:<檔名>\t<線別>，依檔名排序、無線別留空欄；--role 過濾收件角色；
    無待上線不印；不影響 DEP_NONE 的印出條件
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "handoff-graph.py"


def _run(*args: str, script: Path = SCRIPT) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True)


def _mk(directory: Path, name: str, *, status: str = "open", depends_on: str | None = None,
        to: str = "backend", series: str | None = None) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    dep = f"depends_on: {depends_on}\n" if depends_on else ""
    ser = f"series: {series}\n" if series else ""
    (directory / name).write_text(
        f"---\ntitle: {name[:-3]}\ntype: handoff\nstatus: {status}\nfrom: kunsu\nto: {to}\n"
        f"created: 2026-09-01\n{dep}{ser}---\n\n# x\n", encoding="utf-8")


A, B, C = "2026-09-01-a.md", "2026-09-02-b.md", "2026-09-03-c.md"


def test_waiting_line(tmp_path):
    top = tmp_path / "docs" / "handoffs"
    _mk(top, A, to="ios-app")
    _mk(top, B, depends_on=f"[{A}]")
    r = _run(str(tmp_path))
    assert r.returncode == 0
    assert f"DEP:{B}\twaiting\t{A}" in r.stdout.splitlines()
    assert f"DEP:{A}\tready\t" in r.stdout.splitlines()


def test_role_filter(tmp_path):
    top = tmp_path / "docs" / "handoffs"
    _mk(top, A, to="ios-app")
    _mk(top, B, depends_on=f"[{A}]", to="backend")
    r = _run(str(tmp_path), "--role", "backend")
    lines = r.stdout.splitlines()
    assert lines == [f"DEP:{B}\twaiting\t{A}"]


def test_no_dependency_prints_none(tmp_path):
    _mk(tmp_path / "docs" / "handoffs", A)
    r = _run(str(tmp_path))
    assert r.returncode == 0 and r.stdout.strip() == "DEP_NONE"


def test_missing_directory_prints_none():
    r = _run("/nonexistent/kunsu-xyz")
    assert r.returncode == 0 and r.stdout.strip() == "DEP_NONE"


def test_missing_argument_prints_error():
    r = _run()
    assert r.returncode == 0 and r.stdout.startswith("DEP_ERROR:")


def test_import_failure_prints_error_exit_zero(tmp_path):
    """腳本複製到暫存目錄執行，parents[2]/kunsu-dashboard 不存在 → 匯入失敗 → DEP_ERROR。"""
    copy = tmp_path / "x" / "y" / "handoff-graph.py"
    copy.parent.mkdir(parents=True)
    shutil.copy(SCRIPT, copy)
    r = _run(str(tmp_path), script=copy)
    assert r.returncode == 0
    assert r.stdout.startswith("DEP_ERROR:")


def test_issue_lines(tmp_path):
    top = tmp_path / "docs" / "handoffs"
    archive = top / "archive"
    _mk(top, A, depends_on=f"[{B}]")
    _mk(top, B, depends_on=f"[{A}, nope.md]")
    _mk(archive, C, status="open")
    r = _run(str(tmp_path))
    lines = r.stdout.splitlines()
    assert f"DEP_CYCLE:{A},{B}" in lines
    assert f"DEP_UNRESOLVED:{B}\tnope.md\tnot_found" in lines
    assert f"DEP_ANOMALY:{C}\tarchived_not_done" in lines


def test_parked_lines_with_and_without_series(tmp_path):
    top = tmp_path / "docs" / "handoffs"
    _mk(top, B, status="awaiting-release", to="backend")
    _mk(top, A, status="awaiting-release", to="ios-app", series="login-revamp")
    _mk(top, C)  # 非待上線，不印
    r = _run(str(tmp_path))
    assert r.returncode == 0
    parked = [ln for ln in r.stdout.splitlines() if ln.startswith("PARKED:")]
    assert parked == [f"PARKED:{A}\tlogin-revamp", f"PARKED:{B}\t"]


def test_parked_role_filter(tmp_path):
    top = tmp_path / "docs" / "handoffs"
    _mk(top, A, status="awaiting-release", to="ios-app", series="s1")
    _mk(top, B, status="awaiting-release", to="backend")
    r = _run(str(tmp_path), "--role", "backend")
    assert [ln for ln in r.stdout.splitlines() if ln.startswith("PARKED:")] == [f"PARKED:{B}\t"]


def test_no_parked_means_no_parked_lines(tmp_path):
    top = tmp_path / "docs" / "handoffs"
    _mk(top, A, to="ios-app")
    _mk(top, B, depends_on=f"[{A}]")
    assert "PARKED:" not in _run(str(tmp_path)).stdout


def test_parked_does_not_change_dep_none(tmp_path):
    """只有待上線、無任何 DEP 類行：DEP_NONE 照印，PARKED 行另附。"""
    top = tmp_path / "docs" / "handoffs"
    _mk(top, A, status="awaiting-release")
    r = _run(str(tmp_path))
    assert r.stdout.splitlines() == ["DEP_NONE", f"PARKED:{A}\t"]


def test_archived_awaiting_release_is_not_parked(tmp_path):
    """PARKED 只列頂層；archive 內的待上線是異常，不算停放中。"""
    top = tmp_path / "docs" / "handoffs"
    _mk(top / "archive", A, status="awaiting-release")
    r = _run(str(tmp_path))
    assert "PARKED:" not in r.stdout
    assert f"DEP_ANOMALY:{A}\tarchived_not_done" in r.stdout.splitlines()
