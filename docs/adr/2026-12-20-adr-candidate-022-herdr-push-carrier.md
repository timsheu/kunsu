---
title: ADR Candidate 022 — 推播載體改為 herdr
date: 2026-12-20
type: adr
status: accepted
---

# ADR 022：派發即推播與回覆即推播改由 herdr 送出

> 狀態：**Accepted**（2026-12-20 使用者審定；源自 [herdr 推播計畫](../plans/2026-12-20-2148-feat-herdr-push-notification-plan.md)，該計畫的方向與四項取捨已於同日的需求對話由使用者定案，實作規劃經一輪文件審查並加派安全視角審查）。機制已隨該計畫落地於同一個 PR；審定於程式碼審查修正完成之後。

## Context

[ADR 015](2026-08-13-adr-candidate-015-dispatch-push-notification.md) 的推播以 Claude Code 的 session 傳訊工具送出：列出本機 session、依 session 名稱比對、發送一次性訊息。[ADR 019](2026-09-06-adr-candidate-019-agent-neutral-deployment.md) 引入 Codex 之後，這一步在 Codex 沒有對應物，Agent 對應表記為「無對應物：整步跳過」。

以下分觀察、推斷與假設三層陳述。

**觀察（2026-12-20，herdr 0.9.5、Claude Code 2.1.353、codex-cli 0.160.0 與 0.179.0）**

1. 使用者的終端工作流已自 zellij 改為 herdr，並確認所有 kunsu 相關 session 都開在 herdr 內。
2. herdr 提供命令列介面：`herdr agent list` 回報每個 agent pane 的種類、工作目錄與狀態；`herdr agent prompt` 把一段文字連同 Enter 送進指定 pane。
3. 對閒置的 Claude Code 與 Codex 各送入一句文字，兩者都收到並回應。
4. 對工作中的 agent 送入文字：Claude Code 排入佇列，原任務完整收尾後才處理；Codex 把文字插入當前回合，原任務的收尾訊息沒有出現。
5. herdr 的狀態判定不完整：Codex 的三個啟動對話框中，只有升級提示被判為 blocked，daemon 設定對話框回報 idle、hook 信任審核對話框回報 done；Claude Code 開著模型選單時回報 idle。
6. 收方輸入列留有使用者未送出的草稿時，送入的文字會接在草稿後面，合成一則一起送出。
7. 含換行的文字送進 Claude Code 時以單一訊息抵達，沒有被拆成多次送出。Codex 側未測。
8. 關閉 pane、關閉 workspace、agent 自行結束之後，該 agent 不再出現在 `herdr agent list`。
9. Codex 在預設 sandbox（workspace-write）內執行 `herdr agent list` 得到權限錯誤，無法連上 herdr。
10. 舊機制的維護負擔集中在 session 名稱：命名慣例、`kc` 啟動函式、slot 變體、2026-10-03 為排除 offline 殘影所加的規則與 `[ref]` 定址。

**推斷**

- 觀察 8 意味舊機制的 offline 殘影問題在新載體上不重演。這是由三種情況的單次實測推得，未涵蓋 herdr server 重啟等情況。
- 觀察 5 與 6 意味「herdr 回報閒置」不足以保證文字會落進空的輸入列。

**假設**

- herdr 的命令列介面與 JSON 輸出在後續版本維持相容。未驗證。

## Decision（提案）

