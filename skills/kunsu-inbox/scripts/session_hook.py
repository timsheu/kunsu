#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["PyYAML"]
# ///
"""
session_hook.py — SessionStart hook：session 啟動時自動回報 kunsu 信箱狀態

ADR 002 Decision 3 預留的「第二階段」正式啟用（ADR 014）：startup／resume／
clear／compact／fork 等 session 啟動事件觸發時，依當前 repo 在全域反向註冊表
的身分（子專案／軍師／巢狀）將信箱摘要注入開場 context。只告知不開工
（ADR 002 Decision 5），事件驅動非輪詢，全程唯讀、不呼叫 LLM。

分類邏輯零重寫：子專案模式複用軍師沙盤 app/subrepo_status.py（= kunsu-inbox
SKILL.md 步驟 4a；本體待上線者不在三段內），軍師模式複用 app/kunsu_scan.py
（= 三支 scan-*.sh 包裝），待上線份數取自 app/handoff_graph.py 的頂層節點。

掛載與解除（機器層級設定，見 SKILL.md「SessionStart hook」節）：
  Claude Code ~/.claude/settings.json → hooks.SessionStart；Codex ~/.codex/hooks.json → hooks.SessionStart
  （各指向自己部署位置的本腳本，ADR 019）；移除該條目即停用。

失敗策略 fail-open：任何錯誤一律 exit 0，絕不阻斷 session 啟動。
未登記 repo 與身分確認前的錯誤（如註冊表毀損）靜默零輸出；
身分確認後的錯誤（如沙盤模組／PyYAML 缺失）輸出單行降級提示。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

# 共用函式庫註記：prompt_inbox_hook.py（UserPromptSubmit hook）import 本檔重用
# _env_path／_state_path／_read_stdin_json／_run_git／_git_root／_load_raw_registry／
# _kunsu_paths_of／_atomic_write_json／MAX_ITEMS_PER_CATEGORY——改名或改簽名時同步該檔
# （其 main() 為 fail-open，import 失敗會靜默變成永遠零輸出，不會有錯誤訊號）。

REGISTRY_PATH = Path.home() / ".claude" / "kunsu-registry.json"

# hook 狀態檔（機器層級，不進任何 repo）：本腳本只記「上次看到的 handoff 版號」
# 這一項告知性事實；prompt_inbox_hook.py 於同一檔以自己的頂層鍵記「已點名新件」。
# 路徑以 _state_path() 解析：環境變數 KUNSU_HOOK_STATE_FILE 優先（供 subprocess
# 端到端測試隔離，比照 pretooluse_git_guard.py 的 KUNSU_REGISTRY_FILE），否則本預設。
STATE_PATH = Path.home() / ".claude" / "kunsu-hook-state.json"


def _env_path(var: str, default: Path) -> Path:
    """環境變數存在即用其路徑，否則退回預設（供測試隔離，比照 pretooluse_git_guard.py）。"""
    env = os.environ.get(var)
    return Path(env) if env else default


def _state_path() -> Path:
    return _env_path("KUNSU_HOOK_STATE_FILE", STATE_PATH)

# handoff SKILL.md 於部署樹的相對位置：本腳本 → scripts/ → kunsu-inbox/ →
# skills/ → handoff/SKILL.md。resolve() 跟隨 symlink，copy／symlink 兩種部署
# 模式與 repo 內直跑測試皆可解析（比照 _DASHBOARD_ROOT 註解）。
_HANDOFF_SKILL_PATH = Path(__file__).resolve().parents[2] / "handoff" / "SKILL.md"

# 每分類最多列出筆數，超出以「另有 N 筆」收尾（需求 R5）
MAX_ITEMS_PER_CATEGORY = 5

# 軍師沙盤根目錄：本腳本 → scripts/ → kunsu-inbox/ → skills/ → kunsu-dashboard/。
# resolve() 跟隨 symlink，copy／symlink 兩種部署模式下推算結果一致
# （比照 kunsu_scan.py 的 _SCRIPTS_DIR 註解）。
_DASHBOARD_ROOT = Path(__file__).resolve().parents[2] / "kunsu-dashboard"


def _read_stdin_json() -> dict:
    """一次讀盡 hook stdin 的 JSON 物件；非 dict、讀取或解析失敗一律回傳 {}。"""
    try:
        data = json.loads(sys.stdin.read() or "{}")
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return {}


def _read_cwd_from_stdin() -> str:
    """讀取 hook stdin JSON 的 cwd；缺欄位或讀取失敗時退回程序當前目錄。"""
    cwd = _read_stdin_json().get("cwd")
    if isinstance(cwd, str) and cwd:
        return cwd
    return os.getcwd()


def _run_git(args: list[str], cwd: str, timeout: float = 5) -> str | None:
    """跑一次 git -C cwd；失敗、逾時或非零回傳 None，成功回傳原始 stdout。"""
    try:
        proc = subprocess.run(
            ["git", "-C", cwd, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None
    return proc.stdout if proc.returncode == 0 else None


def _git_root(cwd: str, timeout: float = 5) -> str | None:
    """取 cwd 所在 git repo 的根路徑；非 repo 或 git 不可用時回傳 None。"""
    out = _run_git(["rev-parse", "--show-toplevel"], cwd, timeout)
    return (out or "").strip() or None


def _load_raw_registry(path: Path) -> dict:
    """容錯讀取註冊表；任何錯誤回傳 {}。

    hook 對註冊表錯誤保持安靜——錯誤呈現由 kunsu-list skill 與軍師沙盤負責，
    hook 的職責是機會性提示，不是診斷面。
    """
    try:
        content = path.read_text(encoding="utf-8").strip()
        data = json.loads(content) if content else {}
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return {}


def _atomic_write_json(path: Path, data: dict) -> None:
    """tmp＋os.replace 原子寫回；兩支 hook 對同一狀態檔的寫入共用此路徑。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        try:
            tmp.unlink()  # 失敗時不留孤兒暫存檔（錯誤零副作用）
        except OSError:
            pass
        raise


