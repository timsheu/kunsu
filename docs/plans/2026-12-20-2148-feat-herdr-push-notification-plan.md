---
title: 以 herdr 推播取代 session 傳訊工具 - Plan
type: feat
date: 2026-12-20
topic: herdr-push-notification
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-brainstorm
execution: code
---

# 以 herdr 推播取代 session 傳訊工具 - Plan

## Goal Capsule

- **Objective:** 軍師派發交接、或子專案回覆交接時，對方的 session 只要開在 herdr 內且正在等待輸入，就會當下收到通知，不論那個 session 跑的是 Claude Code 還是 Codex；其餘情況由既有的 hook 在對方下一次啟動或提問時帶出。
- **Means:** 推播改由 herdr（終端 workspace 管理器）送出，取代現行只有 Claude Code 能用的 session 傳訊工具；發送流程收進一支膠水腳本（KTD1）。
- **Product authority:** 本文件的 Product Contract。範圍內的產品決策已由使用者於 brainstorm 對話中逐項選定，見 Key Decisions。
- **Authority:** 產品行為以 Product Contract 的 R-ID 為準，實作機制以 Planning Contract 的 KTD 為準；兩者衝突時 R-ID 優先。
- **Execution profile:** 單一 PR。ADR 022 以 candidate 狀態隨同一個 PR 送出。
- **Stop conditions:** 實測發現下列任一情況時停下回報，不自行改回 session 傳訊工具路徑：herdr 已關閉的 pane 仍留在清單中；`herdr agent prompt` 無法完整送達含中文與符號的定型句；從可見畫面無法穩定分辨「輸入列」與「對話框」（KTD4 的正向檢查做不出來）。
- **Open blockers:** 無實作阻擋。合併前須由使用者審定 ADR 022，見 Open Questions。
- **Product Contract preservation:** Product Contract 的需求、流程、驗收範例與範圍界線未改動。Outstanding Questions 中「Deferred to Planning」各項已由 Planning Contract 的 KTD 回答，原條目改寫為指向對應 KTD。

---

## Product Contract

### Summary

派發即推播與回覆即推播改以 herdr 送出。
發送方查註冊表取得收方的子專案路徑，在 herdr 找到工作目錄相同的 agent pane，把定型通知句送進該 agent。
Claude Code 與 Codex 走同一條路徑。
現行的 session 傳訊工具路徑與其全部匹配規則刪除；herdr 不可用時整步跳過，由既有的 SessionStart hook 與手動 kunsu-inbox 兜底。

### Problem Frame

使用者打算讓軍師跑 Claude、各子專案跑 Codex。
現行推播靠 Claude Code 的列出 session 與發送訊息兩個工具，Codex 沒有對應物，所以收發兩個方向都在 Codex 這一端斷掉：軍師派發後 Codex 子專案收不到通知，要等開新 session 時 SessionStart hook 注入摘要才知道；Codex 子專案回覆後也無法通知軍師，要等使用者在軍師 session 下一句提問時由 UserPromptSubmit hook 帶出。

現行路徑另外背著一組只為定址而存在的規則：session 慣例名精確比對、名稱啟發式 fallback、排除 offline 殘影、以 `[ref]` 定址、裸名被拒收後的重送。
2026-10-03 的修訂紀錄顯示，當時 21 筆 session 中有 19 筆是已關閉 session 留下的殘影，排除規則因此而生。

使用者已從 zellij 換到 herdr，所有軍師與子專案 session 都開在 herdr 裡。
herdr 能列出每個 pane 的 agent 類型、工作目錄與狀態，也能把一段文字送進指定 pane 的 agent。
工作目錄可以直接對上註冊表登記的子專案路徑，不需要任何命名慣例。

### Key Decisions

- **推播送進收方 agent，不改為只通知使用者本人。** 收方 agent 收到定型句後向使用者回顯，行為與現行一致。(session-settled: user-directed — chosen over 只發 herdr 桌面通知、兩者都送、依收方狀態二選一: 使用者要保留現行「agent 收到並回顯」的行為。) Governs R1, R5.
- **只送給正在等待輸入的收方。** 使用者原本選擇「工作中也送」，實測後改選本項。(session-settled: user-directed — chosen over Claude Code 照送而 Codex 只送閒置、兩者工作中都照送: 實測顯示 Codex 會把送入的文字插進當前回合並取代原任務的收尾；依 agent 類型分流會多一層規則，且其他 agent 類型仍需預設行為。) Governs R6.
- **session 傳訊工具路徑完全移除，不留作後備。** (session-settled: user-approved — chosen over herdr 優先而 session 傳訊工具作後備: 兩套匹配規則並存會使 SKILL 文字更長、慣例名比對與殘影排除仍須維護；代價是不用 herdr 的 kunsu 使用者失去推播。) Governs R8, R9.
- **保留 `kc` 與 session 慣例名，只刪除它們與推播的關係。** (session-settled: user-approved — chosen over 一併移除 `kc` 與慣例名、本次不動另案評估: 改動最小、啟動習慣不變；查證另發現 repo 外的 `/park`、`/unpark` 以 session 名稱作為停車格 slot，移除 `kc` 會連帶影響停車紀錄分格。) Governs R12.
- **以 pane 的工作目錄對應子專案。** 註冊表登記的就是子專案路徑，herdr 回報的就是 pane 的工作目錄，兩者直接比對即可，不需要使用者額外設定或命名。Governs R2.
- **不唯一就不送。** 沿用 ADR 015「寧漏發不誤發」：同一子專案目錄有兩個以上 agent pane 時不挑其中一個。Governs R3.

### Actors

