"""archive-handoff.sh 的停放、退回與歸檔測試。

以暫存 git repo 實跑腳本（macOS 內建 /bin/bash 3.2，確認相容性），斷言檔案
狀態、frontmatter status 與 stdout 印出的待確認 commit 指令。
"""

from __future__ import annotations

import shlex
import subprocess
from pathlib import Path

import pytest

from handoff_test_helpers import git, make_repo

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "skills" / "handoff" / "scripts" / "archive-handoff.sh"
SCAN_REPLIES = REPO_ROOT / "skills" / "kunsu-inbox" / "scripts" / "scan-replies.sh"
# 改動前的腳本版本（加入停放／退回之前最後一次修改此腳本的 commit），作為
# 只傳位置參數時的輸出基準；釘住 commit 而非 HEAD，改動 commit 之後仍有效
BASELINE_COMMIT = "74bbf6f92218532f8b623fa6f3d458a4d36f8ba5"
BASH = "/bin/bash"


# ── 輔助 ────────────────────────────────────────────────────────────────


def write_handoff(repo: Path, name: str, status: str = "open") -> Path:
    p = repo / "docs" / "handoffs" / name
    p.write_text(
        f"---\nfrom: 軍師\nto: 後台\nstatus: {status}\n---\n\n# 交接內文\n\nstatus: 內文不動\n",
        encoding="utf-8",
    )
    return p


def write_reply(repo: Path, stem: str, n: int) -> Path:
    p = repo / "docs" / "handoffs" / "replies" / f"{stem}-reply-{n}.md"
    p.write_text(f"---\nin_reply_to: {stem}.md\n---\n\n回覆 {n}\n", encoding="utf-8")
    return p


def commit_all(repo: Path, msg: str = "seed") -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", msg)


def run(repo: Path, *args: str, script: Path = SCRIPT) -> subprocess.CompletedProcess:
    return subprocess.run(
        [BASH, str(script), *args], cwd=repo, capture_output=True, text=True
    )


