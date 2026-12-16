---
title: 批次收件與待上線狀態 - Plan
type: feat
date: 2026-12-16
topic: batch-receive-awaiting-release
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-brainstorm
execution: code
---

# 批次收件與待上線狀態 - Plan

## Goal Capsule

- **Objective:** 一條需求線派給多個子專案後，使用者回到軍師時能一次收完多份回覆；已在 staging 完成、只等主管決定上正式環境的交接有自己的停放位置，不再長期掛在子專案的待辦上，上線後一次歸檔。
- **Means:** 擴充 handoff skill 的收尾子指令與歸檔腳本，交接本體新增一個狀態值，依賴圖、分類、沙盤與信箱查詢跟著讀它（KTD1–KTD5）。
- **Product authority:** 本文件的 Product Contract。Key Decisions 所列的產品決策已由使用者於 brainstorm、需求審查與規劃對話中逐項選定。產品行為以 R 為準，實作機制以 KTD 為準，實作單元不得覆寫兩者。
- **Open blockers:** 無。ADR 021 已於 2026-12-16 審定（`docs/adr/2026-12-16-adr-candidate-021-handoff-awaiting-release-status.md`）。
- **Stop conditions:** 實作中發現必須為頂層本體的原地修改新增 tripwire 豁免形狀才能滿足 R11 時，停下回報（KTD3 假設不需要）。
- **Execution profile:** 單一分支上的一組變更，不拆 PR。本 repo 不主動 commit，commit 與 push 的時點由使用者決定。
- **Who finishes:** 實作由 `ce-work` 或人工依 U1–U8 進行。既有軍師 CLAUDE.md 的規則文字替換與沙盤重啟由使用者親手執行（U8）。
- **Scope note:** 本文件自一個較大的需求拆出。背景預消化程序「主簿」另有獨立文件，不在本文件的範圍內，見 How This Work Fits Together。

---

## Product Contract

### Summary

軍師端新增「批次收件」入口，一次處理多份交接：逐份驗收後，每份交接有三種去向——收尾歸檔、停放待上線、留在信箱。
交接新增「待上線」狀態，由使用者在驗收 staging 結果後標記，沙盤獨立一欄呈現，依賴它的交接視同依賴已滿足。
上線完成後，使用者用同一個入口把待上線的交接整批歸檔。

### Problem Frame

一個需求常需要前端、後端、容器與 app 多個子專案一起配合。
使用者逐一放行各子專案的回覆後，會轉去盯尚未完成的子專案，已抵達的回覆就停在軍師端。
使用者知道這些回覆已經到了，所以缺的不是通知。

回頭收件時有兩段負擔。
第一段是重新進入每份交接的脈絡，這一段由「主簿」文件處理。
第二段是收尾的機械動作：`handoff done` 的入口一次只收一份交接，歸檔前的各項查核每份各跑一輪，份數一多就冗長。
歸檔腳本本身已支援一次傳入多份交接，但單份入口用不到這個能力。

另一個相關問題出在環境分層。
子專案做完 staging 測試後，是否上正式環境多半由主管決定。
handoff skill 的暫離回報指引把「合併、上線等」情境固定對應到 `status: partial`，子專案照此回覆後，沙盤把交接歸在子專案的「進行中」。
子專案的工作其實已經做完，剩下的是主管的決定，交接卻一直停在子專案手上收不掉。
上線之後，這些交接又得一份一份收尾。

### Key Decisions

- **待上線停放在軍師端，由使用者在驗收後標記。** staging 結果須經使用者驗收才能進停放區。(session-settled: user-directed — chosen over 回覆方在回覆的 status 自標新值、以及不加狀態只改指引: 回覆方自標會讓未經驗收的結果直接進停放區；只改指引則待確認欄會長期堆著收不掉的件。) Governs R9, R10, R15.
- **待上線即滿足依賴。** (session-settled: user-directed — chosen over 等歸檔才滿足、以及滿足但另外標示: 後續交接可以對著 staging 開發，否則整條線會卡在主管的上線決定。) Governs R13.
- **驗收判斷逐份進行，只合併機械動作。** 結案代表使用者驗收過回覆內容，批次化不得跳過這一步。(session-settled: user-approved — chosen over 整批一次確認: 整批確認等於把錯誤的回覆一起歸檔成已解決。) Governs R2, R3, R5.
- **上線後的批次歸檔不逐份重新驗收。** staging 階段已驗收過。(session-settled: user-approved — chosen over 上線後逐份再驗一輪: 重驗會把批次歸檔退回一份一份跑。) Governs R17.
- **待上線的交接收到新回覆時不自動回到待確認，由使用者手動退回。** 交接本體因此只需擴增一個狀態值，不必另外記錄驗收時看的是哪一份回覆。(session-settled: user-directed — chosen over 自動回退並在本體記錄驗收錨點: 新回覆已有既有的新件訊號提示，退回的出口已存在，自動回退只改變交接顯示在哪一欄。) Governs R14, R20.
- **待上線的交接有新回覆待看時，依賴維持滿足。** 它曾經驗收通過，依賴它的交接多半已在進行。(session-settled: user-directed — chosen over 撤回使依賴方回到等依賴、以及維持但另外標示: 追加的 staging 修正通常不推翻前提。) Governs R13.
- **停放待上線時只處理反向路由，來源 todo 與沉澱訊號留到上線歸檔時。** todo 的「已解決」對應功能真的上了正式環境。(session-settled: user-directed — chosen over 停放當下就收尾 todo: 主管否決上線時，todo 已被標成已解決。) Governs R5, R17.
- **待上線的交接離開子專案的待辦。** 使用者確認主管核准之後子專案通常沒有殘餘動作。(session-settled: user-directed — chosen over 在子專案端另列一欄待上線: 殘餘步驟不靠交接追蹤。) Governs R12, R15.
- **否決或擱置上線時，由使用者手動把交接退回待確認。** (session-settled: user-directed — chosen over 不另設出口、以及留給規劃階段決定: 待上線不應成為只進不出的狀態。) Governs R20.
- **軍師端的信箱查詢與 session 啟動摘要只新增待上線份數。** 這兩處目前沒有待確認計數，本次不新增。(session-settled: user-approved — chosen over 在這兩處新增待確認計數: 待確認的清單已在沙盤看板與原彙整頁，TUI 只放訊號。) Governs R12.
- **待上線的交接仍可被子專案回覆與上報。** 子專案上報時照舊被反問「是否其實是回覆」。(session-settled: user-approved — chosen over 把待上線排除在回覆與上報的反向重導之外: 追加 staging 修正的回覆是 R14 預期的正常路徑。) Governs R14.
- **批次收件不依賴主簿。** 主簿是試用性質，撤除時批次收件必須照常運作。Governs R2.
- **需求拆成兩份文件。** (session-settled: user-directed — chosen over 合成一份、以及只寫本份: 批次收件不必等主簿的新 ADR 審定，主簿試用失敗時也不受牽連。)