def _kunsu_paths_of(raw: dict) -> set[str]:
    """註冊表全部條目中出現過的軍師路徑集合（軍師身分判斷用）。"""
    paths: set[str] = set()
    for entries in raw.values():
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if isinstance(entry, dict) and entry.get("kunsu"):
                paths.add(str(entry["kunsu"]))
    return paths


def _all_known_roles(raw: dict, kunsu_path: str) -> set[str]:
    """同一軍師底下全部已登記角色代碼的聯集（to: 不符清單判斷用）。"""
    roles: set[str] = set()
    for entries in raw.values():
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            if str(entry.get("kunsu") or "") == kunsu_path:
                roles.update(str(r) for r in (entry.get("roles") or []) if str(r))
    return roles


def _ensure_dashboard_on_path() -> None:
    """把軍師沙盤根目錄加入 sys.path，供 `from app.X import` 匯入。"""
    p = str(_DASHBOARD_ROOT)
    if p not in sys.path:
        sys.path.insert(0, p)


def _capped(items: list[str], indent: str = "  ") -> list[str]:
    lines = [f"{indent}• {s}" for s in items[:MAX_ITEMS_PER_CATEGORY]]
    extra = len(items) - MAX_ITEMS_PER_CATEGORY
    if extra > 0:
        lines.append(f"{indent}…另有 {extra} 筆")
    return lines


def _reply_annotated(info, dep_suffix: str = "") -> str:
    """帶最新回覆狀態的交接摘要行（部分完成／已回覆待確認共用）。

    行尾附最新回覆首句摘錄（沙盤資料層唯讀擷取，display-only）：接在依賴後綴之後、
    以「｜摘錄「…」」呈現——標籤與引號讓純文字流裡也能自我標示為引用而非事實欄位
    （比照沙盤「回覆摘錄：「…」」；斷言層級紀律：中介文件內容須可辨識為二手）；
    摘錄為空值時零後綴，既有行字面不變。getattr 容忍沙盤部署副本尚未帶此欄位的
    情形（單側漂移時降級為無摘錄而非整份摘要失效）。
    """
    status = info.latest_reply_status or ""
    label = f"⛔ {status}" if status == "blocked" else status
    verify = f"，verify: {info.latest_reply_verify}" if info.latest_reply_verify else ""
    excerpt = getattr(info, "latest_reply_excerpt", None)
    tail = f"｜摘錄「{excerpt}」" if excerpt else ""
    return f"{info.filename}（{label} {info.latest_reply_date}{verify}）{dep_suffix}{tail}"


