---
title: 以終端畫面判斷能否送出按鍵時，規則與夾具都必須來自真實擷取
date: "2026-12-20"
category: best-practices
module: handoff-push-notify
problem_type: best_practice
component: tooling
severity: high
applies_when:
  - "腳本先讀取另一個終端 pane 的畫面，再決定是否把文字連同 Enter 送進去"
  - "畫面判斷規則依賴某個 TUI（Claude Code、Codex 等）的版面樣式"
  - "測試以存檔的畫面夾具驗證畫面判斷規則"
  - "防護的對象是對話框、選單、信任審核等「按下 Enter 就等於同意」的畫面"
tags: [herdr, push-notify, terminal-screen, tui, ansi, test-fixtures, blacklist, codex, claude-code, handoff]
---

# 以終端畫面判斷能否送出按鍵時，規則與夾具都必須來自真實擷取

## Context

`skills/handoff/scripts/push-notify.sh` 經 herdr 把一句通知連同 Enter 送進另一個 pane 內的 AI agent。通知若落進對話框，結尾的 Enter 會替使用者確認預設選項；對話框若是 hook 信任審核或權限核准，等於放行了本該由人審視的項目。因此腳本在送出前讀取收方畫面，只有「看得到空輸入列」才送。

這道檢查在同一天內被推翻兩次，兩次的原因相同：規則建立在不完整的畫面樣本上。

- **第一版只擋已知的選單字樣（黑名單）。** 計畫階段的文件審查指出：沒見過的對話框會直接通過。於是改為正向檢查——畫面上必須看得到該 agent 的空輸入列，選單字樣降為第二道防線。
- **第二版的正向檢查對 Codex 實際上仍是黑名單。** 程式碼審查的對抗式視角發現：Codex 0.179.0 的選單可以與輸入列同時出現在畫面上，選單游標與輸入列使用同一個符號「›」。「看得到輸入列」這個條件必定成立，能擋住送出的只剩英文頁尾字樣；頁尾寫成清單以外的字樣時，腳本判定可送。獨立驗證以暫存副本實跑確認。
- **測試全數通過，卻沒有攔下這個缺陷。** 當時 Codex 選單的夾具是依記憶重建的純文字，不含 ANSI 跳脫碼。真實畫面中，空輸入列的提示字是暗色（SGR 2），腳本靠這個屬性區分提示字與草稿；純文字夾具沒有暗色屬性，提示字被當成草稿而跳過。測試看起來有「頁尾字樣」與「草稿」兩道防線，真實畫面上只有一道。

另一項實測推翻了「輸入列有草稿時，送入的文字不受影響」的假設：`herdr agent prompt` 會把通知接在使用者尚未送出的草稿後面，一併送給 agent。

## Guidance

**一、畫面判斷規則只從真實擷取的畫面推導。** 以 `herdr agent read <pane> --source visible --lines 45 --format ansi` 擷取，保留 ANSI 跳脫碼。區分特徵往往只存在於樣式屬性，純文字看不出來。這次找到的特徵如下，皆取自 Codex 0.179.0 的真實畫面：

| 畫面上以「›」開頭的列 | 符號的樣式 |
|---|---|
| 輸入列 | 亮色、粗體 |
| 選單游標（宣傳選單、模型選單） | 亮色、粗體，底色不同 |
| 對話紀錄中使用者送出的訊息 | 暗色（SGR 2） |

據此，`screen_verdict` 對 Codex 的判斷是：只把亮色符號開頭的列計為候選；候選多於一個即視為選單；輸入列的下一行有文字即視為多行草稿。對話紀錄的列因符號為暗色而不計入，所以有對話紀錄的閒置 pane 仍然可送。

**二、測試夾具用真實擷取；手寫夾具必須標明，而且不得作為安全性的證據。** 手寫或重建的畫面會漏掉樣式屬性與控制字元，測試結果因此與真實行為脫節。`skills/handoff/tests/test_push_notify.py` 的檔頭逐一標明哪一份夾具是手寫的，以及它只用來證明哪一項結構判斷。