- A1. 軍師 session：派發交接後發出推播；也是回覆方向的收方。
- A2. 子專案 session：回覆交接後發出推播；也是派發方向的收方。Claude Code 與 Codex 皆可。
- A3. 使用者：晃回收方 pane 時看到 agent 回顯的通知，決定是否接手。
- A4. herdr：提供 pane 清單與送入文字的能力，由使用者自行安裝與啟動。

### Requirements

**定址與發送**

- R1. 派發即推播與回覆即推播都透過 herdr 把定型通知句送進收方 agent。
- R2. 收方以工作目錄定址：派發方向比對註冊表登記的子專案路徑，回覆方向比對軍師 repo 路徑。
- R3. 符合的 agent pane 恰好一個才發送；零個或兩個以上一律跳過，不重試、不排隊。
- R4. 定址不依賴 session 名稱、慣例名或任何使用者設定。
- R5. 定型通知句維持純告知：只請收方向使用者回顯重點，不開始工作、不讀取交接檔內文、不回覆發送方。
- R6. 收方正在等待輸入時才發送；工作中、blocked 或狀態不明一律跳過。
- R7. 定型通知句自帶來源聲明，寫明這是 kunsu 推播而不是使用者輸入的指示。

**降級**

- R8. herdr 不可用時整步跳過，不影響派發或回覆流程完成；不可用包含未安裝、server 未執行、發送方不在 herdr 內而連不上。
- R9. 推播未送出時，既有的 SessionStart hook、UserPromptSubmit hook 與手動 kunsu-inbox 照舊兜底，三者行為不變。
- R10. Codex 作為發送方時若無法呼叫 herdr，視同 R8 跳過。
- R11. 發送方在流程收尾回報中列出已推播與未推播的目標，未推播者註明原因。

**移除與保留**

- R12. `kc` 啟動函式與 session 慣例名保留，文件改寫為與推播無關的標籤用途。
- R13. 現行推播的定址規則全數刪除：慣例名比對、啟發式 fallback、offline 排除、`[ref]` 定址與重送。
- R14. 各 SKILL 的 Agent 對應表「跨 session 推播」一列改為 herdr，Claude Code 與 Codex 兩欄一致，全部副本逐字同步。
- R15. 提及推播機制的文件與檢查項一併更新：README、CONCEPTS.md、操作教學、軍師範本、`scripts/consistency-check.sh` 的相關檢查項。

### Key Flows

- F1. 軍師派發後推播給子專案
  - **Trigger:** 軍師 session 完成交接派發並確認 commit。
  - **Actors:** A1, A2, A3, A4
  - **Steps:** 軍師以交接的收方角色代碼查註冊表取得子專案路徑；向 herdr 取得 pane 清單；找出工作目錄等於該路徑的 agent pane；恰好一個且正在等待輸入時送入定型通知句；在派發回報中列出結果。
  - **Outcome:** 收方 agent 向使用者回顯有幾份新交接與檔名，不開始工作。
  - **Covered by:** R1, R2, R3, R5, R6, R7, R11
- F2. 子專案回覆後推播給軍師
  - **Trigger:** 子專案 session 把回覆檔寫入軍師的回覆信箱。
  - **Actors:** A1, A2, A3, A4
  - **Steps:** 子專案以註冊表取得所屬軍師的 repo 路徑；向 herdr 取得 pane 清單；找出工作目錄等於軍師路徑的 agent pane；恰好一個且正在等待輸入時送入定型通知句；在回覆回報中註明結果。
  - **Outcome:** 軍師 agent 向使用者回顯有新回覆抵達，不開始驗收。
  - **Covered by:** R1, R2, R3, R5, R6, R7, R10, R11
- F3. 推播未送出
  - **Trigger:** herdr 不可用、找不到唯一收方、或收方不在等待輸入的狀態。
  - **Actors:** A1 或 A2
  - **Steps:** 發送方跳過推播，在回報中註明原因，流程照常完成。
  - **Outcome:** 收方於下次開新 session、下一句提問（軍師）或手動查信箱時得知。
  - **Covered by:** R3, R6, R8, R9, R10, R11

### Acceptance Examples

- AE1. **Covers R1, R2, R3.** 假設 herdr 中有一個 Codex pane 的工作目錄是某子專案路徑，且沒有其他 pane 在同一目錄。軍師派發一份交接給該子專案的角色。該 Codex agent 收到定型通知句並向使用者回顯。
- AE2. **Covers R3.** 假設同一子專案目錄開了兩個 agent pane。軍師派發交接。兩個 pane 都沒有收到通知，派發回報註明「匹配不明確」。
- AE3. **Covers R6.** 假設收方 agent 停在核准提示。軍師派發交接。通知不送出，派發回報註明收方為 blocked。
- AE4. **Covers R6.** 假設收方 agent 正在執行一個回合。軍師派發交接。通知不送出，派發回報註明收方工作中；收方進行中的回合不受影響。
- AE5. **Covers R8, R9.** 假設 herdr server 沒有執行。軍師派發交接。派發照常完成並 commit，回報註明 herdr 不可用；子專案下次開新 session 時由 SessionStart hook 帶出這份交接。
- AE6. **Covers R4, R12.** 假設子專案 session 不是用 `kc` 啟動、也沒有慣例名。軍師派發交接。通知照常送達。
- AE7. **Covers R10.** 假設 Codex 子專案回覆交接時，sandbox 擋下對 herdr 的呼叫（預設 sandbox 下的實測行為）。回覆檔照常寫入軍師信箱，回報註明未推播；軍師於下一句提問時由 UserPromptSubmit hook 得知。

