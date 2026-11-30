---
name: task-level-check
description: Use when user requests any code change, feature implementation, bug fix, refactoring, or development task - before any implementation begins, classify task difficulty and confirm workflow level with user via AskUserQuestion
---

# Task Level Check

## Overview

使用者偏好依任務難度動態調整工作流程，避免簡單任務被 superpowers 完整流程拖慢。每次收到開發任務時，先評估難度等級並用 AskUserQuestion 詢問確認，再依確認結果決定要走多少流程。

## When to Use

**觸發時機**：使用者提出任何下列類型的請求時
- 改程式碼（修文字、改變數、改邏輯）
- 修 bug
- 新增功能
- 重構
- 加 API、加頁面、加欄位
- 資料庫變更
- 架構調整

**不觸發**：
- 純查詢/調查（「幫我看一下 X 是什麼」「列出 Y」）
- 純說明/解釋（「這段在做什麼」）
- 已經明確指定流程（使用者已說「直接改」「走完整流程」「跳過 brainstorming」等，或帶有全域 CLAUDE.md 的執行意圖關鍵字，見 When NOT to Ask）
- 接續對話中已確認過等級的後續修改

## Process

```dot
digraph flow {
    "收到開發任務" [shape=box];
    "使用者已指定流程?" [shape=diamond];
    "依使用者指定執行" [shape=box];
    "評估難度 L1-L4" [shape=box];
    "AskUserQuestion 確認" [shape=box];
    "依確認等級執行" [shape=doublecircle];

    "收到開發任務" -> "使用者已指定流程?";
    "使用者已指定流程?" -> "依使用者指定執行" [label="是"];
    "使用者已指定流程?" -> "評估難度 L1-L4" [label="否"];
    "評估難度 L1-L4" -> "AskUserQuestion 確認";
    "AskUserQuestion 確認" -> "依確認等級執行";
}
```

## Difficulty Levels

| Level | 範圍 | 流程 |
|---|---|---|
| **L1 極簡** | 改字、改顏色、改變數、typo、單行調整 | 直接 Edit，不思考設計，不寫新測試，不寫新文檔（既有文件有記錄被改的內容時，同步那一處） |
| **L2 小型** | 單一 bug 修復、單檔小功能、加單一畫面欄位/按鈕（不動資料庫 schema） | 簡短說明動作 → 直接做 → 驗證 → 完成回報，不寫 spec |
| **L3 中型** | 跨 2-5 檔修改、新 API 端點、新頁面、小重構 | 口頭講 2-3 句方案 → 等使用者 OK → 實作 → 完成驗證 |
| **L4 大型** | 新模組、資料庫 schema 變更、架構重構、不可逆操作、付款流程 | 交給 `system-development-flow` 主導（內含 brainstorming → spec → plan → TDD → verify） |

## Classification Hints

判斷等級時的線索：

**指向 L1**：
- 任務描述含「改成」「換成」「把 X 變 Y」且只涉及一個值
- 修 typo、改翻譯、改 placeholder、改顏色/間距

**指向 L2**：
- 「修這個 bug」「為什麼 X 沒作用」（單一錯誤）
- 「加一個按鈕做 X」「表單多一個欄位」（單一檔案、不動資料庫；要新增資料表欄位就屬 L4 的 schema 變更）

**指向 L3**：
- 「新增 X 功能」（會牽涉前後端）
- 「重構 X」（單一模組內）
- 「整合 X API」

**指向 L4**（這是分級依據；會不會停下提計畫，另依全域 CLAUDE.md 的毀滅性變動定義：只有刪除或覆寫既有 schema、API 契約等才強制停，單純新增欄位或資料表不算）：
- 刪除或覆寫超過 3 個核心模組
- 資料庫 schema 變更（新增/刪除/修改欄位）
- API 介面合約變更
- 架構層級重構
- 任何不可逆操作（資料遷移、刪資料、改付款）

**模糊地帶優先選低一級**詢問，使用者覺得不夠再升級比較不浪費時間。

## How to Ask

使用 AskUserQuestion 工具，**只問一題**，header 用「任務等級」，4 個選項對應 L1-L4：