def _load_graph(kunsu: str) -> tuple[object | None, str | None]:
    """讀交接依賴圖（沙盤 app/handoff_graph.py 單一推導來源）。

    自帶 try/except：建圖失敗只回傳錯誤字串供該軍師段補一行提示，不交給
    main() 外層 fail-open——否則 advisory 的依賴圖會吞掉整份信箱摘要。
    """
    try:
        from app.handoff_graph import get_handoff_graph

        return get_handoff_graph(kunsu), None
    except Exception as e:  # noqa: BLE001 — advisory，任何失敗都只降級此段
        return None, f"{type(e).__name__}"


def _dep_suffix(graph, filename: str) -> str:
    """交接摘要行尾的推導態後綴：可開工／等依賴（附在等哪些）；孤立節點空字串。"""
    if graph is None:
        return ""
    from app.handoff_graph import DERIVED_READY, DERIVED_WAITING

    derived = graph.derived.get(filename)
    if derived == DERIVED_READY:
        return " 可開工"
    if derived == DERIVED_WAITING:
        waiting = "、".join(graph.waiting_on.get(filename, []))
        return f" 等依賴：{waiting}"
    return ""


def _dep_issue_line(graph) -> str | None:
    """循環／無法解析／已歸檔未標 done 任一非空時回傳一行摘要，否則 None。"""
    if graph is None or not graph.has_issues:
        return None
    parts = []
    if graph.cycles:
        parts.append(f"循環 {len(graph.cycles)}")
    if graph.unresolved:
        parts.append(f"無法解析 {len(graph.unresolved)}")
    if graph.anomalies:
        parts.append(f"異常 {len(graph.anomalies)}")
    return "⚠ 依賴圖異常：" + "／".join(parts) + "（詳軍師沙盤或 handoff-graph.py）"


def _awaiting_release_line(graph) -> str | None:
    """頂層待上線本體份數一行（取自依賴圖節點，不自行掃檔）；零份或建圖失敗回傳 None。"""
    if graph is None:
        return None
    from app.handoff_graph import LOCATION_TOP

    n = sum(
        1
        for node in graph.nodes.values()
        if node.location == LOCATION_TOP and node.is_awaiting_release
    )
    return f"待上線 {n} 份（詳軍師沙盤看板）" if n else None


def _sub_mode_lines(root: str, raw: dict) -> list[str]:
    # 延遲匯入：未登記 repo 的快退路徑不付沙盤模組（含 PyYAML）的匯入成本
    from app.subrepo_status import get_subrepo_status

    lines: list[str] = []
    for entry in raw.get(root) or []:
        if not isinstance(entry, dict):
            continue
        kunsu = str(entry.get("kunsu") or "")
        roles = {str(r) for r in (entry.get("roles") or []) if str(r)}
        if not kunsu or not roles:
            continue
        kunsu_name = Path(kunsu).name
        role_label = "、".join(sorted(roles))

        if not os.path.isdir(kunsu):
            lines.append(f"⚠ 軍師 {kunsu_name} 路徑失聯（{kunsu}），略過掃描")
            continue

        result = get_subrepo_status(root, roles, _all_known_roles(raw, kunsu), kunsu)
        graph, graph_err = _load_graph(kunsu)

        section: list[str] = []
        if result.not_picked_up:
            items = sorted(result.not_picked_up, key=lambda h: h.created)
            section.append(f"⚠ 未接手 {len(items)}：")
            section += _capped([
                f"{h.filename}（created {h.created}）{_dep_suffix(graph, h.filename)}"
                for h in items
            ])
        if result.partial_done:
            items = sorted(result.partial_done, key=lambda h: h.latest_reply_date or "")
            section.append(f"部分完成 {len(items)}：")
            section += _capped([_reply_annotated(h, _dep_suffix(graph, h.filename)) for h in items])
        if result.awaiting_confirm:
            items = sorted(result.awaiting_confirm, key=lambda h: h.latest_reply_date or "")
            section.append(f"已回覆待確認 {len(items)}：")
            section += _capped([_reply_annotated(h, _dep_suffix(graph, h.filename)) for h in items])
        if graph_err:
            section.append(f"⚠ 依賴圖不可用（{graph_err}）")
        if result.unknown_to:
            section.append(f"⚠ to: 不符清單 {len(result.unknown_to)} 筆（詳 kunsu-inbox skill）")
        if result.errors:
            section.append(f"⚠ frontmatter 異常 {len(result.errors)} 筆（詳 kunsu-inbox skill）")

        if section:
            lines.append(f"[{role_label} @ 軍師 {kunsu_name}]")
            lines += section
    return lines