### Scope Boundaries

- 不做 herdr 桌面通知（只給使用者看、不進 agent context 的那一種）。
- 不做等收方閒置再送，也不做任何重試或排隊。
- 不依 agent 類型分流發送規則；Claude Code 與 Codex 適用同一條 R6。
- 不做跨機器推播（herdr 的遠端機器功能）。
- 不保留 session 傳訊工具作為後備路徑。
- 不改動 SessionStart hook、UserPromptSubmit hook 與 kunsu-inbox 的行為。
- 不改動 `kc` 的啟動行為與 `--slot`。
- 不把 herdr 列為 kunsu 的必要依賴；沒有 herdr 時其餘功能照常運作，只是沒有推播。
- 不建立任何常駐程序或輪詢；推播仍是派發或回覆當下的一次性動作。
- 不為 Codex 發送方提供繞過 sandbox 的設定指引。把 herdr 的 socket 路徑列入 Codex 可寫根會擴大 sandbox 的開口，效益只有回覆方向的即時通知，而 UserPromptSubmit hook 已在軍師下一句提問時帶出新回覆。
- 考慮過但不建：完整解析各家 agent 畫面的狀態判讀（辨識工作中、等待核准、選單內容等）。KTD4 只做一項最小的正向檢查——畫面底部看得到輸入列才送——不擴大成畫面解析器。
- 考慮過但不建：比對 pane 工作目錄時涵蓋子目錄與 git worktree。目前所有 session 都從登記路徑啟動；出現實際漏送再評估。

#### Deferred to Follow-Up Work

- 既有的 mod 若攔截 session 傳訊工具（`docs/ideas/2026-10-03-modsessionsendhook自動補推播定型尾句.md` 所述功能），本變更後失去作用對象。mod 位於 repo 之外，由使用者自行檢視去留。

### Dependencies / Assumptions

- **依賴 herdr。** 觀察：本機 herdr 版本為 0.9.5，`herdr agent list` 回傳每個 pane 的 agent 類型、工作目錄、狀態與 pane 識別碼，`herdr agent prompt` 把文字送進指定 pane，說明寫明收方為 blocked 時會拒送。這些介面屬於外部工具，版本升級後可能改變。
- **假設所有 session 都開在 herdr 裡。** 使用者於對話中確認。herdr 之外的 session 不會收到推播，只能靠 hook 兜底。
- **假設 pane 的工作目錄等於子專案登記路徑。** 觀察：目前四個 Claude pane 的工作目錄都能直接對上註冊表路徑。假設：使用者在子目錄或 git worktree 中啟動 session 時，工作目錄不等於登記路徑，會落入「找不到收方」而跳過。是否放寬比對規則留給規劃階段，見 Outstanding Questions。
- **實測：收方工作中時送入文字的行為因 agent 而異。** 2026-12-20 以 herdr 0.9.5、codex-cli 0.160.0 實測。Claude Code 把送入的文字排隊，原任務完整收尾後才處理。Codex 把文字排到「下一次工具呼叫之後」就插入當前回合；agent 回應了插入的句子，原任務要求的收尾回覆沒有出現。R6 因此定為只送給正在等待輸入的收方。
- **實測：Codex 預設 sandbox 擋下對 herdr 的呼叫。** 同次實測中，Codex agent 執行 `herdr agent list` 得到 `PermissionDenied: Operation not permitted`。回覆方向在 Codex 發送端依 R10 跳過，只剩 hook 兜底。未測試經核准提示改在 sandbox 外執行是否可行。
- **觀察：herdr 的狀態判定不保證準確。** 同次實測中，Codex 停在啟動對話框（daemon 設定、升級提示、hook 審核）時，herdr 回報的狀態是 idle 或 done，而不是 blocked。herdr 的說明也寫明 idle 與 done 不保證未辨識的對話框已被識別。推斷：通知有機會被送進對話框而不是 agent 的輸入列，後果取決於對話框如何解讀該段文字；規劃階段須評估是否需要額外防護。
- **通知以使用者輸入的身分進入收方。** 觀察：herdr 送入的文字與使用者鍵入的文字，收方無從分辨；現行 session 傳訊工具則會標示為跨 session 訊息。R5 與 R7 只是文字約束，沒有工具層的標記。這一點是 ADR 的威脅模型須明文接受的項目。

### Outstanding Questions

規劃階段的問題皆已定案，去向如下：

- 「正在等待輸入」對應的 herdr 狀態值：KTD3。
- 未被 herdr 辨識的對話框防護：KTD4。
- 工作目錄比對是否涵蓋子目錄與 git worktree：KTD2。
- herdr 清單中的非 agent pane：`herdr agent list` 只列出已辨識的 agent，純 shell pane 不在其中，不需額外排除。
- 發送方不在 herdr pane 內時能否連上 server：實測可以，不設限制。
- `scripts/consistency-check.sh` T 項的處置：KTD7。
- 定型通知句的措辭：KTD5。
- 是否需要膠水腳本：KTD1。
- Codex 發送方是否提供繞過 sandbox 的選用設定：不提供，維持 R10 的跳過，見 Scope Boundaries。

### ADR Candidates

以下為候選，尚未審定。