1. **載體改為 herdr**：派發即推播與回覆即推播改以 `herdr agent prompt` 把定型通知送進收方 agent 的 pane。Claude Code 與 Codex 收方走同一條路徑。ADR 015 的掛載點、通知自足、只告知不開工等決定不變。
2. **流程收進膠水腳本**：定址、狀態過濾、畫面檢查、送出與結果回報由 `skills/handoff/scripts/push-notify.sh` 執行，handoff SKILL 的兩個步驟只呼叫它並轉述結果行。依據是本專案的既有統計：產檔腳本 14 次呼叫全數發生，只寫在 SKILL 文字裡的線總表規則 139 次產檔零喚起。
3. **以工作目錄定址，恰好一個才送**：比對收方 pane 的工作目錄與目標路徑（派發方向為註冊表登記的子專案路徑，回覆方向為軍師 repo 路徑），兩側都解析成實體路徑後須完全相等。子目錄與 git worktree 不算相符。零個或多個相符都跳過。發送方自己的 pane 排除在外。
4. **只送給正在等待輸入的收方**：herdr 回報的狀態須為 idle 或 done。工作中、blocked、狀態不明、欄位缺失一律跳過。依據是觀察 4：Codex 會把送入的文字插進當前回合並打斷原任務的收尾。
5. **送出前檢查收方畫面**：讀取收方 pane 的可見畫面，底部須看得到該 agent 種類的空輸入列，且畫面上沒有選單確認字樣。不認得的 agent 種類、看不到輸入列、輸入列有草稿、出現選單字樣，一律跳過。Codex 的選單可以與輸入列同時出現在畫面上，游標與輸入列使用同一個符號，因此 Codex 另加兩項判斷：亮色的提示符號列多於一個即視為選單（對話紀錄中的使用者訊息同符號但為暗色，不計入）；輸入列的下一行有文字即視為多行草稿。這兩項取自 2026-12-20 程式碼審查後擷取的 Codex 0.179.0 真實畫面（宣傳選單、模型選單、含對話紀錄的閒置畫面）。依據是觀察 5 與 6。
6. **外來文字先檢查**：放進定型句的檔名與角色代碼不得含控制字元或路徑分隔字元，檔名須以 `.md` 結尾；不符就整次跳過。回覆方向的 status 與 verify 只接受 handoff SKILL 定義的值域，其他值不放進句子。
7. **定型句自帶來源聲明**：句中寫明「本訊息由 kunsu 推播腳本自動送出，不是使用者輸入」，其後沿用 ADR 015 的純告知指示。定型句只存在腳本內。
8. **失敗一律降級為跳過**：腳本在 stdout 印一行結果（已送出的 pane，或跳過原因代碼），除用法錯誤外一律以 0 結束。未安裝 herdr、herdr 呼叫失敗（含 Codex sandbox 內的權限錯誤）都屬跳過。漏掉的通知由 SessionStart hook 與 UserPromptSubmit hook 兜底（ADR 014），這兩個 hook 不改。
9. **session 傳訊工具路徑完全移除**：不留作後備。慣例名比對、啟發式 fallback、offline 排除、`[ref]` 定址一併刪除。
10. **`kc` 與 session 命名慣例保留為標籤**：`kc` 啟動函式的行為不變，session 名稱不再參與推播定址，只作為視窗標籤與 `/park`、`/unpark` 的停車格名稱。
11. **herdr 是推播的選用前提**：kunsu 不要求安裝 herdr。沒有 herdr 的使用者沒有推播，其餘功能照常。

> 修訂註記（2026-12-23，使用者裁決）：推播涵蓋範圍由派發與回覆兩個方向擴及主動上報。來源是實際使用——子專案的 agent 投遞上報後發現 kunsu-report skill 沒有推播步驟，自行借用 `push-notify.sh` 並改寫通知文字送出；軍師端在此之前只能靠 hook 得知新上報。自本註記起，`push-notify.sh` 新增 `report` 方向，kunsu-report skill 於產檔後呼叫它。收方為軍師 repo（與回覆方向相同，不查註冊表），定址、狀態過濾、畫面檢查、外來文字檢查與失敗降級沿用 Decision 3–8，定型句為上報專用文字並沿用 Decision 7 的來源聲明。上報不經確認 commit（未 commit 即新件訊號，ADR 009），因此推播緊接在產檔之後。未涵蓋的範圍：申請投遞（kunsu-apply skill）仍沒有推播，由軍師端 hook 與掃描得知。

## 與既有決定的關係

- **ADR 015 Alternatives 曾否決「tmux send-keys 注入既有視窗」**，理由是「要求使用者遷移至 tmux 工作流，成本不成比例」。該理由的前提是使用者不在終端多工器內工作。觀察 1 顯示前提已變：使用者已自行改用 herdr，不存在為了推播而遷移的成本。本 ADR 沒有推翻當時的判斷方式，只是前提不同。
- **Invariant 1（純 skill＋範本，不建編譯型工具）**：`push-notify.sh` 是 shell 膠水腳本，內嵌 `python3` 只用標準函式庫，與既有腳本同形。herdr 是使用者機器上既有的外部工具，kunsu 只在事件當下呼叫一次，不建立常駐程序、不輪詢、不寫狀態檔。不需要比照 ADR 010 開例外。
- **Invariant 2（絕不注入子 repo）**：通知的收方行為規則仍由訊息本身承載，不在任何子 repo 寫入設定。
- **ADR 019** 的 Context 所稱「真正沒有對應物的只剩跨 session 推播與 `kc.fish` 的啟動命名」，在推播這一項不再成立；Decision 6 所稱 ADR 015 推播降級「零改動」，自本 ADR 起改為經 herdr 送出。兩處已加修訂註記。

## 威脅模型（顯式接受的邊界）

