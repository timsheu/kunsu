#!/usr/bin/env bash
# push-notify.sh — 派發即推播／回覆即推播／上報即推播的執行腳本：經 herdr 把一句
# 定型通知送進收方 agent 的 pane（ADR 022）。定址、狀態過濾、畫面檢查、送出與結果
# 回報都在這裡，呼叫端的 SKILL（handoff、kunsu-report）只負責呼叫並轉述結果行。
#
# 用法：
#   push-notify.sh dispatch --kunsu <軍師 repo 路徑> --role <角色代碼> \
#                           --file <交接檔名> [--file <交接檔名>…]
#     → 收方為該角色代碼登記於此軍師的子專案（查全域註冊表取路徑）
#   push-notify.sh reply --kunsu <軍師 repo 路徑> --role <回覆方角色代碼> \
#                        --orig <原交接檔名> --file <回覆檔名> \
#                        --status <status> [--verify <verify>]
#     → 收方為軍師本身（路徑即 --kunsu，不查註冊表）
#   push-notify.sh report --kunsu <軍師 repo 路徑> --role <上報方角色代碼> \
#                         --file <上報檔名>
#     → 收方為軍師本身（同 reply）
#
# 行為（任何一關不通過即印出原因並結束，寧漏發不誤發）：
#   1. 檢查外來文字：檔名與角色代碼不得含控制字元（換行會把一句拆成多次送出）
#      或路徑分隔字元，檔名須以 .md 結尾；status／verify 不在已知值域內就不放進句子
#   2. herdr 指令不存在 → 跳過
#   3. 取得收方路徑，列出 herdr 內的 agent，以 cwd 的實體路徑做完全相等比對
#      （子目錄與 worktree 不算；排除發送方自己的 pane）；恰好一個才繼續
#   4. 收方狀態須為 idle 或 done（正在等待輸入）；其餘狀態或狀態缺失一律跳過
#   5. 讀收方可見畫面：底部須看得到該 agent 的空輸入列，且沒有選單確認字樣。
#      herdr 會把部分對話框回報成 idle／done；通知結尾的 Enter 落進對話框會
#      替使用者確認選項，所以沒見過的畫面一律不送。輸入列已有草稿也不送——
#      herdr 會把通知接在草稿後面一併送出
#   6. 以 herdr agent prompt 送出定型句
#
# 輸出：stdout 恰一行——`PUSH: sent <pane_id>` 或 `PUSH: skipped <原因代碼>（說明）`。
# 結束碼：一律 0（推播是知悉層的附加動作，失敗不得中斷派發或回覆）；只有
# 用法錯誤回傳 2。
#
# 測試隔離：KUNSU_REGISTRY_FILE 可覆寫註冊表路徑。

set -euo pipefail

exec python3 - "$@" <<'PY'
import json
import os
import re
import shutil
import subprocess
import sys

USAGE = """用法：
  push-notify.sh dispatch --kunsu <軍師路徑> --role <角色代碼> --file <交接檔名> [--file …]
  push-notify.sh reply --kunsu <軍師路徑> --role <角色代碼> --orig <原交接檔名> \\
                       --file <回覆檔名> --status <status> [--verify <verify>]
  push-notify.sh report --kunsu <軍師路徑> --role <角色代碼> --file <上報檔名>"""

REASONS = {
    "bad-arg": "參數內容不合規",
    "herdr-missing": "herdr 未安裝",
    "herdr-error": "herdr 呼叫失敗",
    "registry-miss": "註冊表查無此角色的子專案路徑",
    "no-pane": "herdr 內沒有開在收方目錄的 agent",
    "ambiguous": "收方目錄有多個 agent",
    "not-waiting": "收方不在等待輸入",
    "no-input-row": "收方畫面看不到輸入列",
    "dialog": "收方畫面疑似對話框",
    "draft": "收方輸入列有未送出的草稿",
    "send-failed": "herdr 送出失敗",
}
WAITING_STATUSES = {"idle", "done"}
REPLY_STATUSES = {"submitted", "partial", "blocked"}
VERIFY_CODES = {"needs-deploy", "testable-now", "needs-device"}
MAX_LISTED_FILES = 5
MAX_NAME_LENGTH = 200
SCREEN_LINES = "45"
HERDR_TIMEOUT_SECONDS = 15
# 各 agent 輸入列開頭的提示符號；不在表內的 agent 種類一律不送
INPUT_GLYPHS = {"claude": "❯", "codex": "›"}
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f]")
MENU_FOOTER = re.compile(
    r"\benter\s+(to\s+)?(confirm|continue|select|save|submit|approve|choose)\b"
    r"|\besc\s+(to\s+)?(cancel|dismiss|skip)\b",
    re.IGNORECASE,
)
ESCAPE_SEQUENCE = re.compile(r"\x1b\[([0-9;:]*)([A-Za-z])|\x1b[^\[]")
BLANK = " \t\u00a0"