- **候選 A：推播機制改以 herdr 為載體。** 修訂 ADR 015 Decision 2 的匹配規則（慣例名比對、offline 排除、`[ref]` 定址改為工作目錄唯一比對）與發送工具。ADR 015 的其餘決策不變：事件驅動非輪詢、訊息自足、純告知不開工、降級不重試、寧漏發不誤發。須明文的威脅模型：通知以使用者輸入身分進入收方、herdr 狀態誤判時通知落入對話框的風險、對外部工具介面的依賴。
- **候選 B：ADR 019 對應表「跨 session 推播」一列的修訂註記。** ADR 019 Context 記載「無跨 session 傳訊（ListAgents／SendMessage 無對應物）」，Decision 6 記載推播降級在 Codex 側直接生效。採用 herdr 後 Codex 不再是「無對應物」，該列兩欄改為一致。這一點可併入候選 A 的修訂註記，不必獨立成一份 ADR。
- **候選 C：Invariant 1 的相容性確認。** herdr 是使用者自行安裝的外部工具，kunsu 只呼叫它的命令列介面，不建立也不維護任何編譯型工具或常駐程序。推斷：這與 ADR 010／020 的沙盤例外不同類，不需要新增例外；是否如此留待 ADR 審視時確認。

### Sources / Research

- `skills/handoff/SKILL.md`：派發即推播（add 步驟 6）與回覆即推播（reply 步驟 6）是現行推播的唯二實作處，純由文字指示 agent 使用工具，沒有腳本或 hook 參與。
- Agent 對應表「跨 session 推播」一列共七份副本：`skills/handoff/SKILL.md`、`skills/kunsu-inbox/SKILL.md`、`skills/kunsu-init/SKILL.md`、`skills/kunsu-apply/SKILL.md`、`skills/kunsu-report/SKILL.md`、`skills/kunsu-list/SKILL.md`、`skills/todo/SKILL.md`；`scripts/consistency-check.sh` 的 M 項以 handoff 的對應表為基準逐字比對其餘六份。
- `scripts/consistency-check.sh` 的 T 項綁定「排除狀態為 offline」的出現次數，刪除現行推播文字會使其失敗。
- `docs/adr/2026-08-13-adr-candidate-015-dispatch-push-notification.md`：推播的決策與威脅模型。
- `docs/adr/2026-09-06-adr-candidate-019-agent-neutral-deployment.md`：Codex 無跨 session 傳訊的條文，以及 hook 兜底的降級。
- `docs/plans/2026-10-03-1034-fix-push-match-exclude-offline-plan.md`：offline 殘影問題的來龍去脈。
- `scripts/kc.fish`：檔頭註解把慣例名的用途寫為供推播的 session 匹配，另說明 `--slot` 供 `/park`、`/unpark` 分格。
- 慣例名在 repo 內的功能性消費者只有推播匹配；repo 外的 `/park`、`/unpark` 以 session 名稱作為 slot。
- 其他提及推播或慣例名的文件：`README.md`、`CONCEPTS.md`「派發即推播」詞條、`docs/playbooks/end-to-end-workflow.md`、`docs/playbooks/codex-pilot.md`、`skills/kunsu-init/assets/templates/kunsu-claude.md`。
- repo 內沒有任何 herdr 或 zellij 字樣。

---

## Planning Contract

### Key Technical Decisions

