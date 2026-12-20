---
name: kunsu-apply
version: 0.2.2
description: |
  在子專案 session 向軍師（規劃協調中心）投遞「申請加入」：自動偵測子專案路徑、
  顯示名稱與技術棧，從全域反向註冊表 ~/.claude/kunsu-registry.json 撈出軍師清單
  供點選，使用者只需填角色代碼、角色說明與環境限制，寫成申請檔投遞至目標軍師的
  docs/applications/ 申請信箱。審核與正式登記由軍師端的 add-project 執行。
  Use when asked to「申請加入軍師」「投遞申請」「加入軍師」「向軍師申請」
  「把這個專案申請加入軍師」「kunsu apply」「apply to kunsu」.
allowed-tools:
  - Bash
  - Read
  - Glob
  - Grep
  - AskUserQuestion
---

# kunsu-apply — 向軍師投遞申請加入

在子專案 session 一鍵投遞「申請加入軍師」：能自動偵測就不問、能點選就不打字，
使用者只需手填角色代碼、角色說明與環境限制。

---

## Agent 對應表

本 skill 以能力名描述步驟；各 agent 的實際工具與慣例對應如下（七份 SKILL.md 共用同一張表，由 `scripts/consistency-check.sh` 比對逐字一致；新增 agent 只改此表，不改內文）。

| 能力 | Claude Code | Codex |
|------|-------------|-------|
| 阻塞式確認（流程中需使用者當下裁決的提問） | AskUserQuestion 工具 | 預設無阻塞式工具（`request_user_input` 僅 plan mode；開啟 `[features] default_mode_request_user_input` 後可用即用）：印出定型指令與訊息並結束回合，下一回合收到使用者明確同意文字才執行 |
| 跨 session 推播（向另一個長駐 session 發一次性通知） | 經 herdr 送出（handoff skill 的 `scripts/push-notify.sh`）；未安裝 herdr 時整步跳過，由 SessionStart hook 兜底 | 同 Claude Code；sandbox 不允許呼叫 herdr 時整步跳過，由 SessionStart hook 兜底 |
| skill 目錄（本 skill 部署後所在目錄，用於定位 scripts/ 與 assets/） | `$CLAUDE_SKILL_DIR`（harness 注入；未定義時以本 SKILL.md 所在目錄推算），部署於 `~/.claude/skills/<name>/` | 無注入變數：以本 SKILL.md 所在目錄推算，部署於 `~/.agents/skills/<name>/` |
| skill 呼叫形（使用者或指引點名某個 skill） | `/<name>` 斜線指令 | `$<name>` 顯式呼叫，或依 description 自動選用（斜線只保留給內建指令） |
| hook 設定檔（機器層級，不進 repo） | `~/.claude/settings.json` 的 `hooks` | `~/.codex/hooks.json`（或 config.toml `[hooks]`）；改動後須於 TUI 重新信任 |
| 子 agent（副官：派出新鮮 context 分擔查證與提取） | Agent 工具（subagent） | `spawn_agent`（custom agents 於 `~/.codex/agents/*.toml`） |

未列於本表的 agent 一律採 Codex 欄行為：文字回合確認、不逕行執行；跨 session 推播無法呼叫 herdr 時整步跳過。

## 授權邊界

**限制：**

1. **只投遞不登記** — 本 skill 絕不寫入全域註冊表、絕不修改軍師的 CLAUDE.md 或任何既有檔案。正式登記只在軍師端 `add-project` 核准當下發生（單點登記）。
2. **寫入僅限一個新檔案** — 本次執行對軍師 repo 的寫入僅限「在 `docs/applications/` 頂層新增一個申請檔」，此為軍師申請信箱協議的例外授權範圍。不寫入 `archive/`、不覆寫任何既有申請（含本子專案先前投遞的版本）。
3. **對子專案自身 repo 零寫入** — 自動偵測（路徑、名稱、技術棧）僅以唯讀工具進行。

> 軍師本身也可以作為子專案執行本 skill 向另一個軍師申請加入（巢狀拓撲），流程無任何特殊分支。

---

## 執行步驟

### 步驟 1：自動偵測子專案資訊

```bash
git rev-parse --show-toplevel
```

- 結果記為 `SUB_ROOT`（絕對路徑）；非 git repo 則報錯停止。
- **顯示名稱預設值** = `SUB_ROOT` 的目錄名（basename）。
- **技術棧摘要**：以 `Read` 讀取 `SUB_ROOT/CLAUDE.md`，從「技術棧」或「技術選型」小節摘出關鍵詞（語言、框架）；無 CLAUDE.md 或無該小節 → 記為「待補充」，流程不中斷。

### 步驟 2：選擇目標軍師

嘗試以 `Read ~/.claude/kunsu-registry.json` 讀取註冊表，掃描所有條目的 `kunsu` 欄位取聯集（去重）得到軍師清單。

- **正常（清單非空）**：以阻塞式確認（見 Agent 對應表）列出軍師路徑供點選（軍師數量超過選項上限時，依 registry 出現順序列前幾個，其餘由使用者以自由輸入提供路徑）。
- **降級路徑（三種情境同一處理）**：registry 不存在、JSON 格式損壞、或清單為空 → 以阻塞式確認直接詢問目標軍師的絕對路徑。本 skill 不因 registry 缺失而終止——申請者本來就可能是尚未登記的 repo。使用者也可在正常路徑以自由輸入手動提供不在清單中的軍師路徑。