### Requirements

**批次收件入口**

- R1. 軍師端提供一個入口，一次接受多份交接進行收尾；使用者未指定時，入口列出可收件的交接供選取。
- R2. 入口逐份呈現驗收所需的內容——原交接的驗收標準、回覆內文、既有的回覆首句摘錄——由使用者逐份給出去向：收尾歸檔、停放待上線、留在信箱。
- R3. 入口不得替使用者預設任何一份交接的去向，也不提供「全部通過」的單一確認。
- R4. 某一份交接的去向為留在信箱時，其餘交接照常進行。
- R5. 收尾查核跨交接合併跑一輪，結果併成一張清單，每一筆標明所屬交接：去向為收尾歸檔的交接跑沉澱訊號、反向路由、來源 todo 三項；去向為停放待上線的交接在驗收當下只跑反向路由，其餘兩項留到上線後歸檔時（R17）。
- R6. 批次入口的查核規則與單份收尾相同，只改變呈現方式與執行次數；唯一的例外是去向為停放待上線時，逐項驗收查核不把「尚未在正式環境驗證」列為驗收缺口。
- R7. 歸檔沿用既有的批次歸檔能力，最後產出一道待確認的 commit 指令，不主動 commit。
- R8. 單份收尾的現行流程保留不動。

**待上線狀態**

- R9. 交接新增「待上線」狀態，意義為：接手方的工作已完成，使用者已驗收 staging 結果，交接等待上正式環境。
- R10. 待上線只能由軍師端使用者在驗收時標記，回覆方不得自標。
- R11. 待上線的交接留在信箱頂層不歸檔；標記後產出待確認的 commit 指令，使其回覆不再計入未 commit 新件。
- R12. 沙盤看板與原彙整頁以獨立一欄（一組）呈現待上線的交接，與待確認分開；軍師端的信箱查詢與 session 啟動摘要列出待上線份數；子專案端的信箱查詢與 session 啟動摘要不再把待上線的交接列入待辦。
- R13. 交接依賴判定把待上線視同依賴已滿足，沙盤、信箱查詢、session 啟動摘要三處的「可開工」判定一致；待上線的交接有新回覆待看時（R14），依賴維持滿足。
- R14. 待上線的交接收到新回覆時維持待上線；新回覆照既有的未 commit 新件訊號提示使用者，使用者看過後決定是否依 R20 退回待確認。
- R15. 回覆指引改為：工作已完成、只等上線時回 `status: submitted` 並標 `verify: needs-deploy`，內文寫明 staging 驗證結果與核准後若有的殘餘步驟；`partial` 只用於工作尚未完成。

**上線後批次歸檔**

- R16. handoff skill 的收尾入口可列出全部待上線的交接，按線別分組，由使用者勾選要歸檔的範圍。
- R17. 上線後歸檔不逐份重新驗收；入口對整批問一次上線結果，並對整批合併跑一輪來源 todo 與沉澱訊號查核，使用者確認後歸檔。
- R18. 使用者可以從批次中剔除個別交接，被剔除的交接維持待上線。
- R19. 既有以 `partial` 掛著、實際在等上線的交接不自動遷移；使用者可在批次收件中選取它們並標為待上線。
- R20. 使用者可以經同一個上線後入口把待上線的交接退回待確認；退回不改變其來源 todo 的狀態。

### Key Flows

- F1. 批次收件
  - **Trigger:** 使用者回到軍師 session，要收多份已抵達的回覆。
  - **Steps:** 入口列出可收件的交接；使用者選取；入口逐份呈現驗收內容，使用者逐份給出去向；入口依 R5 合併跑收尾查核並呈現一張清單；使用者處理清單上的行動項；入口標記待上線、歸檔其餘交接，產出一道待確認的 commit 指令。
  - **Outcome:** 驗收通過的交接已歸檔或停放，未通過的留在信箱，使用者只確認一次 commit。
  - **Covered by:** R1–R15, R19
- F2. 上線後批次歸檔
  - **Trigger:** 主管決定上線且正式環境已部署完成。
  - **Steps:** 入口列出全部待上線交接並按線別分組；使用者勾選本次上線涵蓋的交接；入口問一次上線結果，並合併跑來源 todo 與沉澱訊號查核；使用者確認，必要時剔除個別交接；入口歸檔勾選且未被剔除的交接，產出一道待確認的 commit 指令。
  - **Outcome:** 本次上線涵蓋的交接一次歸檔，被剔除者留在待上線。
  - **Covered by:** R7, R16–R18, R20

### Acceptance Examples

- AE1. **Covers R2, R4.** 使用者選取 a、b、c 三份交接；a 給「收尾歸檔」、b 給「停放待上線」、c 驗收不通過給「留在信箱」。結果 a 歸檔、b 標為待上線留在頂層、c 原狀不動，三者互不影響。
- AE2. **Covers R5.** a 與 c 的去向是收尾歸檔，b 的去向是停放待上線。a 的回覆含一項指向軍師的行動項，c 的來源 todo 尚未收尾，b 的回覆也含一項指向軍師的行動項且有來源 todo。合併清單列出 a 與 b 的行動項、c 的來源 todo，各自標明所屬交接；b 的來源 todo 不在清單上，維持未解決。
- AE3. **Covers R13.** 交接 B 宣告依賴交接 A。A 被標為待上線後，沙盤、信箱查詢與 session 啟動摘要都把 B 列為可開工。A 之後收到新回覆，B 仍列為可開工。
- AE4. **Covers R14, R20.** A 處於待上線，子專案追加一份 staging 修正的回覆。信箱提示列出這份新回覆，A 仍在待上線欄。使用者讀過後認為要重新驗收，把 A 退回待確認。
- AE5. **Covers R17, R18.** 待上線有 a、b、d 三份。使用者勾選三份並確認上線結果正常，但 d 上線後發現問題而剔除。結果 a、b 歸檔，兩者的來源 todo 在同一輪查核中收尾；d 維持待上線，來源 todo 維持未解決。
- AE6. **Covers R19.** 某份舊交接的最新回覆是 `partial`，內容寫明 staging 已測完等上線。使用者在批次收件中選取它並標為待上線，它從子專案的「進行中」移到待上線欄。
- AE7. **Covers R12, R15.** 子專案完成 staging 測試、等主管決定上線，回覆 `submitted` 並標 `needs-deploy`。該交接出現在軍師的待確認，子專案端此時列為已回覆待確認。使用者驗收並標為待上線後，子專案端的信箱查詢與 session 啟動摘要不再列出它。
- AE8. **Covers R6.** b 的回覆標 `needs-deploy`，使用者給的去向是停放待上線。逐項驗收查核不把「尚未在正式環境驗證」回報為缺口。
- AE9. **Covers R20.** 主管否決 d 的上線。使用者把 d 退回待確認，d 離開待上線欄，來源 todo 維持未解決，之後由使用者決定歸檔、另派交接或留著。

