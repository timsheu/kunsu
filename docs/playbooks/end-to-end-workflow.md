# 端到端工作流程（end-to-end workflow）

從建立軍師、加入子專案，到「規劃 → 交接 → 接手 → 回覆 → 收尾」完整走過一輪的操作步驟。

本文是操作教學的唯一落點：[README](../../README.md) 只保留門面摘要；各 skill 的行為權威定義在對應的 `skills/*/SKILL.md`；軍師沙盤的完整功能說明另見 [dashboard.md](dashboard.md)。

## 前提

- Claude Code 與 Codex CLI 皆可，軍師端與子專案端可由任一 agent 擔任（同一份原始碼雙部署，ADR 019 已於 2026-10-03 審定為 accepted；Codex 側的機器層級設定與已知邊界見 README「多 agent 支援」）。
- 本文以 skill 名指稱各指令，不綁定任一 agent 的呼叫形：Claude Code 以 `/<name>` 呼叫、Codex 以 `$<name>` 呼叫或依 description 自動選用；阻塞式確認（確認 commit 等）在 Claude Code 為提問工具、在 Codex 為印出定型指令後結束回合、下一回合同意才執行；跨 session 推播經 herdr 送出，兩種 agent 的收方都收得到；未使用 herdr、或 Codex 在 sandbox 內無法呼叫 herdr 時跳過，由 SessionStart hook 兜底。完整對應見各 SKILL.md 首節「Agent 對應表」與 README「多 agent 支援」。
- 預設搭配 every.to 出品的 Compound Engineering（CE）plugin 與 Obsidian 使用：需求成形後落 `docs/brainstorms/`（使用者發起 `/ce-brainstorm` 時由其產出，否則軍師自寫）；規劃採條件式線總表——單份或兩份交接可解的需求不立 plan，同一工作線預計拆三份以上交接時，才由軍師在 `docs/plans/` 自寫輕量的線總表，`/ce-plan` 仍可由使用者主動發起用於深規劃。文件以 Obsidian vault（Dataview）瀏覽。
- 安裝方式見 [README「安裝」一節](../../README.md#安裝)。

## 一、建立軍師

執行 kunsu-init skill，依訪談回答軍師名稱與目標路徑，agent 會自己建好軍師資料夾與結構（CLAUDE.md 五條不變量與三信箱協議、CONCEPTS.md、docs 結構、Obsidian vault、git repo），並將子專案登記至全域反向註冊表 `~/.claude/kunsu-registry.json`。

訪談時就把子專案清單一併給齊的話，當下直接完成登記，可跳過下一步的申請流程。

## 二、加入或移除子專案

- **加入**：到子專案資料夾中執行 kunsu-apply skill，agent 會詢問要把這個子專案申請加入哪個軍師。申請送出後是待審狀態，得切回軍師 session 執行 kunsu-init skill 的 add-project 子指令逐筆審核，核准當下才正式登記；在那之前 kunsu-inbox skill、kunsu-report skill 與沙盤都還不認得這個子專案。
- **移除**：子專案因檔案結構合併或拆分不再由本軍師管轄時，在軍師 session 執行 kunsu-init skill 的 remove-project 子指令，整筆移除該子專案在本軍師的所有角色代碼登記。移除前會掃描未完成交接並警告，且未完成交接警告與不可逆最終確認是兩道獨立確認，不會合併帶過。
- **補上範本新增的規則**：軍師是用舊版範本建立的話，在軍師 session 執行 kunsu-init skill 的 sync-rules 子指令。它檢查軍師的 CLAUDE.md 是否已有「環境版本以正本為起點」規則，沒有就在你同意後補上；接著列出環境限制段裡含版本號的行（分成「精確版本號」與「可能是上限的主次版本」兩類），並告訴你環境版本正本（`docs/modules/各環境版本現況.md`）是否已存在。它只改 CLAUDE.md，不改寫環境限制段的內容，也不動既有的環境版本正本——列出的行由你和軍師逐條決定怎麼改。可以重複執行，已補上的不會再插一次。

## 三、查看整體狀態（軍師沙盤）

想一眼看出每份交接卡在誰手上時，手動啟動軍師沙盤，打開 `http://127.0.0.1:8000/` 的看板；要看所有軍師與子專案的完整訊息狀態則開 `/overview`。沙盤不會自動偵測更新，重新整理頁面才會重新掃描並顯示最新狀態。安裝、啟動與各區塊的完整說明見 [dashboard.md](dashboard.md)。

## 四、規劃與發交接（軍師 session）

1. 從軍師 session 直接要求軍師研究並規劃新功能或問題。討論需求時軍師會問一次「**目標背後的目標**」——這件事做完後你真正想要發生什麼（「修這個當機」背後是「App 不當機」）；同一類問題近期已出現第二次時，軍師會提出改以這個更上層的目標一次收口的選項，避免逐點修補卻答不出「還剩哪些沒做」。
2. 軍師動手規劃前會先做**規劃前既有盤點**——以 `/kb`（zoekt 本機索引；軟依賴，未安裝或服務未回應時自動降級為手動查閱、不阻斷）依「自家 handoffs（含 replies／archive）→ 自家 plans → 子專案文件 → 子專案原始碼」的優先序檢索既有能力與既有結論，避免漏查自家歷史而過度規劃。子專案文件屬中介層、原始碼才是一手：接手方會據以實作的事實斷言須落到原始碼層查證。
3. 方向確定後，下筆交接前先確認議題已想透——隱含假設或未決分支可用 grilling／`/ce-brainstorm` 逐一逼出。
4. 軍師用 handoff skill 對每個有關聯的子專案各產生一份交接文件。兩個選填宣告會影響後續的狀態顯示：
   - **`depends_on`**（上游依賴）：這份交接須等其他交接完成才能開工時，宣告被依賴交接的完整檔名；沙盤、kunsu-inbox skill 與 SessionStart hook 據此推導「可開工」或「等依賴」。
   - **`series`**（線別）：同一工作線的交接填同一個線別名。同線第三份起若還沒有線總表，產檔腳本會印出可貼上的骨架提醒；已有線總表則印出路徑，提醒更新份次狀態。
5. 文件產生完成後會問一次「是否 commit」，記得答應——交接檔未 commit 的話，軍師下次 kunsu-inbox skill 會產生 tripwire 誤報。派發完成當下會經 herdr 推播通知目標子專案已開啟的 session，回報中會有一行 `PUSH: sent …` 或 `PUSH: skipped <原因>`（沒有使用 herdr 時這一步整個跳過）。

> **tripwire** 是絆馬索：一個避免流程出錯的核對提示，觸發時讓 agent 與使用者知道目前有意外狀況需要人工處理排除。

## 五、子專案接手

自己到子專案打開新 session，口語要求查看信箱、或直接執行 kunsu-inbox skill，agent 會列出「未接手」「部分完成」「已回覆待確認」的交接清單與檔案路徑。inbox 的設計是「只告知不開工」——接著讀規格、開工由使用者下令。

已掛載 SessionStart hook 時不必手動查：session 啟動（含 Claude Code 的 `/clear`）當下，信箱摘要會自動注入對話；子專案 session 若在軍師派發時已開著，還會收到派發即推播的一次性告知。推播要送達有三個條件：session 開在 herdr 的 pane 內、從登記的子專案目錄啟動、該目錄只開著一個 agent；收方正在工作或停在對話框時不送，由 hook 兜底。`kc` 啟動函式帶入的 session 名稱只是視窗標籤，不影響推播。hook 與 `kc` 的安裝方式見 [README「安裝」一節](../../README.md#安裝)。

## 六、回覆與收尾

1. **回覆**：子專案完成（或部分完成、卡關）後，口語「回覆軍師」或 handoff skill 的 reply 子指令建立回覆檔，逐項回答並附可查核證據；可用選填欄位 `verify:` 標注驗收方式（`needs-deploy` 需上線測試／`testable-now` 馬上可測／`needs-device` 需實機測試，或自由字串），沙盤會顯示成對應標籤。回覆刻意不 commit——未 commit 正是軍師端的「新回覆」訊號。
2. **暫離回報**：交接做到一半要臨時切去別的需求時，說「交接工作先暫停」「先放到 branch，之後再回來」等，會投遞一份最小 partial 回覆（branch 名、一句現況、回來意向），讓軍師沙盤顯示「部分完成」而不是誤判「未接手」；回歸完成後照常投遞 `submitted` 完成回覆。
3. **軍師收件**：回到軍師 session 執行 kunsu-inbox skill 看到新回覆，下令彙整。已掛載 hook 時不必手動查——SessionStart hook 在 session 啟動時注入信箱摘要；UserPromptSubmit hook 在軍師 session 進行中、你每送出一句提問時掃描三信箱，有未 commit 新件就以一行告知；子專案經 handoff skill 投遞回覆時另有回覆即推播（子專案跑 Codex 時，預設 sandbox 無法呼叫 herdr，這一步會跳過；啟用方式見下方「Codex 子專案啟用回覆即推播」）。
4. **done 收尾**：確認完成後以 handoff skill 的 done 子指令歸檔——done 會先把原交接的問題清單、期望交付與 `verify:` 驗收方式逐項對照最新回覆，缺口顯式列出後由你決定收尾或暫緩；接著掃描本 repo `docs/todos/` 頂層，若這份交接源自某筆 todo（以檔名雙向比對），經確認後把該 todo 一併標記已解決並歸檔，避免交接收尾了、todo 卻停留「未處理」使沙盤計數失真；todo 收尾前會做**殘項清點**——讀該 todo 檔裡尚未完成的「下一步」「待辦」，有殘項就先轉出成新的 todo，不讓未做完的事隨歸檔一起消失。歸檔動作由腳本暫存具體路徑後，再問一次「是否 commit」（確認 commit）：同意才提交，且只提交這次收尾宣告的檔案範圍，不會夾帶工作區裡其他未提交的修改。commit 完成，這一輪交接才算真正走完。
5. **批次收件**：一個需求派給多個子專案、回覆同時回來時，以 handoff skill 的 done 子指令一次傳入多份交接；不傳入任何交接時，會列出所有已有回覆、尚未收尾也不在待上線的交接供你選取。軍師逐份呈現原交接的問題與期望交付、回覆要點與逐項驗收結果，每份由你給一個去向：
   - **收尾歸檔**：結論無誤，照第 4 步的單份收尾處理。
   - **停放待上線**：staging 已驗收、只等上線決定，見下一步。
   - **留在信箱**：這次先不處理，不改任何檔案，下次照常出現。

   選項不會預設建議項，也沒有「全部通過」——結案代表你驗收過那份回覆的內容，一次定多份等於把沒看過的回覆一起歸檔。去向全部給定後、任何寫入之前，軍師會呈現一張合併清單（回覆中指向軍師的行動項、可一併收尾的來源 todo、值得沉澱的訊號），處理完才執行。最後只問一次「是否 commit」，但同一輪同時有收尾歸檔與停放待上線時，那一行指令裡是以 `&&` 串接的兩個 commit。分成兩個的原因：停放待上線會把該交接還沒 commit 的回覆一起帶進 commit，若與歸檔合成一個 commit，信箱掃描的歷史夾帶偵測必然誤報其中一種警示（ADR 021）。
6. **停放待上線**：子專案做完 staging 測試、只等主管決定上線時，請子專案回覆 `status: submitted` 並標 `verify: needs-deploy`，內文寫明 staging 驗證結果與核准後若有的殘餘步驟；`partial` 只用於工作尚未完成（只等上線也回 `partial` 的話，交接會一直掛在子專案的進行中）。回覆腳本每次產檔都會在終端機印一行同樣的提醒。軍師端在批次收件時把這份交接的去向給「停放待上線」，交接本體的 `status` 改為 `awaiting-release`、留在信箱頂層不歸檔。之後在這些地方看得到它：軍師沙盤看板軍師泳道的「待上線」欄、完整彙整頁子專案卡片的「待上線」一組、軍師 session 啟動摘要的「待上線 N 份」一行；子專案端的信箱清單不再列出它。依賴它的交接視同依賴已滿足，可以對著 staging 開發。待上線只由軍師端標記，子專案不得自標。
7. **上線後歸檔與退回待確認**：以 handoff skill 的 release 子指令處理待上線的交接（清單依線別分組）。
   - **上線後歸檔**：勾選這次上線涵蓋的交接（可整組勾選某線別），對整批問一次上線結果、不逐份重新驗收，接著才做來源 todo 查核與沉澱訊號查核，再歸檔。被勾選的交接若有還沒 commit 的新回覆，歸檔前會先呈現該回覆由你決定——歸檔腳本會把它一起搬進 `archive/`，不先看就等於把未讀回覆當成已處理。
   - **退回待確認**：主管否決或擱置上線、或待上線的交接收到新回覆需要重新驗收時，本體改回 `open`，交接回到依最新回覆分類，來源 todo 不動。

   停放待上線與退回待確認都是直接修改信箱頂層的交接本體：從修改到確認 commit 之間不要執行 kunsu-inbox skill；若你取消了 commit，之後的信箱查詢會因本體未 commit 的修改觸發 tripwire，這是預期訊號，補 commit 即可收斂。

## 七、主動上報

子專案 session 發現與手上交接無關的新情報、或發現更好的方向時，用 kunsu-report skill 或口語「稟報軍師」向軍師提案。若其實是手上交接要調整方向，那屬於回覆而不是上報——投錯也沒關係，kunsu-report skill 偵測到有待回覆的交接會先反問並導回 handoff skill 的 reply 子指令。

上報投遞當下會經 herdr 推播通知軍師已開啟的 session，回報中會有一行 `PUSH: sent …` 或 `PUSH: skipped <原因>`（送達條件與回覆即推播相同；沒有使用 herdr 時這一步整個跳過）。回到軍師 session 執行 kunsu-inbox skill 看到新上報，軍師讀文件與研究後，跟使用者討論定向，再重複第四步以後的流程。上報是情報傳遞，不是反向委派——不承諾軍師回覆或執行任何動作。

## 八、技術債與待辦（/todo）

規劃或實作過程中發現、但明確排除於當前範圍外的殘留問題，用 todo skill 的 add 子指令記成一檔一項的技術債（落在該 repo 的 `docs/todos/`，含 status／severity 等 Dataview 友善 frontmatter）；todo skill 的 list 子指令列出、todo skill 的 done 子指令標記解決並歸檔、todo skill 的 rm 子指令直接封存。

軍師自己的 todo 會被沙盤彙整成「待辦技術債」計數與卡片——跟 supervisor 討論時可以一次攤開所有軍師累積的技術債，不用逐一開軍師 session 執行 todo skill 的 list 子指令。

## 既有軍師套用待上線規則

用 2026-12-16 以前的範本建立的軍師，CLAUDE.md 寫著交接本體的 `status` 只在 done 收尾時修改。這條舊規則與停放待上線、退回待確認衝突：軍師 session 讀到舊規則，可能拒絕把交接標成待上線，或把停放後的本體修改當成違規。套用下列新句後，軍師 session 才會照新流程停放與退回；一致性檢查（`scripts/consistency-check.sh`）H 項對該軍師的「尚未套用待上線規則」WARN 也會隨之消失。

這一步由你在各軍師親手執行，這次改動不經任何工具寫入既有軍師（ADR 021 Decision 9）。kunsu-init skill 的 sync-rules 子指令不涵蓋這次改動：它只插入可用單一錨句判斷有無的規則，這次是整句替換既有規則文字。

**套用方式**（在該軍師 repo、該軍師 session 或任一編輯器中）：

1. 逐組先確認舊句在該軍師的 `CLAUDE.md` 恰好命中一次（例如 `grep -cF '<舊句>' CLAUDE.md` 得 1）。命中零次代表該軍師已改寫過這段，先比對差異、再依新句的意思手動改寫；命中多次時先找出哪一處是規則本體再改。
2. 以編輯工具把舊句整句替換為新句。第 3 組的新句以舊句開頭、在後面接上新內容，替換前先確認新句尚未存在，避免重複接上。
3. 七組都替換完後，以一筆只含 `CLAUDE.md` 的 commit 提交（例如 `git add -- CLAUDE.md && git commit -m "docs: 套用待上線規則" -- CLAUDE.md`），不夾帶其他未提交的修改。
4. 在 kunsu repo 重跑 `bash scripts/consistency-check.sh`：該軍師的待上線 WARN 消失，代表新規則的錨句（「停放待上線、退回待確認時更新」）已就位。

舊句取自 2026-12-16 改動前的範本 `skills/kunsu-init/assets/templates/kunsu-claude.md`，新句取自改動後的同一檔；七組依序套用在舊範本上，結果與新範本逐字相同。

1. Invariant #5 的例外邊界

   舊句：

   ```text
   現行合規欄位窮舉為 `status`（handoff skill 的 done 子指令收尾時改 `done` 並與回覆成對 `git mv` 至 `docs/handoffs/archive/`，屬授權歸檔、掃描規則已豁免）與 `corrected_by`
   ```

   新句：

   ```text
   現行合規欄位窮舉為 `status`（發起方在收尾、停放待上線、退回待確認時更新：handoff skill 的 done 子指令收尾時改 `done` 並與回覆成對 `git mv` 至 `docs/handoffs/archive/`，屬授權歸檔、掃描規則已豁免；停放待上線時改 `awaiting-release`、經 release 子指令退回待確認時改回 `open`，兩者都是頂層原地修改、不新增掃描豁免，修改到確認 commit 之間不執行 kunsu-inbox skill，見 ADR 021）與 `corrected_by`
   ```

2. 工作流程第 6 步（交棒後不追蹤實作進度）的括號

   舊句：

   ```text
   （例外僅限 Invariant #5 的生命週期 metadata 維護——如第 7 步的 done 收尾、更正交接的 `corrected_by` 補記）
   ```

   新句：

   ```text
   （例外僅限 Invariant #5 的生命週期 metadata 維護——如第 7 步的 done 收尾、停放待上線與退回待確認、更正交接的 `corrected_by` 補記）
   ```

3. 工作流程第 7 步的最後一句（新句在原句後接上批次收件與待上線的指路）

   舊句：

   ```text
   收尾無論經 handoff skill 的 done 子指令或手動執行等效步驟，歸檔前查核清單以 handoff SKILL.md done 段為準、不豁免（見 CONCEPTS「done 收尾」詞條）。
   ```

   新句：

   ```text
   收尾無論經 handoff skill 的 done 子指令或手動執行等效步驟，歸檔前查核清單以 handoff SKILL.md done 段為準、不豁免（見 CONCEPTS「done 收尾」詞條）。多份回覆同時待收件時，以 handoff skill 的 done 子指令一次傳入多份（或不傳入、從清單選取）走**批次收件**：逐份驗收，每份由使用者給一個去向——收尾歸檔／停放待上線／留在信箱，不提供一次定多份的選項（結案代表使用者驗收過該份回覆的內容）。staging 已驗收、只等上線決定的交接，去向給**停放待上線**：本體 `status` 改為 `awaiting-release`（待上線），交接留在頂層不歸檔、依賴它的交接視同依賴已滿足，來源 todo 與沉澱訊號留到上線後歸檔時再查（來源 todo 的「已解決」要對應功能真的上了正式環境）。上線後以 handoff skill 的 release 子指令批次歸檔；主管否決或擱置上線、或待上線的交接收到新回覆需要重新驗收時，以同一子指令退回待確認（本體改回 `open`）。待上線只由本 session 經使用者驗收後標記，回覆方不得自標（ADR 021）。
   ```

4. 回覆信箱協議「交接文件本體」的括號

   舊句：

   ```text
   （例外僅限 frontmatter 生命週期 metadata——done 收尾的 `status` 更新與歸檔搬移、更正交接的 `corrected_by` 補記，見 Invariant #5 與工作流程第 7 步）。
   ```

   新句：

   ```text
   （例外僅限 frontmatter 生命週期 metadata——done 收尾的 `status` 更新與歸檔搬移、停放待上線與退回待確認的 `status` 更新、更正交接的 `corrected_by` 補記，見 Invariant #5 與工作流程第 7 步）。
   ```

5. 回覆信箱協議「回覆檔 status 值域」的值域開頭

   舊句：

   ```text
   `status` 可能值 `submitted`（預設，已完成待發起方確認）／`partial`（部分完成，後續會再回報）／`blocked`
   ```

   新句：

   ```text
   `status` 可能值 `submitted`（預設，已完成待發起方確認；工作已完成、只等上線決定時也用此值並標 `verify: needs-deploy`）／`partial`（部分完成，後續會再回報；只用於工作尚未完成）／`blocked`
   ```

6. 回覆信箱協議「回覆檔 status 值域」的分類句

   舊句：

   ```text
   據此把交接分類為未接手／部分完成／已回覆待確認並顯示驗收標籤。
   ```

   新句：

   ```text
   據此把交接分類為未接手／部分完成／已回覆待確認並顯示驗收標籤（本體 `status` 為 `awaiting-release` 者以本體狀態為準，列為待上線）。
   ```

7. 回覆信箱協議 tripwire 段的括號結尾

   舊句：

   ```text
   三個信箱的授權歸檔搬移均已被掃描規則豁免。）
   ```

   新句：

   ```text
   三個信箱的授權歸檔搬移均已被掃描規則豁免。停放待上線與退回待確認是本 session 對頂層交接本體的原地修改，不在豁免內：確認 commit 被取消時，本體未 commit 的修改會觸發 tripwire，屬預期訊號，以補 commit 收斂。）
   ```

**CONCEPTS.md（選用）**：軍師的 `CONCEPTS.md` 同樣有「交接文件」與「交接依賴圖」詞條描述舊規則，一致性檢查不檢查這兩處。要一併更新時，對照 `skills/kunsu-init/assets/templates/kunsu-concepts.md` 的「交接文件」「交接依賴圖」兩個詞條改寫，並把同檔的「批次收件」「待上線」兩個詞條複製到該軍師的 `CONCEPTS.md`。各軍師的 CONCEPTS 可能已自行改寫過，先比對再改。

## Codex 子專案啟用回覆即推播

子專案跑 Codex 時，預設 sandbox 擋掉 herdr 的通訊 socket，`push-notify.sh` 回報 `PUSH: skipped herdr-error`，軍師收得到回覆檔但收不到即時通知。要啟用，須讓這一支腳本在 sandbox 外執行。這是選用設定，取捨與殘餘風險見 [ADR 022](../adr/2026-12-20-adr-candidate-022-herdr-push-carrier.md) 威脅模型第 6 項的修訂註記。

1. 在 `~/.codex/rules/default.rules` 加一行，路徑換成你機器上 handoff skill 的部署位置（絕對路徑，不用 `~` 或 `$HOME`）：

   ```
   prefix_rule(pattern=["bash", "/Users/<你>/.agents/skills/handoff/scripts/push-notify.sh"], decision="allow")
   ```

2. 重新啟動子專案的 Codex session，使規則檔重新載入。
3. 驗證：請 Codex 以 handoff skill 回覆一份交接，看回報中的結果行。
   - `PUSH: sent <pane>`：規則命中，腳本已在 sandbox 外執行。
   - 仍為 `PUSH: skipped herdr-error`：Codex 組出的指令與規則的字面不符（例如路徑寫成 `~/...`），或該版 Codex 對命中規則的指令仍套用 sandbox。改請 Codex 以提權重跑同一道指令，在核准提示選擇永遠允許，由 Codex 自行寫入與它實際指令相符的規則。
   - 其他 `skipped` 原因（`no-pane`、`not-waiting`、`no-input-row` 等）：腳本已連上 herdr，跳過的原因在收方，與 sandbox 無關。

注意事項：

- 只放行這一支腳本。不要把 `~/.config/herdr/` 列入 Codex 的可寫根——列入後 sandbox 內任何指令都能對任意 pane 送出任意文字。
- 以 `install.sh --link` 部署、且 kunsu repo 位於 Codex 可寫根內時，不要套用本設定——此時 sandbox 內的指令可以改寫腳本本體，放行規則等於放行任意程式。
- 派發方向（軍師跑 Codex）與上報方向（kunsu-report skill 呼叫同一支腳本）同理，同一條規則即涵蓋。

## 延伸操作

- **kunsu-list skill**：快速回顧目前有哪些子專案登記在哪個軍師底下。純唯讀、不需 git 身分，任何目錄（含多 repo 父層 workspace）皆可執行，含 stale entry 偵測與當前位置標記。