**三、每一道防線各用一個「只有它能擋」的畫面來驗證。** 驗證方式是把夾具中另一道防線依賴的內容拿掉，確認結果仍是跳過。這次的對應測試是 `test_codex_menu_above_the_input_row_is_a_dialog_whatever_its_footer_says`：把真實選單畫面的頁尾字樣換成清單以外的寫法，結果必須仍是 `dialog`。修正前這個測試會失敗。

**四、字樣黑名單不能是唯一防線。** 字樣隨 agent 版本與語系改變，清單永遠追不上。黑名單只適合作為結構判斷之後的補充。

**五、擷取不到的畫面要寫明，不要用重建的畫面補位。** 截至 2026-12-20，下列畫面尚未取得真實擷取，腳本對它們的行為沒有測試證據：Codex 的 hook 信任審核對話框、Codex 的 daemon 設定對話框、Claude Code 的權限確認對話框。原因是本機的 hook 已全部信任，對話框無法重現。

## Why This Matters

誤送的後果不對稱。漏送一次通知，收方在下一次啟動 session 或送出提問時仍會由 hook 得知有新件；誤送一次 Enter，可能核准一項使用者沒看過的信任審核，而且當下沒有人在看那個 pane。

測試全綠在這裡不代表安全。夾具若不是真實畫面，測試證明的是「腳本對我想像中的畫面行為正確」。這次的缺陷在 42 項測試通過的狀態下存在，直到審查者對照 ADR 022 已否決的黑名單方案，才發現實作對 Codex 而言就是那個方案。

## When to Apply

- 新增或修改 `push-notify.sh` 的畫面判斷規則時。
- Claude Code 或 Codex 改版後，派發回報連續出現 `PUSH: skipped no-input-row` 或 `PUSH: skipped dialog` 而收方其實閒置時——代表樣式已變，須重新擷取夾具，再調整規則。
- 任何以畫面內容決定是否送出按鍵的新腳本，例如對其他 agent 種類的支援。
- 取得上述三個尚未擷取的對話框畫面的機會出現時（新機器、尚未信任 hook 的環境）：擷取、存成夾具、補上測試。

## Examples

修正前，Codex 分支只取最後一個以「›」開頭的列當輸入列，之後只檢查頁尾字樣：

```text
  Your 2026 Codex Recap
› Watch now                    ← 選單游標，亮色
  Don’t ask again for 2026
  ↑↓ choose · ⏎ pick · q quit  ← 頁尾字樣不在清單內
› Ask Codex to do anything     ← 輸入列，提示字為暗色
```

這個畫面被判為可送。修正後，亮色的「›」列有兩個，判為 `dialog`。

含對話紀錄的閒置畫面則維持可送，因為紀錄列的符號是暗色：

```text
› say hi in one word           ← 對話紀錄，符號為暗色，不計入
■ ...
› Ask Codex to do anything     ← 輸入列，唯一的亮色符號列
```

三份對應的真實擷取夾具位於 `skills/handoff/tests/fixtures/push-notify/`：`codex-promo-menu.txt`、`codex-model-menu.txt`、`codex-history.txt`。

## 尚未解決的缺口

- 讀取畫面與送出是兩次獨立的 herdr 呼叫，中間出現的對話框擋不住。ADR 022 的威脅模型已記載並接受這個時間差。
- 回覆方向的角色代碼與檔名仍是自由文字，只擋控制字元、路徑分隔字元與副檔名；`status` 與 `verify` 已限縮在固定值域內。

## Related

- [ADR 022：推播載體改為 herdr](../../adr/2026-12-20-adr-candidate-022-herdr-push-carrier.md)（Decision 5 與威脅模型）
- [實作計畫](../../plans/2026-12-20-2148-feat-herdr-push-notification-plan.md)