- KTD1. **推播流程收進一支膠水腳本 `skills/handoff/scripts/push-notify.sh`，handoff SKILL 的步驟 6 只指示執行它並轉述結果。** 本專案的統計顯示純文字指示的多步驟流程會被略過或走樣：產檔腳本 14 次呼叫全數發生，而只寫在 SKILL 文字裡的線總表規則 139 次產檔零喚起；2026-10-03 的 offline 漏發事故也出在文字匹配規則。腳本以 bash 包 `python3` heredoc 解析 JSON，相容 bash 3.2，與既有腳本一致；repo 內沒有 `jq`。腳本只是一次性呼叫外部命令列工具，不違反 Invariant 1。Implements R1, R3, R6, R8, R11。
- KTD2. **以 `herdr agent list` 的 `cwd` 欄位做實體路徑的完全相等比對。** 比對前兩側都解析成實體路徑，避免 symlink 造成不相等。只認完全相等，子目錄與 git worktree 視為不符而跳過。`foreground_cwd` 是前景程序的目錄，agent 執行子程序時會變動，不用於比對。派發方向的目標路徑由腳本依軍師路徑與角色代碼查註冊表取得；回覆方向的目標路徑就是軍師 repo 路徑，由呼叫方直接傳入，不查註冊表。發送方自己的 pane 一律排除。Implements R2, R4。
- KTD3. **只有 `agent_status` 為 `idle` 或 `done` 才視為正在等待輸入。** `working`、`blocked`、`unknown`、欄位缺失或值不在已知集合內，一律跳過。舊規則在清單沒有狀態資訊時選擇不過濾；新規則反向處理，資訊不足就不送。Implements R6。(session-settled: user-directed — chosen over Claude Code 照送而 Codex 只送閒置、兩者工作中都照送: 實測 Codex 會把送入文字插進當前回合並取代原任務收尾。)
- KTD4. **送出前讀取收方 pane 的可見畫面，底部看得到該 agent 的輸入列、且沒有選單確認字樣，才送出；其餘一律跳過。** 2026-12-20 實測，Codex 的三個啟動對話框中，herdr 只把升級提示判為 blocked，daemon 設定對話框回報 idle、hook 審核對話框回報 done。定型句含數字，接著是 Enter；落進未辨識的選單時，數字會被當成選項按鍵，Enter 會確認選項。若那個對話框是 hook 信任審核，結果等於替使用者核准了本該由人審視的項目，而且發生當下沒有人看得到。所以防護採正向檢查：依 `herdr agent list` 回報的 agent 種類，比對畫面底部是否出現該種類的輸入列；種類不認得、或輸入列比對不到，就跳過。沒見過的對話框因此落入漏送，不落入誤送，符合「寧漏發不誤發」。選單頁尾字樣（「enter 加確認動詞」）作為第二道檢查保留，因為選單的游標符號可能與輸入列的提示符號相同。agent 介面改版使輸入列比對失效時，後果是漏送，並在結果行以獨立原因顯示，使用者看得到。輸入列與選單字樣的確切樣式以實測擷取的畫面為準，見 U1 的 Approach。
- KTD5. **兩個方向的定型通知句只存在於腳本內，SKILL 不留副本。** 定型句維持單一副本，agent 無從改寫措辭。句首加上來源聲明，其餘沿用現行句子的純告知指示。Implements R5, R7。
- KTD6. **腳本一律以 exit 0 結束並在 stdout 印一行結果；只有參數錯誤回傳非零。** 推播是知悉層的附加動作，失敗不得中斷派發或回覆。結果行以固定前綴開頭，後接已送出的 pane 或跳過原因代碼：herdr 未安裝、herdr 呼叫失敗、註冊表查無路徑、無符合 pane、多重符合、收方非等待輸入、畫面看不到輸入列或疑似對話框、參數內容不合規、送出失敗。原因逐項區分，使用者才分得出「沒跑」與「跑了但沒對象」。Implements R8, R10, R11。
- KTD7. **`scripts/consistency-check.sh` 的 T 項改寫為新機制的錨句檢查。** 新 T 項檢查三件事：handoff SKILL 的兩個推播步驟都引用腳本檔名；腳本內含定型句的來源聲明與純告知錨句；活文件（handoff SKILL、CONCEPTS.md、README.md、`scripts/kc.fish`）不再出現「排除狀態為 offline」。ADR 015 的歷史修訂註記保留，不列入檢查。L 項不動，`ListAgents` 與 `SendMessage` 留在受限字面清單，用來防舊路徑回流。Implements R13, R15。
- KTD8. **七個 skill 都升版。** handoff 的流程行為改變，升 minor（0.25.0 → 0.26.0）。其餘六個 skill 只改 Agent 對應表的一列，各升 patch，沿用首次加入對應表時七個 skill 全部升版的先例。版號鏈涉及的 `CLAUDE.md` 與 `skills/kunsu-inbox/SKILL.md` 一併更新。Implements R14。
- KTD10. **ADR 022 以 candidate 狀態寫入，同時在 ADR 015 與 ADR 019 加上指向它的修訂註記。** 專案慣例是 ADR 先出 candidate 供審視。合併 PR 之前由使用者審定並把狀態改為 accepted；未審定就不合併。ADR 022 須論證 ADR 015 Alternatives 中「tmux send-keys 注入」的否決為何不適用於 herdr：當時的否決理由是要求使用者遷移到 tmux 工作流，現在使用者已全面使用 herdr，該前提消失。

### High-Level Technical Design

腳本的判斷順序如下，任何一關不通過就印出對應原因並結束。

```mermaid
flowchart TB
  A[handoff add 或 reply 執行腳本] --> B{herdr 指令存在}
  B -->|否| S1[跳過：herdr 未安裝]
  B -->|是| C{取得目標路徑}
  C -->|註冊表查無| S2[跳過：查無路徑]
  C -->|有| D{herdr agent list 成功}
  D -->|否| S3[跳過：herdr 呼叫失敗]
  D -->|是| E{cwd 相同的 agent pane 數量}
  E -->|0| S4[跳過：無符合 pane]
  E -->|2 以上| S5[跳過：多重符合]
  E -->|1| F{狀態為 idle 或 done}
  F -->|否| S6[跳過：收方非等待輸入]
  F -->|是| G{畫面底部有輸入列且無選單確認字樣}
  G -->|否| S7[跳過：看不到輸入列或疑似對話框]
  G -->|是| H[herdr agent prompt 送出定型句]
  H -->|失敗| S8[跳過：送出失敗]
  H -->|成功| OK[印出已送出的 pane]
```

### Assumptions

- herdr 已關閉的 pane 不會留在 `herdr agent list`。觀察：2026-12-20 關閉兩個測試 workspace 後，其 agent 不再出現在清單中。舊機制的 offline 殘影問題因此不重演。只觀察過關閉 workspace 這一種情況，U1 的實跑驗證須再確認關閉單一 pane 與 agent 自行結束兩種情況。
- `herdr agent prompt` 能完整送達含中文、全形標點與 emoji 的定型句。測試時只送過英文句子，U1 的實跑驗證須確認。
- 同一目錄同時開著 Claude Code 與 Codex 兩個 pane 時，依 R3 視為多重符合而跳過。這是 R3 的直接結果，不另設規則。
- 巢狀拓撲下，一個 repo 同時是軍師與另一軍師的子專案時，兩個方向的目標路徑相同，收到的通知內容由定型句區分方向。

### Risks & Dependencies

