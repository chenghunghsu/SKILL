# Claude Code Skills

個人使用的 Claude Code 自訂 skills 集合，方便在多台開發機之間同步安裝。

每個 skill 是一個資料夾，內含一份 `SKILL.md`。Claude Code 啟動時會自動從 `~/.claude/skills/` 載入。

## 安裝

把需要的 skill 資料夾複製到 skills 目錄：

- macOS / Linux：`~/.claude/skills/`
- Windows：`C:\Users\<你的帳號>\.claude\skills\`

```bash
# 例：安裝全部自製 skill
git clone https://github.com/chenghunghsu/SKILL.git
cp -r SKILL/*/ ~/.claude/skills/
```

```powershell
# Windows PowerShell
git clone https://github.com/chenghunghsu/SKILL.git
Get-ChildItem .\SKILL -Directory | ForEach-Object { Copy-Item -Recurse $_.FullName "$env:USERPROFILE\.claude\skills\" }
```

## 自製 Skills（本 repo 收錄）

| Skill | 用途 |
|---|---|
| **document-generation** | 生成文檔前先提大綱並等使用者確認，禁止直接生成完整文檔 |
| **frontend-compilation** | 原生／行動 App（gradle、xcodebuild、flutter、桌面打包）由人編譯；網頁與後端的測試、lint、build 由 AI 自己跑 |
| **test-code-cleanup** | 臨時驗證腳本執行後立即刪除、不提交；專案正式測試目錄內的測試保留 |
| **task-level-check** | 收到開發任務先以 AskUserQuestion 確認任務等級（L1–L4），動態調整工作流程深淺 |
| **system-development-flow** | **主流程**（其他 skill 與它衝突時以它為準）。大型系統流程：既有專案盤點、CLAUDE.md 整頓、影響分析、ADR、垂直切片。只在 L4 或盤點時使用。改寫自 `ai-driven-system-development`，已和 superpowers 及本 repo 其他 skill 對齊 |

## 有在使用、但屬第三方（未收錄，請另行安裝）

下列 skill 不是自製，本 repo 不重製其內容，僅在此記錄以便在新機器上補齊：

| Skill | 說明 / 安裝方式 |
|---|---|
| **webapp-testing** | Anthropic 官方 skill，用 Playwright 測試本地 web app。從 Anthropic 的 skills 倉庫取得原始檔，放入 `~/.claude/skills/webapp-testing/` |
| **get-api-docs** | 透過 `chub` CLI 抓取第三方函式庫／API 的即時文件。需先安裝並設定 `chub` 工具後再使用 |