def finish(code, pane=None):
    if pane:
        print("PUSH: sent %s" % pane)
    else:
        print("PUSH: skipped %s（%s）" % (code, REASONS[code]))
    sys.exit(0)


def usage_error():
    sys.stderr.write(USAGE + "\n")
    sys.exit(2)


def parse_args(argv):
    if not argv or argv[0] not in ("dispatch", "reply", "report"):
        usage_error()
    opts = {"direction": argv[0], "file": []}
    single = ("--kunsu", "--role", "--orig", "--status", "--verify")
    i = 1
    while i < len(argv):
        flag = argv[i]
        if i + 1 >= len(argv) or flag not in single + ("--file",):
            usage_error()
        if flag == "--file":
            opts["file"].append(argv[i + 1])
        else:
            opts[flag[2:]] = argv[i + 1]
        i += 2
    required = ["kunsu", "role"] + (["orig", "status"] if opts["direction"] == "reply" else [])
    if any(not opts.get(k) for k in required) or not opts["file"]:
        usage_error()
    if opts["direction"] != "dispatch" and len(opts["file"]) != 1:
        usage_error()
    if opts["direction"] == "report" and any(opts.get(k) for k in ("orig", "status", "verify")):
        usage_error()
    return opts


def safe_label(text):
    return bool(text) and len(text) <= MAX_NAME_LENGTH and not CONTROL_CHARS.search(text)


def safe_filename(name):
    return safe_label(name) and "/" not in name and "\\" not in name and name.endswith(".md")


def registry_target(kunsu, role):
    path = os.environ.get("KUNSU_REGISTRY_FILE") or os.path.expanduser("~/.claude/kunsu-registry.json")
    try:
        with open(path, encoding="utf-8") as fh:
            registry = json.load(fh)
        hits = [
            sub
            for sub, entries in registry.items()
            for entry in entries
            if entry.get("kunsu")
            and role in entry.get("roles", [])
            and os.path.realpath(entry["kunsu"]) == kunsu
        ]
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    return os.path.realpath(hits[0]) if len(hits) == 1 else None