- **對外部工具輸出格式的依賴。** `herdr agent list` 的 JSON 結構與狀態值域可能隨版本改變。KTD3 與 KTD6 讓無法解析的情況落入跳過。
- **KTD4 的防護依賴畫面樣式。** 輸入列的樣式是實測樣本，agent 改版後可能比對不到，後果是漏送。反方向的殘餘風險是：某個對話框的畫面恰好同時含有輸入列樣式、又不含已知的選單字樣，通知仍會送入。ADR 022 的威脅模型須寫明這項殘餘風險的最壞後果是替使用者確認一個對話框的預設選項。
- **收方輸入列有未送出的草稿。** 收方閒置但使用者已在輸入列打了字時，`herdr agent prompt` 是接續、覆蓋還是拒送，尚未驗證。U1 的實跑驗證須測這個情境；若結果是定型句與草稿混成一則送出，補上「輸入列非空就跳過」，做不到就記入 ADR 022 的威脅模型。
- **回覆方不經腳本時推播不會發生。** 2026-09-23 的事故是回覆方直接寫檔。腳本化不能根治這個問題，R9 的 hook 兜底必須保留。
- **Codex 發送方在預設 sandbox 下無法推播。** 實測結果，依 R10 跳過。軍師跑 Claude、子專案跑 Codex 的配置下，回覆方向實際上只靠 UserPromptSubmit hook。
- **刪除舊規則留下懸空參照。** handoff SKILL 的步驟 6 內有互相引用的子步驟編號與「同 add」字樣。先例顯示舊字面歸零的檢查全數通過後，仍留下九處殘留。U2 須通讀兩個步驟的最終文字。

---

## Implementation Units

### U1. 推播腳本與測試

**Goal:** 提供一支腳本，完成定址、狀態過濾、對話框防護、送出與結果回報。

**Requirements:** R1, R2, R3, R4, R5, R6, R7, R8, R10, R11；KTD1 至 KTD6。

**Dependencies:** 無。

**Files:**
- 新增 `skills/handoff/scripts/push-notify.sh`
- 新增 `skills/handoff/tests/test_push_notify.py`
- 修改 `skills/handoff/tests/handoff_test_helpers.py`（假 herdr 指令的共用輔助）

**Approach:**
1. 腳本接受兩種方向。派發方向收軍師路徑、角色代碼與交接檔名清單；回覆方向收軍師路徑、角色代碼、原交接檔名、回覆檔名，以及回覆的 status 與選填的 verify。
2. 派發方向查註冊表取得子專案路徑。註冊表路徑沿用既有的 `KUNSU_REGISTRY_FILE` 環境變數覆寫慣例，供測試隔離。
3. 依 High-Level Technical Design 的順序逐關判斷。
4. KTD4 的兩項比對樣式都以實測擷取的畫面為準。先在測試 workspace 擷取 Claude Code 與 Codex 各自閒置時的畫面底部，定出輸入列樣式；再擷取 Codex 的 daemon 設定、升級提示、hook 審核三個對話框與 Claude Code 的權限確認對話框，確認輸入列樣式在這些畫面上都比對不到。選單字樣以實測樣本為起點：「enter to confirm」「enter confirm」「enter continue」「enter select」。擷取到的畫面存成測試夾具，供測試重放。
5. 定型句沿用 `skills/handoff/SKILL.md` 現行兩個方向的句子，句首加來源聲明，檔名清單維持上限 5 筆。
6. 發送方自己的 pane 以 herdr 注入的環境變數辨識並排除；不在 herdr 內時該變數不存在，不需排除。
7. 放進定型句的每一段外來文字都先檢查。檔名須是單純的檔名：不含路徑分隔字元、不含任何控制字元（含換行與 ESC）、以 `.md` 結尾、長度不超過上限；任一檔名不符，整次推播以獨立原因跳過。角色代碼比照同一規則。status 與 verify 只接受 `skills/handoff/SKILL.md` 定義的值域，其他值不放進句子。理由：這些文字會以使用者輸入的身分進入收方；換行會把一句拆成多次送出，後半句若以 `!` 或 `/` 開頭，在收方會被當成指令執行。

**Execution note:** 先寫以假 herdr 指令驅動的失敗測試，再實作腳本。

**Patterns to follow:**
- `skills/handoff/scripts/archive-handoff.sh` 的檔頭、參數解析與 python heredoc 寫法
- `skills/handoff/tests/test_archive_handoff.py` 以暫存目錄實跑 shell 腳本的測試組織
- `skills/kunsu-inbox/scripts/session_hook.py` 讀註冊表的方式與 `KUNSU_REGISTRY_FILE` 覆寫

**Test scenarios:**
- Covers AE1. 清單中恰有一個 agent 的 `cwd` 等於子專案路徑且狀態為 `idle`：假 herdr 收到一次送出呼叫，目標為該 pane，stdout 印出已送出。
- 狀態為 `done` 的唯一符合 pane：照常送出。
- Covers AE2. 兩個 agent 的 `cwd` 相同：不送出，結果為多重符合。
- 同一目錄一個 Claude Code、一個 Codex：不送出，結果為多重符合。
- Covers AE3. 唯一符合 pane 狀態為 `blocked`：不送出，結果為收方非等待輸入。
- Covers AE4. 唯一符合 pane 狀態為 `working`：不送出，結果為收方非等待輸入。
- 狀態為 `unknown`、欄位缺失、值不在已知集合內：三種情況都不送出。
- 清單中沒有符合的 pane：結果為無符合 pane。
- pane 的 `cwd` 是子專案路徑的子目錄：視為不符。
- 註冊表路徑經 symlink 指向 pane 的實體路徑：視為相符並送出。
- 唯一符合 pane 就是發送方自己：排除後結果為無符合 pane。
- Covers AE5. PATH 中沒有 herdr：exit 0，結果為 herdr 未安裝。
- Covers AE7. 假 herdr 的清單呼叫回傳非零並在 stderr 印出權限錯誤：exit 0，結果為 herdr 呼叫失敗。
- 假 herdr 回傳不是 JSON 的內容：exit 0，結果為 herdr 呼叫失敗。
- 可見畫面含選單確認字樣：不送出，結果為疑似對話框。
- 可見畫面沒有輸入列（以實測擷取的各對話框畫面作夾具，逐一驗證）：不送出。
- agent 種類不在已知清單內：不送出。
- 畫面同時有輸入列樣式與選單確認字樣：不送出。
- 可見畫面是 Claude Code 或 Codex 的閒置輸入列（實測夾具）：照常送出。
- 送出呼叫回傳非零：結果為送出失敗。
- 派發方向的角色代碼在註冊表查無對應：結果為查無路徑。
- 回覆方向不讀註冊表：註冊表檔不存在時仍能送出。
- Covers AE6. 目標 pane 沒有任何名稱或慣例名：照常送出。
- 送出的文字含來源聲明、純告知指示與檔名清單；檔名超過 5 筆時只列 5 筆。
- 檔名含空白、引號與反引號：送出的文字與輸入一致，沒有被 shell 展開。
- 檔名含換行、含 ESC、含路徑分隔字元，或不以 `.md` 結尾：四種情況都不呼叫送出，結果為參數內容不合規。
- status 或 verify 不在已知值域內：該值不出現在送出的文字中。
- 缺少必要參數：非零結束並印出用法。