### Scope Boundaries

- 主簿與主簿摘要不在本文件範圍；沒有主簿時，R2 呈現的是回覆原文與既有的首句摘錄。
- 回覆的 `status` 值域不新增值；子專案端只改指引。
- 不自動判斷某份 `partial` 回覆是否其實在等上線；改標由使用者決定（R19）。
- 不追蹤主管的上線決定本身，也不記錄上線日期或版本；環境版本的記錄仍歸環境版本正本。
- 不做「一次上線等於一整條線」的假設；選取範圍一律由使用者勾選（R16）。
- 上報與申請的收件流程不變。
- 排程通知不做：使用者在放行回覆時已知回覆抵達，通知只會轉述已知之事。

<!-- ce-section: work-relationships -->
### How This Work Fits Together

本文件涵蓋「批次收件與待上線狀態」。以下的整體拆分是目前的理解，不是已承諾的路線圖。

- 主簿（背景無頭預消化）：`docs/plans/2026-12-16-1124-feat-tsuphoo-reply-digest-plan.md`
  - Depends on 本文件的批次收件：主簿摘要顯示在批次收件的逐份驗收段。
  - Can proceed independently of 待上線狀態。
  - 本文件 can proceed independently of 主簿：批次收件在沒有主簿時照常運作。
- 子專案端交接預讀：已延後。使用者表示子專案手動開工沒有問題，目前無對應負擔。

### Dependencies / Assumptions

- 已查證：`handoff done <slug>` 只接受單一 slug（`skills/handoff/SKILL.md:87`），逐項驗收、沉澱訊號、反向路由三項查核附掛在「讀最新回覆」的動作上逐份執行（`skills/handoff/SKILL.md:478-511`）；來源 todo 查核的腳本已可一次查多份（`skills/handoff/SKILL.md:515`）。
- 假設：主管核准上線之後，子專案通常沒有殘餘動作（合併分支、打版、建映像檔、跑 migration）。此為使用者對現況的陳述；個別交接有殘餘步驟時依 R15 寫在回覆內文，不靠交接狀態追蹤。
- 風險：使用者把待上線交接的新回覆 commit 掉卻沒有重新驗收時，該交接留在待上線且持續滿足依賴，沒有其他訊號提醒。此為 R14 採手動退回所接受的代價。
- 依賴：歸檔腳本已支援多份交接並列傳入（已查證，`skills/handoff/SKILL.md:588`）。
- 依賴：`verify: needs-deploy` 已是回覆的既有選填標注（已查證，`skills/handoff/SKILL.md:701`）。

### ADR Candidates

- **候選：ADR 021 交接本體狀態值域擴充（待上線）。** 候選全文由 U1 產出，以下是它的依據分層。
  - Observation：交接本體現有狀態為 `open`、`in-progress` 與 `done`，唯一明文在 `skills/handoff/SKILL.md:734`，沒有機械檢查。
  - Observation：分類只讀最新回覆的 `status`，不讀本體狀態（`skills/kunsu-dashboard/app/subrepo_status.py:452-463`）；依賴圖只讀本體狀態，不讀回覆（`skills/kunsu-dashboard/app/handoff_graph.py:367`）。
  - Observation：ADR 016 Decision 2 規定生命週期欄位「不進掃描、tripwire、分類等任何比對邏輯」；其修訂註記只開放依賴推導讀取 `status`。ADR 016 本身仍是 `proposed`。
  - Observation：頂層交接本體的原地修改一律判為 tripwire（`skills/kunsu-inbox/scripts/scan-replies.sh:153-158`）。更正交接的 `corrected_by` 已有同形先例，做法是約束修改與 commit 之間不執行信箱查詢，不新增豁免（`skills/handoff/SKILL.md:299-301`）。
  - Observation：ADR 018 的 pathspec 只有兩形，都以搬移為前提；歷史夾帶偵測以 commit 訊息前綴區分歸檔與非歸檔（`skills/kunsu-inbox/scripts/scan-replies.sh:257,324,341`）。
  - Observation：看板計畫的 Stop condition 規定更動三分類規則須停下回報（`docs/plans/2026-10-02-1327-feat-dashboard-kanban-board-plan.md:19-20`）。
  - Hypothesis：本體狀態為待上線時，分類以本體狀態為準，蓋過最新回覆的 `status`（R19 的 `partial` 改標因此成立）；這是本體 `status` 第一次進入分類。
  - Hypothesis：待上線標記與退回沿用 `corrected_by` 的連續執行約束即可收斂，不需要新的 tripwire 豁免形狀。
  - Recommendation：ADR 021 明文修訂三處既有立場——ADR 016 Decision 2（本體 `status` 可供分類讀取）、ADR 018（新增「原地修改」的 pathspec 形狀與兩個非歸檔訊息前綴）、看板計畫的分類零改動條件（本次為有意識的規格變動）。
  - Questions：已於 ADR 021 審定時定案——狀態值採 `awaiting-release`、ADR 016 一併審定、停放 commit 不豁免批次回覆提醒；待上線是否適用於不涉及部署環境的專案群留在 ADR 021 的開放問題。

### Outstanding Questions

**Deferred to Implementation**

- 批次收件與上線後歸檔的口語觸發詞清單。規則見 U6：帶交接語境、不收裸詞、做負向場景驗證。
- 四組看板主題各自的待上線欄色票數值（U4）。
- 既有軍師的規則文字替換是否走一次遷移波次，由使用者在 U8 完成後決定。

### Sources

- `skills/handoff/SKILL.md:434` — 暫離回報把「合併、上線等」固定對應 `partial`。
- `skills/handoff/SKILL.md:461` — done 子指令現行步驟。
- `skills/handoff/SKILL.md:588` — 歸檔腳本的多份並列傳入。
- `skills/handoff/SKILL.md:701` — 回覆 `status` 值域與 `verify` 選填欄位。
- `skills/kunsu-dashboard/app/board_model.py` — 看板的卡片歸屬規則。
- `skills/kunsu-dashboard/app/handoff_graph.py` — 依賴圖推導，三消費端的單一來源。
- `docs/adr/2026-08-13-adr-candidate-014-sessionstart-hook-activation.md:42` — 通知哨兵的否決理由，本文件不做排程通知的依據。
- `docs/adr/2026-08-14-adr-candidate-016-lifecycle-metadata-boundary.md:24` — 生命週期欄位不進分類的判準，ADR 021 修訂的對象。
- `docs/adr/2026-08-31-adr-candidate-018-commit-declared-scope-contract.md:48` — pathspec 兩形與訊息前綴白名單。
- `docs/history/development-log.md:82` — 純文字規則 139 次產檔零喚起，R15 掛在腳本輸出的依據。
- `docs/solutions/workflow-issues/handoff-done-closure-gap.md` — 多副本定型文字改一漏一的歷史與字面禁令掃蕩做法。
- `docs/solutions/best-practices/git-porcelain-scan-script-pitfalls.md` — 歸檔腳本須沿用的 porcelain 讀取防護。