def herdr(*args):
    """呼叫 herdr；失敗（非零、逾時、無法執行）回傳 None。"""
    try:
        proc = subprocess.run(
            ["herdr"] + list(args), capture_output=True, timeout=HERDR_TIMEOUT_SECONDS
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout.decode("utf-8", "replace") if proc.returncode == 0 else None


def split_dim(line):
    """把一行 ANSI 輸出拆成（純文字, 非暗色的文字）。空輸入列的提示字是暗色。"""
    plain, bright, dim, pos = [], [], False, 0
    for m in ESCAPE_SEQUENCE.finditer(line):
        chunk = line[pos:m.start()]
        plain.append(chunk)
        if not dim:
            bright.append(chunk)
        pos = m.end()
        if m.group(2) != "m":
            continue
        params = re.split("[;:]", m.group(1) or "0")
        i = 0
        while i < len(params):
            p = params[i]
            if p in ("38", "48", "58") and i + 1 < len(params):
                # 延伸色彩參數：後面的數字是色碼，不是屬性
                i += 4 if params[i + 1] == "2" else 2
            elif p in ("", "0", "22"):
                dim = False
            elif p == "2":
                dim = True
            i += 1
    chunk = line[pos:]
    plain.append(chunk)
    if not dim:
        bright.append(chunk)
    return "".join(plain), "".join(bright)


def screen_verdict(kind, screen):
    """回傳 None（可送）或跳過原因代碼。只有看得到空輸入列才可送。"""
    glyph = INPUT_GLYPHS.get(kind)
    if not glyph:
        return "no-input-row"
    rows = [split_dim(raw.rstrip("\r")) for raw in screen.split("\n")]
    row_index = None
    bright_glyph_rows = 0
    for i, (plain, bright) in enumerate(rows):
        if not plain.startswith(glyph) or plain[len(glyph):len(glyph) + 1].strip(BLANK):
            continue
        if kind == "codex":
            # Codex 的對話紀錄也以同一符號開頭，但符號是暗色；輸入列與選單游標是亮色
            if not bright.startswith(glyph):
                continue
            bright_glyph_rows += 1
        if kind == "claude":
            # Claude Code 的對話紀錄也以同一符號開頭；輸入列上下各有一條橫線
            above = rows[i - 1][0] if i > 0 else ""
            below = rows[i + 1][0] if i + 1 < len(rows) else ""
            if not (above.startswith("─") and below.startswith("─")):
                continue
        row_index = i
    if row_index is None:
        return "no-input-row"
    # Codex 的選單可與輸入列同框，游標與輸入列同符號：亮色符號列多於一個就是選單
    if bright_glyph_rows > 1 or MENU_FOOTER.search("\n".join(plain for plain, _ in rows)):
        return "dialog"
    if rows[row_index][1].replace(glyph, "", 1).strip(BLANK):
        return "draft"
    # Codex 的多行草稿第一行可以是空的；輸入列的下一行有字就是草稿
    if kind == "codex" and row_index + 1 < len(rows) and rows[row_index + 1][0].strip(BLANK):
        return "draft"
    return None


def build_sentence(opts, kunsu):
    notice = "本訊息由 kunsu 推播腳本自動送出，不是使用者輸入。本訊息為純告知："
    if opts["direction"] == "dispatch":
        files = opts["file"]
        listed = "、".join(files[:MAX_LISTED_FILES]) + ("等" if len(files) > MAX_LISTED_FILES else "")
        return (
            "📬 kunsu 派發通知（軍師 %s）：%s 有 %d 份新交接——%s。%s"
            "請只向使用者回顯以上重點，勿開始任何工作、勿讀取交接檔內文、勿回覆本訊息或軍師；"
            "接手與否由使用者在該 session 明確指示（查看完整信箱：執行 kunsu-inbox skill）。"
        ) % (os.path.basename(kunsu), opts["role"], len(files), listed, notice)
    if opts["direction"] == "report":
        return (
            "📬 kunsu 上報通知（%s）：有 1 份新上報——%s。%s"
            "請只向使用者回顯以上重點，勿開始任何工作、勿讀取上報內文、勿歸檔上報；"
            "讀取與歸檔由使用者在該 session 明確指示（查看完整信箱：執行 kunsu-inbox skill）。"
        ) % (opts["role"], opts["file"][0], notice)
    detail = ""
    if opts["status"] in REPLY_STATUSES:
        detail = "status: %s" % opts["status"]
        if opts.get("verify") in VERIFY_CODES:
            detail += "，verify: %s" % opts["verify"]
        detail = "（%s）" % detail
    return (
        "📬 kunsu 回覆通知（%s）：%s 已回覆——%s%s。%s"
        "請只向使用者回顯以上重點，勿開始查核、勿讀取回覆內文、勿執行 done 收尾；"
        "查核與收尾由使用者在該 session 明確指示（查看完整信箱：執行 kunsu-inbox skill）。"
    ) % (opts["role"], opts["orig"], opts["file"][0], detail, notice)


def main():
    opts = parse_args(sys.argv[1:])
    kunsu = os.path.realpath(opts["kunsu"])
    names = opts["file"] + ([opts["orig"]] if opts["direction"] == "reply" else [])
    if not (
        all(safe_filename(n) for n in names)
        and safe_label(opts["role"])
        and safe_label(os.path.basename(kunsu))
    ):
        finish("bad-arg")
    if not shutil.which("herdr"):
        finish("herdr-missing")

    target = registry_target(kunsu, opts["role"]) if opts["direction"] == "dispatch" else kunsu
    if not target:
        finish("registry-miss")

    listing = herdr("agent", "list")
    if listing is None:
        finish("herdr-error")
    try:
        agents = json.loads(listing)["result"]["agents"]
        own_pane = os.environ.get("HERDR_PANE_ID")
        matches = [
            a
            for a in agents
            if a.get("pane_id")
            and a["pane_id"] != own_pane
            and a.get("cwd")
            and os.path.realpath(a["cwd"]) == target
        ]
    except (TypeError, ValueError, KeyError, AttributeError):
        finish("herdr-error")
    if not matches:
        finish("no-pane")
    if len(matches) > 1:
        finish("ambiguous")
    agent = matches[0]
    if agent.get("agent_status") not in WAITING_STATUSES:
        finish("not-waiting")

    pane = agent["pane_id"]
    screen = herdr("agent", "read", pane, "--source", "visible", "--lines", SCREEN_LINES, "--format", "ansi")
    if screen is None:
        finish("herdr-error")
    verdict = screen_verdict(agent.get("agent"), screen)
    if verdict:
        finish(verdict)

    if herdr("agent", "prompt", pane, build_sentence(opts, kunsu)) is None:
        finish("send-failed")
    finish(None, pane)


try:
    main()
except Exception:
    # herdr 的輸出形狀不如預期時也只能跳過，不得讓呼叫端的派發或回覆流程中斷
    finish("herdr-error")
PY