**Verification:** 上列測試全數通過。另以真實 herdr 在獨立的測試 workspace 實跑一次，確認含中文與 emoji 的定型句完整送達，並確認關閉單一 pane、agent 自行結束後，該 agent 不再出現在清單中。再測收方輸入列留有未送出草稿時的行為，結果寫進 U5 的威脅模型。

### U2. handoff SKILL 兩個推播步驟改寫

**Goal:** add 步驟 6 與 reply 步驟 6 改為執行腳本並轉述結果，刪除舊的定址規則。

**Requirements:** R1, R9, R11, R13；KTD1。

**Dependencies:** U1。

**Files:**
- 修改 `skills/handoff/SKILL.md`

**Approach:**
1. 兩個步驟各自縮成：何時執行、執行腳本、把腳本的結果行放進收尾回報。
2. 刪除慣例名比對、啟發式 fallback、offline 排除、`[ref]` 定址、裸名重送與定型句全文。
3. 保留既有的邊界敘述：推播只在 kunsu 語境執行、只發送不等待、接手與否由使用者決定、add 的推播排在確認 commit 之後。
4. 腳本路徑的寫法沿用同檔引用 `new-handoff.sh` 的方式。
5. 通讀兩個步驟的最終文字，清除指向已刪除子步驟的參照。
6. frontmatter 版號升為 0.26.0，description 與子指令摘要中提到推播機制的字樣一併更新。

**Patterns to follow:** 同檔 done 步驟 5 至 7 改為執行 `archive-handoff.sh` 的寫法。

**Test scenarios:** Test expectation: none -- 純指令文件改寫，行為由 U1 的測試與 U4 的一致性檢查涵蓋。

**Verification:** 檔內不再出現舊定址規則的任何字樣；兩個步驟都引用腳本；沒有指向不存在子步驟的參照。

### U3. Agent 對應表七份副本與 README 副本

**Goal:** 「跨 session 推播」一列改為 herdr，兩欄一致。

**Requirements:** R14；KTD8。

**Dependencies:** 無。

**Files:**
- 修改 `skills/handoff/SKILL.md`、`skills/kunsu-inbox/SKILL.md`、`skills/kunsu-init/SKILL.md`、`skills/kunsu-apply/SKILL.md`、`skills/kunsu-report/SKILL.md`、`skills/kunsu-list/SKILL.md`、`skills/todo/SKILL.md`
- 修改 `README.md`

**Approach:**
1. 該列的 Claude Code 欄與 Codex 欄都寫成經 herdr 送出，並註明 herdr 不可用時整步跳過、由 hook 兜底。
2. 表尾句「未列於本表的 agent」中關於推播的子句同步改寫。
3. 八處逐字一致。
4. 六個 skill 的 frontmatter 各升 patch 版號。

**Test scenarios:** Test expectation: none -- 文件字面改動，由一致性檢查 M 項機械比對。

**Verification:** 一致性檢查 M 項通過。

### U4. 一致性檢查與 Codex 試點腳本

**Goal:** 檢查項跟上新機制，試點腳本的斷言不因措辭改變而失效。

**Requirements:** R15；KTD7。

**Dependencies:** U1, U2, U3。

**Files:**
- 修改 `scripts/consistency-check.sh`
- 修改 `scripts/codex-pilot.sh`
- 修改 `docs/playbooks/codex-pilot.md`

**Approach:**
1. T 項依 KTD7 改寫，沿用該檔的 `ok`／`ng` 輸出與失敗後果括號慣例。
2. 版號鏈檢查涉及的字面隨 KTD8 的新版號更新。
3. 試點腳本中斷言「回報推播跳過」的 prompt 與比對字樣，改成與腳本結果行的跳過字樣相容。Codex 在 sandbox 內仍會得到跳過，斷言的意圖不變。

**Test scenarios:**
- 一致性檢查在完成 U1 至 U3 後全數通過，T 項為 PASS。
- 暫時把 handoff SKILL 其中一個步驟的腳本引用拿掉：T 項 FAIL。
- 暫時在 README.md 放回「排除狀態為 offline」：T 項 FAIL。

**Verification:** 一致性檢查零 FAIL。試點腳本不實跑（耗用 Codex 額度），以通讀確認斷言字樣與腳本輸出相容。

### U5. ADR 022 candidate 與舊 ADR 修訂註記

**Goal:** 記錄推播載體的改變與其威脅模型，供使用者審定。

**Requirements:** KTD10；Product Contract 的 ADR Candidates A、B、C。

**Dependencies:** U1（威脅模型引用實跑驗證的結果）。