範例 prompt 結構：
```
question: "這個任務我評估是 L2（單一 bug 修復）。要走哪個等級的流程？"
header: "任務等級"
options:
  - label: "L2 小型（推薦）"
    description: "簡短說明後直接做並驗證，不寫 spec"
  - label: "L1 極簡"
    description: "直接動手，不解釋"
  - label: "L3 中型"
    description: "先口頭講方案再做"
  - label: "L4 完整流程"
    description: "交給 system-development-flow：依規模走完整流程或小變更模式"
```

**規則**：
- 推薦的等級放第一個並標「（推薦）」
- description 用 1 句話講該等級做什麼
- 不要 multiSelect

## How to Act on Each Level

### L1 執行模式
- 直接 Edit / Write，不講方案
- 完成只回一句話「已改 X」+ 檔案連結
- 不寫新的正式測試、不提 commit；沒有可跑的既有測試或檢查時，寫臨時驗證腳本，跑完依 `test-code-cleanup` 刪除
- 被改的內容記錄在 ADR 裡時，這等於改決策，升為 L4
- 專案的 CLAUDE.md 或 docs 有記錄被改的內容（例如常數、規則、指令）時，同步那一處；沒有就不動文件
- 仍要做一次最小驗證（跑相關的既有測試，或語法／型別檢查），符合全域 CLAUDE.md 的測試驗證鐵則

### L2 執行模式
- 開頭一句說明要做什麼
- 直接動手
- 完成時回報改了什麼、影響哪些檔案
- 不寫 spec、不寫 design doc
- 仍要驗證：跑相關的既有測試；沒有現成測試就寫臨時驗證腳本，跑完依 `test-code-cleanup` 刪除
- 專案的 CLAUDE.md 或 docs 有記錄被改的內容時，同步受影響的文件

### L3 與正式測試
- L3 改到一個還沒有任何正式測試的區域時，先替該區域補最基本的正式測試（放在專案的測試目錄），再動手。L1、L2 不需要

### L3 執行模式
- 先用 2-3 句講方案（架構/檔案/做法）
- 等使用者一句 OK 再動手
- 完成後簡述變更 + 提醒測試重點
- 不寫獨立 spec/plan 檔

### L4 執行模式
- 載入 `system-development-flow`，由它主導：階段、文件、決策關卡都依它
- superpowers 的 brainstorming → writing-plans → TDD → verify 是它呼叫的步驟，不另外走一套
- 套用 CLAUDE.md 的紅藍軍對抗協議

## When NOT to Ask

省略詢問的情形：
- 使用者明確說「快速」「跳過流程」→ 不問，依自己評估的等級用最精簡的方式執行（不是一律當 L1）；屬毀滅性架構變動時仍先提計畫
- 指令開頭有 `[sudo]` 或 `[快]` → 不問、不提計畫，直接執行（全域 CLAUDE.md 模式 C，連毀滅性變動也不停）
- 含全域 CLAUDE.md 的執行意圖關鍵字（實作、處理、直接做、馬上做、幫我做、不用計畫、直接改、修一下、套用、執行）→ 不問，依自己評估的等級直接執行；但若屬全域 CLAUDE.md 定義的毀滅性架構變動，仍先提計畫（模式 B）。評為 L4 時，`system-development-flow` 以「快速模式」執行
- 要從零規劃系統、盤點沒有 CLAUDE.md 的專案、整頓 CLAUDE.md → 不問，直接交給 `system-development-flow`
- 使用者明確說「走完整流程」「/superpowers:brainstorming」→ 直接 L4
- 同一輪對話內已確認過等級的後續延伸（例如剛確認 L2 修了 bug，使用者說「再順便改 X」且明顯同範圍）→ 沿用同等級
- 純調查/查詢任務（不會動程式碼）→ 不問，直接答

## Red Flags

| 想法 | 對策 |
|---|---|
| 「這個太明顯了不用問」 | 還是要問，使用者偏好控制 |
| 「使用者上次選 L2，這次直接套 L2」 | 跨對話不沿用，新任務重新問 |
| 「我已經開始寫了再補問」 | 動手前問，不要先做 |
| 「問了顯得我不專業」 | 使用者要的就是這個確認步驟 |
