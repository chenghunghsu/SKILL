# Fable Harness — vendored 快照

本目錄是 [Fable Harness](https://github.com/Miguok/fable-harness)（MIT 授權）的**選擇性 vendored 快照**，供本 `SKILL` repo 的 `fable-harness` 分支做「Fable 為主・獵犬為輔」實驗。

## Pin 資訊（供應鏈安全）

- **來源**：`https://github.com/Miguok/fable-harness`
- **Pin commit**：`9b6ded23bd249ced04dd567a9d8ab59b55acafd2`
- **原則**：**不接其 remote、不自動 `git pull`**。要更新時，先對三個 hook（`inject_protocol.sh`、`prompt_nudge.sh`、`verify_gate.py`）逐行 `git diff` 審過，才手動同步。當前快照已人工審閱：無網路外連、無 subprocess/eval、無破壞性檔案操作、無憑證存取。

## 收錄內容（非全量）

| 路徑 | 用途 |
|---|---|
| `hooks/inject_protocol.sh` | SessionStart hook：注入 FABLE-PROTOCOL（會 `cat` 同目錄 `fable_protocol.md`） |
| `hooks/prompt_nudge.sh` | UserPromptSubmit hook：每輪一行微提醒 |
| `hooks/verify_gate.py` | Stop hook：改碼未跑測試則 block 一次（fail-open） |
| `hooks/fable_protocol.md` | 協議全文（inject_protocol.sh 的依賴，必須同目錄） |
| `../adversarial-review/SKILL.md` | 多方抗辯 skill（top-level，供 junction 進 `~/.claude/skills/`） |
| `agents/{skeptic,red-team,simplifier}.md` | 抗辯三反方子代理 |
| `CLAUDE.slim.md` | 瘦身版全域 CLAUDE.md（「Fable 為主」版，canonical 來源） |
| `reference/{cognitive_rubrics,model_dispatch_rules}.md` | 參考文件（非 hook 依賴，收錄求完整） |
| `LICENSE` | 原專案 MIT 授權 |

## 全域啟用（策略 B）

> ⚠️ hooks / agents / CLAUDE.slim 皆以本 repo 路徑為準，**實驗期間 SKILL repo 需保持在 `fable-harness` 分支**；checkout 回 `main` 會使這些檔案消失、hook 失效。

1. **備份**：`~/.claude/settings.json`、`~/.claude/CLAUDE.md` → 時間戳副本
2. **skill**：junction `~/.claude/skills/adversarial-review` → `E:\PythonProject\SKILL\adversarial-review`
3. **agents**：junction `~/.claude/agents` → `E:\PythonProject\SKILL\fable\agents`
4. **hooks**：`~/.claude/settings.json` 加 3 條，絕對路徑指向 `fable\hooks\`（`.sh` 用 `bash`、`.py` 用 `python`）
5. **CLAUDE.md**：`CLAUDE.slim.md` 複製覆蓋 `~/.claude/CLAUDE.md`
6. **驗證**：重開 session 問「What's your protocol codename?」→ 應答 `FABLE-PROTOCOL-V1-CANARY`

## 卸載 / 回滾

1. 還原 `~/.claude/settings.json`、`~/.claude/CLAUDE.md` 備份
2. 移除 junction `~/.claude/skills/adversarial-review`、`~/.claude/agents`
3. `git checkout main`（或 `git branch -D fable-harness`）