**Files:**
- 新增 `docs/adr/2026-12-20-adr-candidate-022-herdr-push-carrier.md`
- 修改 `docs/adr/2026-08-13-adr-candidate-015-dispatch-push-notification.md`
- 修改 `docs/adr/2026-09-06-adr-candidate-019-agent-neutral-deployment.md`
- 修改 `docs/README.md`

**Approach:**
1. ADR 022 的 frontmatter 與章節結構比照 ADR 021，狀態為 candidate。
2. Decision 涵蓋：載體改為 herdr、工作目錄唯一比對、只送等待輸入者、對話框防護、舊路徑移除、`kc` 與慣例名保留為標籤、herdr 為選用前提。
3. 威脅模型明文接受：通知以使用者輸入身分進入收方；herdr 狀態誤判，以及 KTD4 擋不住時通知落進對話框、替使用者確認預設選項（含 hook 信任審核這類安全相關對話框）的最壞後果；收方輸入列草稿的實測結果；畫面檢查與送出之間有時間差，這段時間內出現的對話框擋不住；檔名中的自由文字由發送方決定，會以使用者輸入的身分抵達收方，發送方 agent 若被外部內容誘導，可藉檔名夾帶指令，定型句的純告知指示只是文字約束；對外部工具介面的依賴；Codex 發送方在 sandbox 下無法推播；不用 herdr 的使用者沒有推播。
4. 論證 ADR 015 Alternatives 對終端注入的否決為何不再適用，並說明本變更與 Invariant 1 相容的理由。
5. ADR 015 的 Decision 2、Decision 6 與 ADR 019 的 Context、Decision 6 各加一段修訂註記，指向 ADR 022，寫法比照既有的修訂註記。ADR 019 Decision 6 所稱「ADR 015 零改動」須在註記中更正。
6. 分層陳述：觀察、假設與推斷分開寫，推斷標明為推斷。

**Test scenarios:** Test expectation: none -- 文件。

**Verification:** ADR 022 涵蓋 Product Contract 的三個 ADR 候選；舊 ADR 的原文未被改寫，只新增註記；文件索引列出 ADR 022。

### U6. 活文件、詞彙表與開發日誌

**Goal:** 描述推播機制的活文件與實際行為一致。

**Requirements:** R12, R15。

**Dependencies:** U1, U2, U5。

**Files:**
- 修改 `README.md`、`CONCEPTS.md`、`CLAUDE.md`
- 修改 `docs/playbooks/end-to-end-workflow.md`
- 修改 `scripts/kc.fish`（只改檔頭註解）
- 修改 `docs/history/development-log.md`

**Approach:**
1. `CONCEPTS.md` 的「派發即推播」詞條改寫為新機制，保留「推播輪詢／daemon 推播」的 Avoid 項。
2. `README.md` 與操作教學中的推播說明改為 herdr，寫明 herdr 是推播的選用前提、沒有 herdr 時其餘功能照常。
3. `scripts/kc.fish` 的檔頭註解刪除「供推播定址」的說法，改寫為標籤與停車格 slot 的用途；函式行為不動。
4. `CLAUDE.md`：專案結構中 handoff 的版號與腳本清單、ADR 範圍、「尚未實作／後續評估」中 busy session 收訊排隊時機一項改寫為已由實測回答，並新增 KTD4 防護的觀察項。
5. 開發日誌追加一條，記錄來源、決策取捨與實測結果。
6. 不改歷史紀錄：`docs/history` 的既有條目、`docs/plans`、`docs/brainstorms`、已歸檔的 todo。

**Test scenarios:** Test expectation: none -- 文件。

**Verification:** 活文件中不再有以 session 傳訊工具或慣例名描述推播定址的敘述；一致性檢查的版號鏈與 T 項通過。

---

## Verification Contract

| 檢查 | 指令或方式 | 適用單元 | 通過條件 |
|---|---|---|---|
| 推播腳本測試 | `uv run --with pytest pytest skills/handoff/tests` | U1 | 全數通過，含既有的歸檔測試 |
| 全部既有測試 | `uv run --with pytest --with pyyaml pytest skills` | U1 至 U6 | 沒有因本變更而新增的失敗 |
| 跨檔案一致性 | `bash scripts/consistency-check.sh` | U2 至 U6 | 零 FAIL；WARN 不多於變更前 |
| shell 語法與相容性 | `bash -n skills/handoff/scripts/push-notify.sh`，並以系統內建的 bash 3.2 執行測試 | U1 | 無語法錯誤 |
| 真實 herdr 實跑 | 在獨立測試 workspace 對測試 agent 執行腳本 | U1 | 定型句完整送達；已關閉的 agent 不在清單中 |
| 舊字面歸零 | 在活文件搜尋 `ListAgents`、`SendMessage`、「排除狀態為 offline」 | U2, U3, U6 | 只剩一致性檢查的受限字面清單、ADR 與歷史紀錄 |

測試指令以專案現有的執行方式為準；若 `skills/handoff/tests` 已有既定的呼叫方式，沿用該方式。

---

## Definition of Done

- U1 至 U6 各自的 Verification 成立。
- Verification Contract 六項全數通過。
- 沒有部署動作：不執行 `install.sh`，不改動 `~/.claude` 與 `~/.agents` 下的已部署副本。部署由使用者在合併後自行執行。
- 測試用的 herdr workspace 與暫存目錄已清除。
- 過程中嘗試後放棄的寫法不留在 diff 中。
- PR 說明寫明：合併即代表採納 ADR 022，合併前須把其狀態改為 accepted。

### Open Questions

- **合併閘門：** 使用者審定 ADR 022。這不阻擋實作，只阻擋合併。
