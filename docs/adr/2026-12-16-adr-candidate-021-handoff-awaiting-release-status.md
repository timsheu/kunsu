---
title: ADR Candidate 021 — 交接本體狀態值域擴充：待上線
date: 2026-12-16
type: adr
status: accepted
---

# ADR 021：交接本體新增「待上線」狀態，本體狀態首次進入分類

> 狀態：**Accepted**（2026-12-16 使用者審定，九條 Decision 與威脅模型一併定案；源自 [批次收件與待上線狀態計畫](../plans/2026-12-16-1123-feat-batch-receive-awaiting-release-plan.md)，該計畫的 Product Contract 經九位審查副官的文件審查、實作規劃經一輪輕量審查）。機制隨該計畫的 U2–U8 落地。

## Context

一個需求常派給前端、後端、容器與 app 多個子專案。子專案做完 staging 測試後，是否上正式環境多半由主管決定。

現行協議沒有對應這段等待的狀態：

- 子專案依 handoff skill 的暫離回報指引回 `status: partial`（`skills/handoff/SKILL.md:434`），交接被歸在子專案的「進行中」。子專案的工作其實已經做完，交接卻一直掛在子專案的待辦上。
- 子專案若回 `submitted`，交接進「待確認」。軍師端使用者驗收後只有歸檔一條路，但功能還沒上正式環境，來源 todo 不該標成已解決。

以下是與本決策相關的現況（皆為查證過的觀察）：

1. 交接本體的狀態值域為 `open`、`in-progress`、`done`，唯一明文在 `skills/handoff/SKILL.md:734`，沒有機械檢查。
2. 分類（未接手／部分完成／已回覆待確認）只讀最新回覆的 `status`，不讀本體狀態（`skills/kunsu-dashboard/app/subrepo_status.py:452-463`）。
3. 交接依賴圖只讀本體狀態，以 `status: done` 判定依賴滿足（`skills/kunsu-dashboard/app/handoff_graph.py:367`）。
4. ADR 016 Decision 2 規定生命週期欄位「不進掃描、tripwire、分類等任何比對邏輯」。其 2026-09-08 修訂註記只開放依賴推導讀取 `status`。ADR 016 目前仍是 `proposed`。
5. 頂層交接本體的原地修改一律判為 tripwire（`skills/kunsu-inbox/scripts/scan-replies.sh:153-158`）。done 流程因為修改後立刻搬進 `archive/` 而落在授權歸檔豁免內。更正交接的 `corrected_by` 會原地修改頂層本體，做法是約束修改到 commit 之間不執行信箱查詢，不新增豁免（ADR 016 Decision 6）。
6. ADR 018 的 commit pathspec 只有兩形，都以搬移為前提。歷史夾帶偵測以訊息前綴區分歸檔與非歸檔：訊息以 `docs: 歸檔` 開頭的 commit 新增頂層回覆時報 `SMUGGLED_REPLY`；訊息不在白名單內的 commit 新增 `archive/` 檔時報 `MISDECLARED_ARCHIVE_ADD`；單一 commit 新增 6 份以上頂層回覆時報 `BATCH_REPLY_ADD`（`scan-replies.sh:288,324,341`）。
7. 看板計畫明訂：實作若必須更動三分類的規則，停下回報（`docs/plans/2026-10-02-1327-feat-dashboard-kanban-board-plan.md:19-20`）。

## Decision（提案）

1. **本體狀態值域新增 `awaiting-release`（顯示為「待上線」）。** 意義：接手方的工作已完成，軍師端使用者已驗收 staging 結果，交接等待上正式環境。值域成為 `open`、`in-progress`、`awaiting-release`、`done`。讀端比對前去空白並轉小寫。不新增任何 frontmatter 欄位。
2. **待上線只能由軍師端使用者在驗收時標記，回覆方不得自標。** 回覆的 `status` 值域不新增值。理由：staging 結果須經使用者驗收才能進停放區；由回覆方自標會讓未經驗收的結果直接離開待確認。此決策與 ADR 016 的零損害論證一致——本體的 metadata 只有發起方寫。
3. **待上線的交接留在信箱頂層，不歸檔。** 上線完成後才歸檔並收尾來源 todo。主管否決或擱置上線時，使用者把交接退回，本體寫回 `open`，分類回到依最新回覆判定。
4. **待上線視同依賴已滿足。** 依賴它的交接可以對著 staging 開發，不必等主管的上線決定。待上線的交接之後收到新回覆時，依賴維持滿足，交接也維持待上線，由使用者看過新回覆後決定是否退回。依賴圖另立「依賴已滿足」的判斷，`done` 的既有用途（歸檔異常、頂層 done 未歸檔異常）不變。
5. **修訂 ADR 016 Decision 2：既有 `status` 可供分類讀取。** 本體為 `awaiting-release` 時，分類以本體狀態為準，蓋過最新回覆的 `status`；其他本體狀態的分類規則不變。這是本體 `status` 第一次進入分類。Decision 2 對新欄位的擴張判準不變，`corrected_by` 維持 display-only。
6. **看板計畫的「分類規則零改動」條件，本次為有意識的規格變動。** 連動面為 `subrepo_status.py`、kunsu-inbox 4a、SessionStart hook、看板模型與原彙整頁，五處同步修改；分類邏輯仍只有一份實作，kunsu-inbox 4a 為其鏡像（ADR 014 Decision 2 不變）。
7. **不新增 tripwire 豁免形狀。** 標記待上線與退回都是頂層本體的原地修改，沿用 ADR 016 Decision 6 的同型約束：修改由歸檔腳本在流程最後一步執行，修改到確認 commit 之間不執行 kunsu-inbox。使用者取消 commit 時，頂層本體的 ` M` 觸發 tripwire 屬預期訊號，以補 commit 收斂。
8. **修訂 ADR 018：新增「原地修改」pathspec 形與兩個非歸檔訊息前綴。**
   - 第三形 pathspec：存在於 HEAD、未搬移的檔案，路徑列一次。停放 commit 的範圍是本體，加上該交接尚未 commit 的頂層回覆（僅列該路徑）。
   - 新定型訊息：`docs: 停放待上線 <檔名>…`、`docs: 退回待確認 <檔名>…`。兩者都不新增 `archive/` 檔，不進 `MISDECLARED_ARCHIVE_ADD` 的白名單；兩者都不以 `docs: 歸檔` 開頭，不觸發 `SMUGGLED_REPLY`。
   - 同一輪同時有歸檔與停放時，產出兩個 commit，以 `&&` 串接成一行指令，使用者確認一次。不合成單一 commit：停放的交接會帶入它的未 commit 回覆，合成後的訊息以 `docs: 歸檔` 開頭即報 `SMUGGLED_REPLY`，改用其他開頭則因含 `archive/` 新增報 `MISDECLARED_ARCHIVE_ADD`，兩個判準互斥。