def status_of(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        if line.startswith("status:"):
            return line.split(":", 1)[1].strip()
    raise AssertionError(f"無 status：{path}")


def parse_commands(stdout: str) -> list[tuple[str, list[str]]]:
    """把 stdout 唯一一行拆成 [(訊息, pathspec 清單)]，並驗證指令形狀。"""
    lines = [l for l in stdout.splitlines() if l.strip()]
    assert len(lines) == 1, f"stdout 應恰一行：{stdout!r}"
    out = []
    for part in lines[0].split(" && "):
        tokens = shlex.split(part)
        assert tokens[:3] == ["git", "commit", "-m"], part
        assert tokens[4] == "--", part
        out.append((tokens[3], tokens[5:]))
    return out


def porcelain(repo: Path, *paths: str) -> str:
    return git(repo, "status", "--porcelain", "-uall", "--", *paths)


def scan(repo: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [BASH, str(SCAN_REPLIES), str(repo)], capture_output=True, text=True
    )


def assert_unchanged(repo: Path, before_status: str, files: dict[Path, str]) -> None:
    assert porcelain(repo) == before_status
    for p, content in files.items():
        assert p.read_text(encoding="utf-8") == content


# ── 停放 ────────────────────────────────────────────────────────────────


def test_park_tracked_body_with_untracked_reply(repo: Path):
    body = write_handoff(repo, "2026-12-01-甲.md")
    commit_all(repo)
    reply = write_reply(repo, "2026-12-01-甲", 1)
    # 無歸檔對象時，todo 聚合握手 marker 須原封不動留給之後的歸檔呼叫
    marker = repo / ".git" / "kunsu-todo-aggregate"
    marker.write_text("某筆.md\n", encoding="utf-8")

    r = run(repo, "--park", "2026-12-01-甲.md")
    assert r.returncode == 0, r.stderr
    assert marker.read_text(encoding="utf-8") == "某筆.md\n"

    assert body.exists()
    assert status_of(body) == "awaiting-release"
    assert "status: 內文不動" in body.read_text(encoding="utf-8")
    assert not (repo / "docs/handoffs/archive/2026-12-01-甲.md").exists()

    cmds = parse_commands(r.stdout)
    assert len(cmds) == 1
    msg, specs = cmds[0]
    assert msg.startswith("docs: 停放待上線")
    assert "2026-12-01-甲.md" in msg
    assert specs == [str(body), str(reply)]
    # 本體與回覆皆已暫存
    staged = git(repo, "diff", "--cached", "--name-only").splitlines()
    assert sorted(staged) == sorted(
        ["docs/handoffs/2026-12-01-甲.md", "docs/handoffs/replies/2026-12-01-甲-reply-1.md"]
    )


def test_park_filename_with_chinese_and_space(repo: Path):
    body = write_handoff(repo, "2026-12-02-含 空白 交接.md")
    commit_all(repo)
    reply = write_reply(repo, "2026-12-02-含 空白 交接", 1)

    r = run(repo, "--park", "2026-12-02-含 空白 交接.md")
    assert r.returncode == 0, r.stderr
    assert status_of(body) == "awaiting-release"
    (msg, specs), = parse_commands(r.stdout)
    assert specs == [str(body), str(reply)]

    subprocess.run(["bash", "-c", r.stdout.strip()], cwd=repo, check=True, capture_output=True)
    assert porcelain(repo, "docs/handoffs") == ""


# ── 混合去向 ──────────────────────────────────────────────────────────────


def test_mixed_archive_and_park_single_line_park_first(repo: Path):
    a = write_handoff(repo, "2026-12-03-歸檔對象.md")
    p = write_handoff(repo, "2026-12-03-停放對象.md")
    commit_all(repo)
    write_reply(repo, "2026-12-03-歸檔對象", 1)
    write_reply(repo, "2026-12-03-停放對象", 1)

    r = run(repo, "2026-12-03-歸檔對象.md", "--park", "2026-12-03-停放對象.md")
    assert r.returncode == 0, r.stderr

    lines = [l for l in r.stdout.splitlines() if l.strip()]
    assert len(lines) == 1
    assert lines[0].count("git commit") == 2
    cmds = parse_commands(r.stdout)
    assert cmds[0][0].startswith("docs: 停放待上線")
    assert cmds[1][0].startswith("docs: 歸檔交接")
    assert status_of(p) == "awaiting-release"
    assert status_of(repo / "docs/handoffs/archive/2026-12-03-歸檔對象.md") == "done"
    assert not a.exists()

    subprocess.run(["bash", "-c", lines[0]], cwd=repo, check=True, capture_output=True)
    assert porcelain(repo, "docs/handoffs") == ""
    subjects = git(repo, "log", "-2", "--format=%s").splitlines()
    assert subjects[0].startswith("docs: 歸檔交接")
    assert subjects[1].startswith("docs: 停放待上線")


# ── 與 scan-replies.sh 的互動 ─────────────────────────────────────────────


def test_park_then_commit_scan_two_rounds_clean(repo: Path):
    write_handoff(repo, "2026-12-04-掃描.md")
    commit_all(repo)
    for n in range(1, 6):
        write_reply(repo, "2026-12-04-掃描", n)
    # 先掃一輪建立歷史偵測基線（未 commit 的回覆屬新回覆，不是 tripwire）
    base = scan(repo)
    assert base.returncode == 0, base.stdout + base.stderr

    r = run(repo, "--park", "2026-12-04-掃描.md")
    assert r.returncode == 0, r.stderr
    subprocess.run(["bash", "-c", r.stdout.strip()], cwd=repo, check=True, capture_output=True)

    for _ in range(2):
        s = scan(repo)
        assert s.returncode == 0, s.stdout + s.stderr
        assert "TRIPWIRE" not in s.stdout
        assert "HISTORY_WARN" not in s.stdout


def test_park_uncommitted_trips_then_clears_after_commit(repo: Path):
    write_handoff(repo, "2026-12-05-未提交.md")
    commit_all(repo)
    write_reply(repo, "2026-12-05-未提交", 1)

    r = run(repo, "--park", "2026-12-05-未提交.md")
    assert r.returncode == 0, r.stderr

    s1 = scan(repo)
    assert s1.returncode == 2
    assert "TRIPWIRE:" in s1.stdout and "docs/handoffs/2026-12-05-未提交.md" in s1.stdout

    subprocess.run(["bash", "-c", r.stdout.strip()], cwd=repo, check=True, capture_output=True)
    s2 = scan(repo)
    assert s2.returncode == 0, s2.stdout + s2.stderr
    assert "TRIPWIRE" not in s2.stdout


# ── 退回 ────────────────────────────────────────────────────────────────


def test_unpark_awaiting_release_back_to_open(repo: Path):
    body = write_handoff(repo, "2026-12-06-退回.md", status="awaiting-release")
    write_reply(repo, "2026-12-06-退回", 1)
    commit_all(repo)
    # 另一份未 commit 的回覆：退回不得把它帶入
    write_reply(repo, "2026-12-06-退回", 2)

    r = run(repo, "--unpark", "2026-12-06-退回.md")
    assert r.returncode == 0, r.stderr
    assert status_of(body) == "open"
    (msg, specs), = parse_commands(r.stdout)
    assert msg.startswith("docs: 退回待確認")
    assert specs == [str(body)]
    assert git(repo, "diff", "--cached", "--name-only").splitlines() == [
        "docs/handoffs/2026-12-06-退回.md"
    ]


def test_unpark_non_awaiting_release_fails_without_changes(repo: Path):
    body = write_handoff(repo, "2026-12-07-未停放.md", status="open")
    other = write_handoff(repo, "2026-12-07-另一份.md", status="open")
    commit_all(repo)
    before = porcelain(repo)
    snap = {body: body.read_text(encoding="utf-8"), other: other.read_text(encoding="utf-8")}

    r = run(repo, "--park", "2026-12-07-另一份.md", "--unpark", "2026-12-07-未停放.md")
    assert r.returncode != 0
    assert "2026-12-07-未停放.md" in r.stderr
    assert r.stdout == ""
    assert_unchanged(repo, before, snap)


@pytest.mark.parametrize("status", ["awaiting-release", "done"])
def test_park_already_parked_or_done_fails_without_changes(repo: Path, status: str):
    body = write_handoff(repo, "2026-12-07-不可停放.md", status=status)
    commit_all(repo)
    before = porcelain(repo)
    snap = {body: body.read_text(encoding="utf-8")}

    r = run(repo, "--park", "2026-12-07-不可停放.md")
    assert r.returncode != 0
    assert "2026-12-07-不可停放.md" in r.stderr
    assert r.stdout == ""
    assert_unchanged(repo, before, snap)


def test_same_handoff_in_park_and_unpark_fails_without_changes(repo: Path):
    body = write_handoff(repo, "2026-12-08-互斥.md", status="awaiting-release")
    commit_all(repo)
    before = porcelain(repo)
    snap = {body: body.read_text(encoding="utf-8")}

    r = run(repo, "--park", "2026-12-08-互斥.md", "--unpark", "2026-12-08-互斥.md")
    assert r.returncode != 0
    assert r.stdout == ""
    assert_unchanged(repo, before, snap)


def test_park_missing_argument_fails(repo: Path):
    r = run(repo, "--park")
    assert r.returncode != 0
    assert r.stdout == ""


def test_park_skips_committed_unchanged_reply(repo: Path):
    write_handoff(repo, "2026-12-08-舊回覆.md")
    write_reply(repo, "2026-12-08-舊回覆", 1)
    commit_all(repo)
    new = write_reply(repo, "2026-12-08-舊回覆", 2)

    r = run(repo, "--park", "2026-12-08-舊回覆.md")
    assert r.returncode == 0, r.stderr
    assert new.name in r.stdout
    assert r.stdout.count("-reply-") == 1


def test_same_handoff_in_park_and_archive_fails_without_changes(repo: Path):
    body = write_handoff(repo, "2026-12-08-衝突.md")
    commit_all(repo)
    reply = write_reply(repo, "2026-12-08-衝突", 1)
    before = porcelain(repo)
    snap = {body: body.read_text(encoding="utf-8"), reply: reply.read_text(encoding="utf-8")}

    r = run(repo, "2026-12-08-衝突.md", "--park", "2026-12-08-衝突.md")
    assert r.returncode != 0
    assert "2026-12-08-衝突.md" in r.stderr
    assert r.stdout == ""
    assert_unchanged(repo, before, snap)
    assert not (repo / "docs/handoffs/archive/2026-12-08-衝突.md").exists()


# ── 歸檔待上線交接 ─────────────────────────────────────────────────────────


def test_archive_awaiting_release_handoff(repo: Path):
    body = write_handoff(repo, "2026-12-09-待上線.md", status="awaiting-release")
    reply = write_reply(repo, "2026-12-09-待上線", 1)
    commit_all(repo)

    r = run(repo, "2026-12-09-待上線.md")
    assert r.returncode == 0, r.stderr
    dst = repo / "docs/handoffs/archive/2026-12-09-待上線.md"
    rdst = repo / "docs/handoffs/archive/replies/2026-12-09-待上線-reply-1.md"
    assert status_of(dst) == "done"
    assert not body.exists()
    (msg, specs), = parse_commands(r.stdout)
    assert msg.startswith("docs: 歸檔交接")
    assert specs == [str(body), str(dst), str(reply), str(rdst)]


# ── 回歸：只傳位置參數時與改動前逐字相同 ────────────────────────────────────


def _regression_fixture(path: Path) -> Path:
    r = make_repo(path)
    write_handoff(r, "2026-12-10-回歸甲.md")
    write_handoff(r, "2026-12-10-回歸乙.md")
    write_reply(r, "2026-12-10-回歸甲", 1)
    todos = r / "docs" / "todos"
    (todos / "archive").mkdir(parents=True)
    (todos / "2026-12-10-殘項.md").write_text("---\nstatus: open\n---\n\n殘項\n", encoding="utf-8")
    commit_all(r)
    # 未 commit 的回覆與未追蹤的交接各一
    write_reply(r, "2026-12-10-回歸甲", 2)
    write_handoff(r, "2026-12-10-回歸丙.md")
    # todo 收尾的 index 形狀與聚合握手 marker（模擬 archive-todo.sh --from-handoff）
    git(r, "mv", "docs/todos/2026-12-10-殘項.md", "docs/todos/archive/2026-12-10-殘項.md")
    (r / ".git" / "kunsu-todo-aggregate").write_text("2026-12-10-殘項.md\n", encoding="utf-8")
    return r


def test_positional_only_output_matches_previous_version(tmp_path: Path):
    old_script = tmp_path / "archive-handoff.old.sh"
    old_script.write_bytes(
        subprocess.run(
            ["git", "-C", str(REPO_ROOT), "show",
             f"{BASELINE_COMMIT}:skills/handoff/scripts/archive-handoff.sh"],
            capture_output=True, check=True,
        ).stdout
    )
    old_repo = _regression_fixture(tmp_path / "old")
    new_repo = _regression_fixture(tmp_path / "new")
    args = ("2026-12-10-回歸甲.md", "回歸丙")

    ro = run(old_repo, *args, script=old_script)
    rn = run(new_repo, *args)
    assert ro.returncode == 0, ro.stderr
    assert rn.returncode == 0, rn.stderr

    def norm(s: str, root: Path) -> str:
        return s.replace(str(root), "<ROOT>")

    assert norm(rn.stdout, new_repo) == norm(ro.stdout, old_repo)
    assert norm(rn.stderr, new_repo) == norm(ro.stderr, old_repo)
    assert porcelain(new_repo) == porcelain(old_repo)
    assert not (new_repo / ".git" / "kunsu-todo-aggregate").exists()