> 注意：`SUB_ROOT` **不需要**已存在於 registry——首次加入的子專案正是尚未登記的狀態。

### 步驟 3：申請信箱守門

```bash
test -d "<KUNSU_ROOT>/docs/applications" && echo "ok" || echo "missing"
```

- **missing** → 報錯終止，不寫入任何檔案：
  > 目標軍師 `<KUNSU_ROOT>` 尚無申請信箱（`docs/applications/` 不存在）。請先於該軍師目錄的 session 執行 kunsu-init skill 的 add-project 子指令，依提示完成遷移（補建申請信箱與協議文字），再重新投遞。
- **ok** → 繼續步驟 4。

### 步驟 4：重複投遞預檢

以 `Glob "<KUNSU_ROOT>/docs/applications/*.md"` 取頂層申請檔（不含 `archive/`），先以 `Grep` 篩 `path: <SUB_ROOT>` 縮小範圍，再 `Read` 命中者確認 `status: pending`（積壓多份時避免逐檔全讀）。

- **無待審申請** → 繼續步驟 5。
- **已有待審申請** → 以阻塞式確認（見 Agent 對應表）告知並詢問：
  - **另投新版**：繼續步驟 5，產生新申請檔（絕不覆寫舊檔——子端無權修改既有檔案；軍師端 `add-project` 審核時會依「同路徑取最新」審最新一份，舊版經軍師確認後才歸檔——確認制、不自動）。
  - **取消**：終止，不寫入任何檔案。

### 步驟 5：訪談（僅剩人工欄位）

以單次阻塞式確認（見 Agent 對應表）收集：

1. **顯示名稱**：預設值為步驟 1 的目錄名，可修改。
2. **提議角色代碼**：短、kebab-case，即交接文件 `to:` 的比對鍵；此為**提議值**，軍師核准時可修改後定案（代碼定案權在軍師）。宜 ≤ 20 字、不含軍師名前綴。
3. **角色說明（選填）**：一行職責描述，display-only；留空為「無」。軍師核准時寫入其 CLAUDE.md 說明欄。
4. **環境限制（選填）**：特殊限制或已知約束，只填上限與理由（例：「PHP 8.2 語法上限」）；執行中的精確版本（修補版號、映像 tag，例：8.2.36）不寫在這裡，歸環境版本正本（由軍師維護）；留空即「無」。
5. **能否自我驗證**：`y` = 可在該 repo 執行測試驗收；`n` = 需人工或跨 repo。

**提議代碼撞名早期檢查（最佳努力、非權威）**：讀 registry 中目標軍師（`entry.kunsu == <KUNSU_ROOT>`）已登記的代碼集合，若提議代碼命中則提示並列出既有代碼、建議改碼。此檢查看不到在途待審申請，僅為早期訊號——最終唯一性由軍師端 `add-project` 核准時強制。

**投遞前 redact**：申請檔會寫入軍師 repo（可能公開），角色說明、環境限制、技術棧摘要等欄位勿夾帶敏感資訊——API key、密碼、token／憑證、個資（PII）或內部機密路徑。

### 步驟 6：產生申請檔

呼叫產檔腳本（skill 目錄的定位見 Agent 對應表：以本 SKILL.md 所在目錄推算）：

```bash
bash "<skill 目錄>/scripts/new-application.sh" \
  "<KUNSU_ROOT>" \
  "<顯示名稱>" \
  "<SUB_ROOT>" \
  "<提議角色代碼>" \
  "<角色說明或「無」>" \
  "<環境限制或「無」>" \
  "<y/n>" \
  "<技術棧摘要或「待補充」>"
```

腳本 stdout 最後一行為申請檔完整路徑。非零退出時停下報告錯誤（含步驟 3 之後信箱被移除的競態情境）。

### 步驟 7：完成回報

以正體中文回報：

```
✅ 申請已投遞

申請檔：<完整路徑>
目標軍師：<KUNSU_ROOT>
提議角色代碼：<提議角色代碼>
角色說明：<角色說明或「無」>

本次寫入僅此一個新檔案（申請信箱協議授權範圍內），未觸碰軍師其他任何檔案，
未寫入全域註冊表。

下一步：到軍師目錄的 session 執行 kunsu-init skill 的 add-project 子指令審核此申請；
核准當下才會寫入軍師 CLAUDE.md 關聯專案表與 ~/.claude/kunsu-registry.json。
```

若技術棧為「待補充」，一併提醒可於子專案補齊 CLAUDE.md 技術棧小節後再投遞，或由軍師核准後自行補註。

不 commit 投遞結果：未 commit 的新檔本身就是軍師信箱的新件訊號，commit 由軍師在審核歸檔時執行（ADR 009 不對稱設計）。

---

## 依賴聲明

| 項目 | 慣例 |
|------|------|
| 申請檔命名 | `{YYYY-MM-DD}-{顯示名稱 slug}-application.md`；同日同名加 `-2`、`-3`… |
| frontmatter | `type: kunsu-application`、`name`、`path`、`proposed_role`（提議角色代碼）、`role_desc`（角色說明，選填）、`constraints`、`self_verify`、`stack`、`created`、`status: pending` |
| `path` 欄位 | 子專案絕對路徑；軍師端以此作為分組與重複登記判斷的鍵 |
| 信箱目錄 | `docs/applications/`（一律在軍師 repo 內，頂層投遞、`archive/` 歸檔） |
| 審核端 | 軍師 session 的 `add-project`（kunsu-init skill 子指令）；掃描端另有 kunsu-inbox skill 軍師模式回報新申請 |