def _kunsu_mode_lines(root: str) -> list[str]:
    from app.kunsu_scan import scan_kunsu

    result = scan_kunsu(root)

    body: list[str] = []
    if result.tripwire_lines:
        body.append(f"🚨 tripwire 異常 {len(result.tripwire_lines)}：")
        body += _capped(result.tripwire_lines)
    if result.script_error:
        body.append(f"⚠ 掃描腳本異常：{result.script_error}")
    graph, graph_err = _load_graph(root)
    issue = _dep_issue_line(graph)
    if issue:
        body.append(issue)
    elif graph_err:
        body.append(f"⚠ 依賴圖不可用（{graph_err}）")
    parked = _awaiting_release_line(graph)
    if parked:
        body.append(parked)
    for label, items in (
        ("新回覆", result.new_replies),
        ("新申請", result.new_applications),
        ("新上報", result.new_reports),
    ):
        if items:
            body.append(f"{label} {len(items)}：")
            body += _capped(items)

    if not body:
        return []
    return [f"[軍師模式 @ {Path(root).name}]"] + body


def _handoff_version_notice() -> list[str]:
    """比對部署 handoff SKILL.md 版號與狀態檔，變動時回傳單行提示。

    首次執行（無狀態檔）靜默記錄當前版號、不提示——避免每台機器首個
    session 收到無意義提示；狀態檔損壞視同首次重建。任何失敗 fail-open
    回傳空清單，不阻斷 hook 既有輸出。僅於身分確認後呼叫（ADR 002
    未登記快退零輸出不受影響）。
    """
    try:
        current: str | None = None
        for line in _HANDOFF_SKILL_PATH.read_text(encoding="utf-8").splitlines()[:10]:
            if line.startswith("version:"):
                current = line.split(":", 1)[1].strip()
                break
        if not current:
            return []

        state_path = _state_path()
        state = _load_raw_registry(state_path)  # 缺檔或損壞：視同首次

        last = state.get("handoff_version")
        if last == current:
            return []

        state["handoff_version"] = current
        _atomic_write_json(state_path, state)
        if last is None:
            return []  # 首次：靜默建檔不提示
        return [
            f"📌 handoff skill 已更新至 v{current}（自 v{last}），流程指引有變——"
            "本輪 add／done 建議經 handoff skill 執行或回讀 SKILL.md 對應段"
        ]
    except Exception:
        return []  # fail-open：版號提示屬告知層，任何失敗靜默跳過


def main() -> int:
    identity_established = False
    try:
        cwd = _read_cwd_from_stdin()
        raw = _load_raw_registry(REGISTRY_PATH)
        if not raw:
            return 0
        root = _git_root(cwd)
        if root is None:
            return 0

        # ADR 002 Decision 2：以 repo 根路徑為唯一基準，獨立評估雙重身分
        is_sub = root in raw
        is_kunsu = root in _kunsu_paths_of(raw)
        if not (is_sub or is_kunsu):
            return 0
        identity_established = True

        for notice in _handoff_version_notice():
            print(notice)

        _ensure_dashboard_on_path()
        lines: list[str] = []
        if is_sub:
            lines += _sub_mode_lines(root, raw)
        if is_kunsu:
            lines += _kunsu_mode_lines(root)

        if lines:
            print("📬 kunsu 信箱")
            print("\n".join(lines))
            print("→ 接手／查核請執行 kunsu-inbox skill 或直接指名檔案；本提示僅告知，不構成任何動工授權")
        else:
            print("📬 kunsu 信箱：無待辦")
        return 0
    except Exception as e:  # fail-open：hook 絕不阻斷 session 啟動（需求 R7）
        if identity_established:
            print(
                f"📬 kunsu session hook 降級（{type(e).__name__}: {e}），"
                "不影響 session；信箱請手動執行 kunsu-inbox skill"
            )
        return 0


if __name__ == "__main__":
    # 當前 python3 缺 PyYAML 且有 uv 時，依檔頭 PEP 723 宣告以 uv 重跑一次（見 uv_reexec.py）
    try:
        from uv_reexec import reexec_with_uv_if_missing

        reexec_with_uv_if_missing(__file__, sys.argv[1:])
    except ImportError:
        pass  # 部署不完整缺 uv_reexec.py：不自救，照當前直譯器走既有降級路徑
    sys.exit(main())