---

## Planning Contract

Product Contract preservation：Product Contract 的 R、F、AE 編號與意義保留。規劃對話中經使用者確認的改動有三處：R12 改為「軍師端的信箱查詢與 session 啟動摘要列出待上線份數」；R16 與 R20 的「同一個入口」明確為 handoff skill 的收尾入口；Key Decisions 新增兩項。

### Key Technical Decisions

- KTD1. **入口掛在 handoff skill：`handoff done` 接受零或多份 slug，另加 `handoff release` 子指令。** `done` 零參數時列出可收件的交接供選取，傳入一份時行為與現行相同（R8）。`release` 承接上線後批次歸檔與退回待確認（R16–R18、R20）。不掛在 kunsu-inbox：它是唯讀掃描，寫入型動作會破壞這個角色。Cites R1, R8, R16, R20.
- KTD2. **狀態值為 `awaiting-release`，退回時寫回 `open`。** 全小寫 kebab-case，與 `verify` 建議代碼的風格一致；顯示端一律顯示「待上線」。讀端比對前先去空白並轉小寫。命名在 ADR 021 候選中由使用者定案。(session-settled: user-directed — chosen over 自動回退並在本體記錄驗收錨點: 只擴增一個狀態值，不新增欄位。) Cites R9, R14, R20.
- KTD3. **不新增 tripwire 豁免形狀，沿用連續執行約束。** 停放與退回的本體修改集中在最後一步由腳本執行，修改到 commit 之間不執行 kunsu-inbox。先例是更正交接的 `corrected_by`（`skills/handoff/SKILL.md:299-301`）。取消 commit 時頂層本體的 ` M` 會觸發 tripwire，屬預期訊號，以補 commit 收斂。Cites R11.
- KTD4. **混合去向時一次確認、兩個 commit。** 歸檔 commit 維持 `docs: 歸檔交接 …`；停放 commit 用 `docs: 停放待上線 <檔名>…`，退回 commit 用 `docs: 退回待確認 <檔名>…`。腳本在同一行以 `&&` 串接，順序固定為停放、退回、歸檔。合成單一 commit 行不通：停放的交接會把它的未 commit 回覆帶進 commit，訊息以 `docs: 歸檔` 開頭即觸發 `SMUGGLED_REPLY`，改用其他開頭則因含 `archive/` 新增觸發 `MISDECLARED_ARCHIVE_ADD`（`skills/kunsu-inbox/scripts/scan-replies.sh:288,324`）。R7 的「一道待確認的 commit 指令」因此落實為一行指令、一次確認。Cites R7, R11.
- KTD5. **延伸 `archive-handoff.sh`，不寫第四支同構腳本。** 新增可重複的 `--park <檔名>` 與 `--unpark <檔名>` 旗標，與位置參數的歸檔對象可同場並列；一次呼叫完成全部修改與暫存，stdout 只印一行指令。停放的 pathspec 為「原地修改」形：tracked 本體列一次，該交接尚未 commit 的頂層回覆各列一次。沿用既有防護：`pwd -P`、`-c core.quotepath=false`、`git cat-file -e HEAD:` 判定 tracked、僅具體路徑 `git add`、bash 3.2 相容。三支歸檔腳本的同構複製體債不在本次收斂（CLAUDE.md 開發狀態已列）。Cites R7, R11, R20.
- KTD6. **停放 commit 不豁免 `BATCH_REPLY_ADD` 提醒。** 停放一次帶入 6 份以上頂層回覆時，下一輪掃描照常印一次提醒，屬 advisory；`scan-replies.sh` 零改動。(session-settled: user-directed — chosen over 對 `docs: 停放待上線` 開頭的訊息略過提醒: 不為 advisory 提醒改掃描腳本，也不開一個可被借用的豁免前綴。) Cites R11.
- KTD7. **依賴圖另立「依賴已滿足」謂詞，`is_done` 不動。** `HandoffNode.is_done` 目前同時用於依賴滿足、推導態排除、循環剪枝、archive 異常與看板的「頂層 done 未歸檔」異常（`skills/kunsu-dashboard/app/handoff_graph.py:323,360,367,376`、`board_model.py:289-293`）。新謂詞在本體為 `done` 或 `awaiting-release` 時成立，只替換依賴滿足（`:367`）與循環剪枝（`:376`）兩處。待上線節點另外排除在推導態之外（`:360`），不列為可開工或等依賴。狀態常數定義在 `handoff_graph.py`，其他模組匯入它，不另寫字面。Cites R13.
- KTD8. **分類在 `subrepo_status.py` 讀本體狀態，新增第四個清單。** 本體為 `awaiting-release` 的交接不論最新回覆為何，一律進 `awaiting_release` 清單，不進既有三分類。看板模型把這個清單計入已分類集合，避免被「回覆自標 done」的補判誤列異常（`board_model.py:319-335`）。kunsu-inbox 4a 是這段規則的鏡像，同步修改。Cites R12, R19.
- KTD9. **待上線卡片放軍師泳道的第五欄。** 欄鍵 `release`、標籤「待上線」，排在「待驗收」之後。持球者是軍師：等的是上線決定，子專案沒有動作。四組主題各補一組欄首與格子色票。Cites R12.
- KTD10. **軍師端的待上線份數由依賴圖 CLI 提供。** `handoff-graph.py` 新增 `PARKED:<檔名>\t<線別>` 輸出行，kunsu-inbox 4b 據此印一行「待上線 N 份」；`session_hook.py` 直接讀依賴圖模組的節點狀態。兩處都不自行掃檔。建圖失敗時只降級這一行。Cites R12.
- KTD11. **R15 的指引掛在腳本輸出，不只改 skill 文字。** `new-handoff-reply.sh` 每次產檔都在 stderr 印一行指路；腳本產檔時 `status` 一律是 `submitted`（`skills/handoff/scripts/new-handoff-reply.sh:137`），回覆方之後才改值，所以提示不能依 `status` 分支。交接檔內嵌的「回覆方式」段（`new-handoff.sh` 產生）與 SKILL 範例段逐字同步。已派發的舊交接內嵌的是舊文字，不可修改，只能靠回覆腳本的提示與 skill 觸及；這個前提寫入開發日誌的觀察項。依據：純文字規則 139 次產檔零喚起，腳本 stderr 14 次全數生效（`docs/history/development-log.md:82`）。Cites R15.
- KTD12. **`verify` 標籤文案不改，只改兩處下一步提示。** 「需上線測試」維持原樣。原彙整頁的提示（`skills/kunsu-dashboard/app/main.py:386`）與 done 逐項驗收查核的範例句（`skills/handoff/SKILL.md:481-482`）改為區分兩種情況：staging 已驗完只等上線時，驗收後停放待上線；其餘情況等部署後驗收。Cites R6, R15.
- KTD13. **不寫入任何既有軍師。** 範本改動只影響新建的軍師。既有軍師 CLAUDE.md 寫著本體狀態只在收尾時修改，與待上線衝突；本次提供舊句到新句的對照，由使用者在各軍師套用，`scripts/consistency-check.sh` 的 H 項對未套用的軍師發 WARN。Cites R9, R10.