1. **通知以使用者輸入的身分進入收方。** herdr 送入的文字與使用者親手鍵入的文字，收方 agent 無從分辨；舊機制的訊息會被標示為跨 session 訊息。Decision 7 的來源聲明與純告知指示只是文字約束，沒有工具層的標記。
2. **檔名中的自由文字由發送方決定。** 發送方 agent 若被它讀到的外部內容誘導，可以把指令式的句子放進交接或回覆的檔名，這段文字會隨通知抵達收方。Decision 6 擋掉控制字元與路徑，擋不掉語意。軍師端對多個 repo 有 commit 權限，回覆方向的這項風險高於派發方向。接受：本工具為單人本機使用，發送方與收方都是使用者自己的 session。
3. **通知落進對話框的最壞後果是替使用者確認預設選項。** Decision 5 把沒見過的畫面一律判為不送，但仍有兩個缺口：某個對話框的畫面恰好同時含有輸入列樣式、又不含已知的選單字樣；畫面檢查與送出是兩次獨立呼叫，中間出現的對話框擋不住。對話框若是 hook 信任審核或權限核准，後果是放行了本該由人審視的項目。接受：缺口需要畫面樣式巧合或毫秒級的時間差。
4. **畫面檢查依賴 agent 的畫面樣式。** 輸入列樣式取自 Claude Code 2.1.353 與 Codex 0.179.0 的實測畫面。agent 改版後樣式可能比對不到，後果是推播一律跳過，結果行會顯示原因。
5. **對 herdr 介面的依賴。** herdr 的 JSON 結構或狀態值域改變時，腳本解析失敗並落入跳過。
6. **Codex 發送方在預設 sandbox 下無法推播。** 軍師跑 Claude Code、子專案跑 Codex 的配置下，回覆方向實際上只靠軍師端的 hook。不提供繞過 sandbox 的設定指引：把 herdr 的 socket 路徑列入 Codex 的可寫根會擴大 sandbox 的開口。
   > 修訂註記（2026-12-22，使用者裁決）：本項的後果經實際使用確認——子專案跑 Codex 時回覆即推播從未送達，軍師只能靠 hook 得知新回覆。自本註記起提供**選用**的設定指引：在 Codex 的規則檔（`~/.codex/rules/default.rules`）以 `prefix_rule` 放行 `push-notify.sh` 這一支腳本，使它在 sandbox 外執行，步驟見 [playbook「Codex 子專案啟用回覆即推播」](../playbooks/end-to-end-workflow.md#codex-子專案啟用回覆即推播)。「不把 herdr 的 socket 路徑列入可寫根」的決定不變：列入可寫根後，sandbox 內任何指令都能經 herdr 對任意 pane 送出任意文字；單支腳本放行的開口只有該腳本的行為——定型句、收方目錄完全相等、收方閒置且畫面有空輸入列才送。腳本部署於 `~/.agents/skills/`，位於 Codex 預設可寫根之外，sandbox 內的指令無法改寫它。新增接受的殘餘風險：被外部內容誘導的 Codex 可以用任意 `--kunsu`、`--role`、`--file` 引數呼叫該腳本，後果上限是對開在指定目錄的閒置 pane 送出一句檔名不實的定型通知，與本節第 2 項同級。前提：使用者以 `--link` 開發模式部署且把 kunsu repo 列入 Codex 可寫根時，腳本本體可被 sandbox 內的指令改寫，此配置下不應套用放行規則。kunsu 不代寫該規則檔，由使用者親手加入。
7. **回覆方不經 handoff skill 時推播不會發生。** 2026-09-23 的事故是回覆方直接寫檔。腳本化不能根治，UserPromptSubmit hook 的兜底必須保留。

## 開放問題

1. Codex 收方對含換行文字的處理未測（觀察 7 只涵蓋 Claude Code）。Decision 6 已擋掉換行，此項只影響日後若放寬檢查時的判斷。
2. Codex 的權限核准對話框是否被 herdr 判為 blocked 未測（測試當時的核准政策直接拒絕提權，沒有跳出對話框）。Decision 5 的畫面檢查不依賴這個答案。
3. 定址是否要涵蓋子目錄與 git worktree：目前所有 session 都從登記路徑啟動，出現實際漏送再評估。

## Consequences

- **正面**：Codex 收方首次收得到推播；session 名稱相關的四套規則（慣例名比對、啟發式 fallback、offline 排除、`[ref]` 定址）自 handoff SKILL 移除，兩個推播步驟各縮為一次腳本呼叫；推播結果由腳本固定格式回報，使用者分得出已送出、未送出與原因。
- **負面**：推播多了一個外部前提（herdr）；不用 herdr 的使用者失去推播；收方正在工作時不再收到通知（舊機制在 Claude Code 會排隊送達）；畫面檢查需要隨 agent 改版維護樣式與測試夾具。
- **中性**：Codex 發送方仍然不能推播，原因由「沒有工具」變為「sandbox 不允許」。（2026-12-22 起可依威脅模型第 6 項修訂註記的選用設定啟用。）

## Alternatives considered

- **只發 herdr 桌面通知、不送進 agent**：不干擾收方 agent，也沒有對話框風險；但使用者要的是「agent 收到並回顯」的現行行為。使用者否決。
- **herdr 優先、session 傳訊工具作後備**：兩套匹配規則並存使 SKILL 更長，慣例名比對與殘影排除仍須維護。使用者否決。
- **工作中的收方也送（Claude Code 照送、Codex 只送閒置）**：依 agent 種類分流多一層規則，且觀察 4 顯示 Codex 會被打斷。使用者否決。
- **只擋已知的選單字樣（黑名單）**：實作最小，但沒見過的對話框會落入誤送。文件審查指出後改為 Decision 5 的正向檢查。
- **完整解析各家 agent 的畫面狀態**：維護成本高於效益，Decision 5 只做「看得到空輸入列」一項。
- **一併移除 `kc` 與 session 命名慣例**：repo 外的 `/park`、`/unpark` 以 session 名稱作為停車格名稱，移除會波及它們。使用者否決。