9. **Invariant #5 的例外敘述隨之改寫。** 範本與 CONCEPTS 中「本體 `status` 只在 done 收尾時修改」的句子，改為「發起方在收尾、停放待上線、退回時修改本體 `status`」。內文不可變、單一作者的原則不變。既有軍師的 CLAUDE.md 不由工具寫入，由使用者依對照文字套用。

## 威脅模型（顯式接受的邊界）

- **待上線交接的新回覆被 commit 掉卻沒有重新驗收。** 交接留在待上線並持續滿足依賴，沒有其他訊號提醒。這是 Decision 4 採手動退回的代價。「投遞檔已 commit 漏收偵測」計畫目前為 deferred，本決策提高該情境的發生機率，但不在本次處理。
- **上線後批次歸檔帶走未讀回覆。** 歸檔腳本會把未 commit 的回覆一併搬進 `archive/`，掃描對 `archive/` 靜默。防線在流程層：上線後歸檔的清單標示有未 commit 回覆的交接，歸檔前先呈現該回覆。熟練 session 手動執行等效步驟時，這道防線不生效。
- **子專案直接修改交接本體的 `status`。** 與現況相同，落入 tripwire；本決策不改變這條偵測。
- **手工編輯寫出值域外的字串。** 讀端只做去空白與轉小寫，其他變體不視為待上線，交接照最新回覆分類。
- **取消確認 commit 後的中間態。** 頂層本體留下 ` M`，之後每次信箱查詢都因 tripwire 中止，直到補 commit。與更正交接的既有行為相同。

## 開放問題

1. **不涉及部署環境的專案群**：值域通用，用不到的專案群不會出現這個值，不另設開關。出現實際困擾時再議。
2. **`in-progress` 的去留**：這個值在協議中幾乎不出現（全 repo 只有兩處字面）。本 ADR 不處理，列此備查。

審定時已定案的三題：狀態值命名採 `awaiting-release`；ADR 016 一併審定為 accepted；停放 commit 不豁免 `BATCH_REPLY_ADD`——停放一次帶入 6 份以上頂層回覆時照常印一次提醒，屬 advisory，掃描腳本零改動。

## Consequences

- **正面**：
  - 只等上線的交接離開子專案的待辦與軍師的待確認，各處看到的工作量回到真實狀態。
  - 整條線不再卡在主管的上線決定；依賴待上線交接的後續交接列為可開工。
  - 來源 todo 的「已解決」對應功能真的上了正式環境。
  - 本體值域首次有機械檢查。
- **負面／限制**：
  - 本體 `status` 進入分類後，值域成為五個消費端的比對鍵，日後擴值的成本上升。
  - 定型指令與訊息多兩種，副本分布在 handoff SKILL、範本、歸檔腳本與既有軍師 CLAUDE.md。
  - 「本體狀態只在收尾時修改」不再成立，既有軍師的規則文字在使用者套用前與實際行為不一致；一致性檢查對未套用者發 WARN。
  - 待上線是手動進、手動出的狀態，交接可能長期停在那裡；沙盤的停留天數是唯一的提示。

## Alternatives considered

- **回覆方在回覆的 `status` 自標新值**：不必動本體，分類照舊只讀回覆。但未經驗收的結果會直接進停放區，且回覆值域是協議狀態機的精確比對鍵，ADR 011 已否決過擴充它。不採。
- **不加狀態，只改回覆指引**（只等上線時回 `submitted`）：零機制改動。但待確認會長期堆著收不掉的件，使用者無法區分「還沒驗收」與「驗收過、等上線」。不採。
- **新回覆抵達時自動退回待確認，並在本體記錄驗收時看的是哪一份回覆**：能擋住「新回覆沒重驗」的情境。但要新增一個 frontmatter 欄位，且新回覆已有既有的未 commit 新件訊號提示，自動退回只改變卡片顯示在哪一欄。使用者選定手動退回。不採。
- **為「只改 `status` 一行」的原地修改新增 tripwire 豁免形狀**：中間態不再誤報。但掃描腳本得首次讀 diff 內容（現行只看 porcelain 狀態與路徑形狀，ADR 011），且這會是第一個針對頂層本體內容修改的豁免，削弱對子專案偷改本體的偵測。不採。
- **停放與歸檔合成單一 commit**：使用者只看到一個 commit。但兩個歷史夾帶判準互斥，必然觸發其中一種警示（Decision 8）。不採。
- **新寫一支停放專用腳本**：職責單純。但會成為第四份同構的歸檔腳本複製體，加深 CLAUDE.md 已記錄的漂移債。計畫改為延伸 `archive-handoff.sh`。不採。