### High-Level Technical Design

交接本體狀態的轉移。虛線以外的轉移都由軍師端使用者經 handoff skill 觸發。

```mermaid
stateDiagram-v2
    direction TB
    [*] --> open: handoff add
    open --> awaiting_release: handoff done（去向：停放待上線）
    awaiting_release --> open: handoff release（退回待確認）
    awaiting_release --> done: handoff release（上線後歸檔）
    open --> done: handoff done（去向：收尾歸檔）
    done --> [*]: 搬入 archive/
```

各消費端讀取本體狀態的路徑。

```mermaid
flowchart TB
    body[交接本體 frontmatter status] --> dg[handoff_graph.py<br/>狀態常數與依賴滿足謂詞]
    body --> cls[subrepo_status.py<br/>awaiting_release 清單]
    dg --> cli[handoff-graph.py CLI<br/>DEP 與 PARKED 行]
    dg --> hook[session_hook.py]
    cls --> hook
    cls --> board[board_model.py 第五欄]
    cls --> overview[main.py 原彙整頁]
    dg --> board
    cli --> inbox4b[kunsu-inbox 4b 軍師模式]
    body --> inbox4a[kunsu-inbox 4a 子專案模式<br/>讀 status 欄後排除]
```

批次收件的步驟順序（F1）。查核結果在執行前合併呈現一次，所有寫入集中在最後一段。

```mermaid
flowchart TB
    a[選取交接] --> b[逐份：讀本體與全部回覆、逐項驗收查核、使用者給去向]
    b --> c[合併清單：反向路由命中、來源 todo 候選、沉澱訊號<br/>每筆標明所屬交接]
    c --> d[使用者處理行動項、選定要收尾的 todo]
    d --> e[連續執行：todo 收尾 → archive-handoff.sh 一次呼叫]
    e --> f[修正引用、回報、斷言自查一句、確認 commit]
```

### System-Wide Impact

- **分類首次讀本體狀態。** 連動面為 `subrepo_status.py`、kunsu-inbox 4a、`session_hook.py`、`board_model.py`、`main.py` 的原彙整頁。這觸發看板計畫的 Stop condition，本次為有意識的規格變動，由 ADR 021 記錄。
- **commit 宣告範圍契約多一形。** 定型指令的副本在 handoff SKILL、範本、歸檔腳本 stdout 與既有軍師 CLAUDE.md；`scripts/consistency-check.sh` 的 I 項比對前三者。
- **Agent 對應。** Codex 沒有原生阻塞式確認，逐份去向以文字回合詢問，最後的確認 commit 沿用既有規範（同意只在緊接的下一回合有效）。SKILL 內文一律以能力名書寫，不出現 Claude 專屬字面（consistency-check L 項）。
- **版號。** handoff 升 0.25.0，kunsu-inbox 升 0.16.0，kunsu-init 隨範本改動升 0.11.1。handoff 版號鏈三處同步（consistency-check A 項）。

### Risks

| 風險 | 緩解 |
|---|---|
| 使用者取消確認 commit，頂層本體留下 ` M`，之後每次信箱查詢都因 tripwire 中止 | 取消時印出可手動執行的完整指令，並明示 tripwire 屬預期（比照更正交接）；U2 測試涵蓋「停放後未 commit 時掃描報 tripwire、commit 後歸零」 |
| 使用者把待上線交接的新回覆 commit 掉卻沒重新驗收 | 產品已接受的代價（Dependencies / Assumptions）；不在本次處理 |
| 值域與回覆指引的副本改一漏一 | U7 新增本體值域檢查項，C 項與 K 項以實跑比對定型文字 |
| R15 對已派發的舊交接觸及率低 | 回覆腳本 stderr 提示；開發日誌列觀察項：新回覆中寫明只等上線卻仍標 `partial` 的比例 |
| 沙盤是常駐程序，改完程式不重啟看不到第五欄 | U8 的部署演練含 `launchctl kickstart -k` |

### Sequencing

U1 先做並停下等審定。審定後 U2 與 U3 可並行；U4、U5 依賴 U3；U6 依賴 U2；U7 依賴 U3–U6；U8 最後。

---

## Implementation Units

### U1. ADR 021 候選

- **Goal:** 產出 ADR 021 候選供使用者審定，記錄本體狀態值域擴充與對三處既有立場的修訂。
- **Requirements:** R9, R10, R13, R14, R20；KTD2, KTD3, KTD4, KTD6
- **Dependencies:** 無
- **Files:** `docs/adr/2026-12-16-adr-candidate-021-handoff-awaiting-release-status.md`（新增）
- **Approach:** 依 ADR 018 的檔案結構撰寫（frontmatter `status: proposed`、Context、Decision（提案）、威脅模型、開放問題、Consequences、Alternatives considered）。Decision 至少涵蓋：狀態值與標記權限只在軍師端的理由；待上線即滿足依賴的理由；修訂 ADR 016 Decision 2；ADR 018 新增「原地修改」pathspec 形與兩個非歸檔訊息前綴；看板計畫分類零改動條件的有意識變動；不新增 tripwire 豁免形狀。Alternatives 記錄被否決的三案：回覆方自標、自動回退加驗收錨點、為原地修改新增豁免形狀。開放問題照 ADR Candidates 的 Questions 列出。observation、hypothesis、recommendation、questions 分開陳述，推斷標明為推斷。
- **Test scenarios:** Test expectation: none -- 純文件。
- **Verification:** 檔名與 frontmatter 符合 `docs/adr/` 既有慣例；候選交使用者審定後才進入 U2。

### U2. 歸檔腳本的停放與退回

- **Goal:** `archive-handoff.sh` 能在一次呼叫中停放、退回、歸檔多份交接，印出一行以 `&&` 串接的待確認 commit 指令。
- **Requirements:** R7, R11, R20；KTD4, KTD5, KTD6
- **Dependencies:** U1 審定
- **Files:** `skills/handoff/scripts/archive-handoff.sh`、`skills/handoff/tests/test_archive_handoff.py`（新增）、`skills/handoff/tests/conftest.py`（新增）
- **Approach:** `status` 寫入值由寫死的 `done`（`archive-handoff.sh:275`）改為依模式決定。`--park` 把本體改為 `awaiting-release`、暫存本體與該交接尚未 commit 的頂層回覆，不搬移。`--unpark` 把本體改回 `open`、只暫存本體；對象不是待上線時報錯中止。同一份交接同時出現在兩種模式時報錯中止。todo 聚合只跟著歸檔 commit，停放與退回的 commit 不帶 todo。測試以 pytest 在暫存 git repo 實跑腳本；測試環境把 `KUNSU_SCAN_STATS_FILE` 指到暫存檔，避免寫入使用者的統計檔。
- **Patterns to follow:** 既有的逐份執行順序與 pathspec 聚合（`archive-handoff.sh:257-325`）；實跑掃描腳本的 git fixture（`skills/kunsu-dashboard/tests/test_kunsu_scan.py:265`）。
- **Test scenarios:**
  - 停放一份 tracked 本體、其回覆為 untracked：本體 `status` 變為 `awaiting-release`、檔案仍在頂層；印出的指令訊息以 `docs: 停放待上線` 開頭，pathspec 恰為本體與該回覆。
  - Covers AE1. 混合去向：一份歸檔、一份停放。stdout 只有一行，含兩個以 `&&` 串接的 `git commit`，停放在前；執行該行後 `git status --porcelain docs/handoffs` 為空。
  - 停放（帶入 5 份以內頂層回覆）並 commit 後執行 `scan-replies.sh` 兩輪：沒有 tripwire、沒有任何 `HISTORY_WARN`。
  - 停放後未 commit 時執行 `scan-replies.sh`：報 tripwire；commit 後歸零。
  - Covers AE9. 退回一份待上線交接：本體 `status` 變為 `open`，訊息以 `docs: 退回待確認` 開頭，pathspec 只有本體。
  - 對非待上線的交接 `--unpark`：非零結束、不修改任何檔案。
  - Covers AE5. 歸檔一份待上線交接（回覆皆已 commit）：本體 `status` 為 `done`，本體與回覆成對列出來源與目的地。
  - 檔名含中文與空白的交接可停放（`core.quotepath=false`）。
  - 現行只傳位置參數的呼叫，輸出與改動前相同（R8 的回歸）。
- **Verification:** 新測試全數通過；`scripts/consistency-check.sh` 的 I、J 項維持 PASS。

### U3. 依賴圖的待上線語意

- **Goal:** 依賴圖把待上線視同依賴已滿足，並對外提供待上線節點清單。
- **Requirements:** R13；KTD2, KTD7, KTD10
- **Dependencies:** U1 審定
- **Files:** `skills/kunsu-dashboard/app/handoff_graph.py`、`skills/kunsu-dashboard/app/handoff_graph_html.py`、`skills/kunsu-inbox/scripts/handoff-graph.py`、`skills/kunsu-dashboard/tests/test_handoff_graph.py`、`skills/kunsu-dashboard/tests/test_handoff_graph_html.py`、`skills/kunsu-inbox/tests/test_handoff_graph_cli.py`
- **Approach:** 依 KTD7 新增狀態常數與謂詞。archive 內的待上線節點照舊列為「已歸檔未標 done」異常。SVG 圖把待上線節點比照 done 上游處理：只在它是活節點的直接上游時畫出，節點文字顯示「待上線」並用獨立樣式。`HandoffNode` 目前沒有線別欄位，新增 `series`（預設空值），讀取與正規化比照 `subrepo_status.py`。CLI 依 KTD10 新增 `PARKED:` 行，`--role` 過濾收件角色。模組檔頭與 docstring 中「依賴滿足＝`status: done`」的敘述同步改寫（`handoff_graph.py:17,42`）。
- **Test scenarios:**
  - Covers AE3. B 依賴 A，A 為 `awaiting-release`：B 的推導態為可開工，A 不在推導態內。
  - A 為 `awaiting-release` 且有新增的未 commit 回覆：B 仍為可開工（依賴圖不讀回覆）。
  - `status: Awaiting-Release ` 這類大小寫與空白變體視同待上線。
  - 待上線節點不被列為「頂層 done 未歸檔」。
  - archive 內 `status: awaiting-release` 的本體列為異常。
  - 循環中有一個節點為待上線：該循環不再回報。
  - CLI：頂層有兩份待上線時印兩行 `PARKED:` 且各帶線別（無線別者該欄為空），`--role` 只印收件角色相符者；沒有待上線時不印。
  - SVG：待上線上游節點帶「待上線」標籤，樣式與 done 節點不同。
- **Verification:** 既有 `test_handoff_graph.py` 的「頂層 done 中間態算滿足」等案例不變且通過。

### U4. 分類、看板與原彙整頁

- **Goal:** 待上線的交接離開既有三分類，在看板第五欄與原彙整頁的獨立一組呈現。
- **Requirements:** R12, R19；KTD8, KTD9, KTD12
- **Dependencies:** U3
- **Files:** `skills/kunsu-dashboard/app/subrepo_status.py`、`skills/kunsu-dashboard/app/board_model.py`、`skills/kunsu-dashboard/app/board_html.py`、`skills/kunsu-dashboard/app/main.py`、`skills/kunsu-dashboard/tests/test_subrepo_status.py`、`skills/kunsu-dashboard/tests/test_board_model.py`、`skills/kunsu-dashboard/tests/test_board_html.py`、`skills/kunsu-dashboard/tests/test_main.py`
- **Approach:** `subrepo_status.py` 在讀本體 frontmatter 時多取 `status`，依 KTD8 分流。`SubrepoStatusResult` 的新清單給預設值，維持 frozen dataclass 的相容。`board_model.py` 新增欄鍵與歸屬規則，並把新清單計入已分類集合。`board_html.py` 的格線由四欄改五欄（`:148,258-259`），四組主題各補色票；全文頁的依賴區塊對本體為待上線的依賴顯示「待上線」，不顯示「未完成」（`:583`）。`main.py` 的原彙整頁新增「待上線」一組與彙總計數，並依 KTD12 改寫 `:386` 的提示。測試輔助 `make_handoff` 的本體 `status` 改為可傳參數。新測試不重新匯入 `app.main`（既有教訓：重新匯入會使 monkeypatch 失效並跑真實掃描）。
- **Patterns to follow:** `top_done` 以本體狀態蓋過回覆分類的寫法（`board_model.py:288-312`）。
- **Test scenarios:**
  - Covers AE6. 本體 `awaiting-release`、最新回覆 `partial`：進 `awaiting_release`，不在 `partial_done`。
  - Covers AE7. 本體 `awaiting-release`、最新回覆 `submitted`：進 `awaiting_release`，不在 `awaiting_confirm`。
  - 本體 `awaiting-release`、沒有任何回覆：進 `awaiting_release`，不在 `not_picked_up`。
  - Covers AE4. 本體 `awaiting-release` 且頂層新增一份未 commit 的回覆：分類仍在 `awaiting_release`；`scan-replies.sh` 對該回覆輸出 `NEW_REPLY`、不報 tripwire。
  - 本體 `open` 的既有三分類結果與改動前相同。
  - 看板：待上線卡片落在軍師泳道的 `release` 欄；不被計入「回覆自標 done」異常。
  - 看板 HTML：欄首出現 `data-col="release"` 與「待上線」；四組主題的 CSS 都含該欄的色票變數。
  - 原彙整頁：待上線交接出現在獨立一組，待確認計數不含它。
  - 全文頁：依賴的交接為待上線時，依賴區塊顯示「待上線」。
- **Verification:** dashboard 測試全數通過；以開發埠啟動沙盤後，用瀏覽器確認四組主題下第五欄可讀、窄螢幕版面不破。

### U5. 信箱查詢與 session 啟動摘要

- **Goal:** 子專案端不再列出待上線的交接，軍師端多一行待上線份數。
- **Requirements:** R12, R13；KTD8, KTD10
- **Dependencies:** U3, U4
- **Files:** `skills/kunsu-inbox/scripts/session_hook.py`、`skills/kunsu-inbox/SKILL.md`、`skills/kunsu-inbox/tests/test_session_hook.py`
- **Approach:** `session_hook.py` 的子專案段沿用分類模組，待上線自然不在三段內；軍師段在依賴圖異常行之後加一行「待上線 N 份」，N 為零時不印。kunsu-inbox SKILL 的 4a-2 多讀本體 `status` 欄，4a-3 分類表加一列「本體為 `awaiting-release` → 不列出」；4b-1b 讀 `PARKED:` 行，正常輸出加一行份數並指向沙盤看板。4a-3b 中「全部直接依賴的本體 `status: done`」的敘述（`:199`）改為引用新判準。frontmatter 版號升 0.16.0。
- **Test scenarios:**
  - Covers AE7. 子專案模式：to 為本角色的交接本體為 `awaiting-release` 時，hook 輸出不含該檔名；其餘交接照常列出。
  - 軍師模式：頂層有兩份待上線時輸出含「待上線 2 份」；零份時沒有這一行。
  - 軍師模式建圖失敗：只少這一行，新回覆、新申請、新上報照常輸出。
  - Covers AE3. 子專案模式：依賴待上線交接的那一份，行尾依賴後綴為可開工。
- **Verification:** kunsu-inbox 測試全數通過；`scripts/consistency-check.sh` 的 E、L、M 項維持 PASS。

### U6. handoff skill：批次收件、上線後歸檔與回覆指引

- **Goal:** handoff SKILL 描述批次收件與 `release` 兩條流程、本體新值域與新的回覆指引；產檔腳本的定型文字同步。
- **Requirements:** R1–R8, R10, R15–R20；KTD1, KTD2, KTD3, KTD4, KTD11, KTD12
- **Dependencies:** U2
- **Files:** `skills/handoff/SKILL.md`、`skills/handoff/scripts/new-handoff.sh`、`skills/handoff/scripts/new-handoff-reply.sh`、`skills/kunsu-inbox/SKILL.md`（依賴聲明的 handoff 版號）、`CLAUDE.md`（專案結構的 handoff 版號行）
- **Approach:**
  - 指令格式段與 description：`handoff done [<slug>…]`、`handoff release`。口語觸發詞帶交接語境，不收「收件」「停放」這類裸詞。
  - `done` 多份流程照 High-Level Technical Design 的第三張圖改寫。零參數時列出頂層有至少一份回覆、本體不是 `done` 也不是待上線的交接，標最新回覆的 `status` 與 `verify`。選取沿用步驟 3 的慣例：4 筆以內複選、超過改數字清單。
  - 逐份驗收：每份通讀自己的全部回覆。去向三選一，選項不標示建議項，不提供全部通過（R3）。去向為停放且最新回覆標 `needs-deploy` 時，逐項驗收查核不把「尚未在正式環境驗證」列為缺口；這個例外寫成條件式，其他情況照舊（R6）。
  - 合併清單：反向路由的命中在這一張清單上回報，不等到最後；清單出現在任何寫入之前，行動項不會隨歸檔消失。停放的交接只列反向路由（R5）。來源 todo 以一次 `--precheck` 查全部歸檔去向的交接；停放的交接不傳入。
  - 連續執行約束涵蓋 todo 收尾到確認 commit。歸檔、停放一次呼叫 `archive-handoff.sh`。斷言自查整輪一句。
  - `release` 流程：先問要做的動作（上線後歸檔、退回待確認）；列出待上線交接並按 `series` 分組，無線別者歸一組；以 `git status --porcelain` 檢查每份是否有尚未 commit 的頂層回覆，有則在清單上標示，使用者勾選它歸檔時先呈現該回覆，由使用者決定照常歸檔、退回待確認或剔除——歸檔腳本會把未 commit 的回覆一併搬進 `archive/`，掃描對 `archive/` 靜默，不先呈現就等於把未讀回覆歸檔成已處理（R14）；歸檔路徑對整批問一次上線結果，使用者可剔除個別交接；合併跑來源 todo 與沉澱訊號後執行。退回路徑不動 todo。
  - 值域段（`:734-738`）加入 `awaiting-release` 與標記權限；description 與內文中「唯一例外：done 收尾時更新本體 status」的句子逐句改寫（`:8-9,38-42,595-596,729-732`）。確認 commit 的訊息表格加兩列，pathspec 段加「原地修改」形。
  - 回覆指引：範例段長句（`:701`）與 `new-handoff.sh:211` 逐字同步改寫。暫離回報小節（`:434-436`）明文區分——接手方還有未完成的工作用 `partial`；工作已完成、只等上線決定用 `submitted` 加 `verify: needs-deploy`。`new-handoff-reply.sh` 依 KTD11 加一行無條件的 stderr 提示，與既有的修改檔案清單提示同形（`:152`），含反引號的定型行用單引號 `printf`；`scripts/consistency-check.sh` 的 K 項實跑 fixture 一併比對這一行。
  - 版號升 0.25.0，三處同步。
- **Test scenarios:** Test expectation: none -- skill 指令文件與定型文字，由 `scripts/consistency-check.sh` 的 A、C、K、L、M 項與 U2 的腳本測試把關。另做一輪人工演練：在暫存軍師 repo 以三份交接走 AE1 與 AE2，以兩份待上線走 AE5 與 AE9；以一份標 `needs-deploy` 的回覆走去向為停放，確認逐項驗收不列「尚未在正式環境驗證」（AE8）；對一份待上線交接追加未 commit 的回覆後執行 `release`，確認清單標示該回覆且歸檔前先呈現（AE4）；Codex 路徑以文字回合走一次 AE1。
- **Verification:** `scripts/consistency-check.sh` 全數 PASS；`new-handoff-reply.sh` 實跑時 stderr 出現指路行；人工演練的各驗收例都得到預期結果。

### U7. 範本、值域副本與一致性檢查

- **Goal:** 新建軍師的範本與種子文件反映新值域與新指引；本體值域有機械檢查。
- **Requirements:** R9, R10, R15；KTD13
- **Dependencies:** U3, U4, U5, U6
- **Files:** `skills/kunsu-init/assets/templates/kunsu-claude.md`、`skills/kunsu-init/assets/templates/kunsu-concepts.md`、`skills/kunsu-init/assets/solutions/conventions/cross-repo-handoff-reply-inbox-convention.md`、`skills/kunsu-init/SKILL.md`（版號）、`scripts/consistency-check.sh`
- **Approach:** 範本中把本體 `status` 的修改綁在 done 收尾上的句子逐句改寫（`kunsu-claude.md:11,51,80`、`kunsu-concepts.md:14,20,23`），先以 `grep -n "不再編輯\|不回頭修改"` 掃出同型句再逐句判斷對象。工作流程第 7 步補批次收件與停放的指路。回覆值域說明（`kunsu-claude.md:95`、種子文件 `:57-64`）補 R15 的區分。`scripts/consistency-check.sh` 新增一項，核對 handoff SKILL 值域段、歸檔腳本、依賴圖常數、範本四處都含 `awaiting-release`，且 SKILL 值域行四值齊全；I 項納入兩個新訊息前綴；E 項納入 `awaiting_release` 與「待上線」；H 項加一個錨點，對規則文字仍是舊句的既有軍師發 WARN。腳本檔頭的檢查項清單同步補條目。
- **Test scenarios:**
  - `scripts/consistency-check.sh` 在完成的工作樹上全數 PASS。
  - 把歸檔腳本中的 `awaiting-release` 暫時改成別的字面：新檢查項 FAIL。
  - 把 `new-handoff.sh` 的值域長句改一個字：C 項 FAIL。
- **Verification:** 上述三個情境的結果符合預期，暫時的改動已還原。

### U8. 母體文件與部署演練

- **Goal:** 母體文件記錄新概念與新流程，部署後的沙盤與 hook 行為經實際確認。
- **Requirements:** R9–R20（文件面）；KTD13
- **Dependencies:** U2–U7
- **Files:** `CONCEPTS.md`、`CLAUDE.md`、`docs/README.md`、`docs/playbooks/end-to-end-workflow.md`、`docs/playbooks/dashboard.md`、`docs/history/development-log.md`
- **Approach:** `CONCEPTS.md` 新增「批次收件」「待上線」詞條，並改寫受影響的既有詞條：交接文件的例外範圍、交接依賴圖的滿足判準、暫離回報、持球者、授權歸檔（`:63,67,84,113,118-119`）。`CLAUDE.md` 的專案結構行與 ADR 清單更新；ADR 021 的狀態照其 frontmatter 書寫。playbook 補批次收件、停放、上線後歸檔的操作段，以及既有軍師的規則文字對照（舊句、新句、套用方式）。開發日誌追加一條，含觀察項：R15 的喚起率與觀察方式。部署演練：`install.sh` 後重啟沙盤，確認第五欄與 hook 的待上線行。
- **Test scenarios:** Test expectation: none -- 文件與部署確認。
- **Verification:** `scripts/consistency-check.sh` 全數 PASS（A 項版號鏈、H 項對既有軍師的 WARN 如預期出現）；部署後在一個既有軍師實際停放一份交接並 commit，沙盤第五欄出現該卡片，子專案 session 的啟動摘要不再列出它。

---

## Verification Contract

| 關卡 | 指令或做法 | 適用 |
|---|---|---|
| Python 測試 | `python3 -m pytest skills/kunsu-dashboard/tests skills/kunsu-inbox/tests skills/handoff/tests -q` | U2–U5；2026-12-16 改動前前兩個目錄為 374 passed |
| 一致性檢查 | `bash scripts/consistency-check.sh`，結束碼 0，WARN 僅限 H 項的既有軍師 | U5–U8 |
| 回覆腳本提示 | 在暫存 repo 實跑 `new-handoff-reply.sh`，stderr 含 R15 的指路行（consistency-check K 項） | U6 |
| 掃描零異常 | U2 測試中「停放（5 份以內回覆）並 commit 後 `scan-replies.sh` 不報 tripwire 與 `HISTORY_WARN`」 | U2 |
| 人工演練 | 暫存軍師 repo 走 AE1、AE2、AE4、AE5、AE8、AE9；Codex 文字回合走一次 AE1 | U6 |
| 沙盤畫面 | 開發埠啟動後以瀏覽器檢視四組主題的看板與原彙整頁 | U4 |
| 部署確認 | `install.sh` 後 `launchctl kickstart -k` 重啟常駐沙盤，再檢視看板與 session 啟動摘要 | U8 |

測試需要本機 `python3` 具備 PyYAML、fastapi 與 markdown-it-py；repo 沒有 `pyproject.toml`。

---

## Definition of Done

**整體**

- R1–R20 各有對應的實作，AE1–AE9 各由一條測試情境或人工演練涵蓋。
- ADR 021 經使用者審定，frontmatter 狀態與 `CLAUDE.md` 的 ADR 清單一致。
- Verification Contract 的七個關卡全數通過。
- 單份 `handoff done <slug>` 的行為與腳本輸出與改動前相同（R8）。
- 沒有寫入任何既有軍師或子專案 repo；演練用的暫存 repo 已清除。
- 過程中試過但未採用的程式與文字不留在工作樹。
- 沒有主動 commit；變更留待使用者確認。

**各單元**

| 單元 | 完成訊號 |
|---|---|
| U1 | ADR 021 候選已交使用者，審定結果已記錄 |
| U2 | 新測試通過；混合去向只印一行指令 |
| U3 | 待上線滿足依賴；`is_done` 的既有用途與測試不變 |
| U4 | 看板五欄、原彙整頁獨立一組；既有三分類結果不變 |
| U5 | 子專案端不列待上線；軍師端多一行份數 |
| U6 | SKILL 兩條新流程可照做完成；定型文字兩副本逐字一致 |
| U7 | 新檢查項能抓到刻意製造的漂移 |
| U8 | 文件更新；部署後實際停放一份交接的結果符合預期 |
