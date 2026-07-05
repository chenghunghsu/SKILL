# Fable Harness — vendored 快照

本目錄是 [Fable Harness](https://github.com/Miguok/fable-harness)（MIT 授權）的**選擇性 vendored 快照**，供「Fable 為主・獵犬為輔」實驗。

## 隔離架構（git worktree）

- **主工作區** `E:\PythonProject\SKILL`：常駐 `main`，承載既有 4 個 junction'd skill，**不受本實驗干擾**。
- **本 worktree** `E:\PythonProject\SKILL-fable`：常駐 `fable-harness` 分支，承載 Fable 全部檔案。全域設定（hooks/junction/CLAUDE.md）一律指向**本 worktree 路徑**。
- worktree 永遠停在 `fable-harness`，故主工作區可自由切換分支，**不會**弄斷 hook。

## Pin 資訊（供應鏈安全）

- **來源**：`https://github.com/Miguok/fable-harness`
- **Pin commit**：`9b6ded23bd249ced04dd567a9d8ab59b55acafd2`
- **原則**：**不接其 remote、不自動 `git pull`**。更新前先對三個 hook 逐行 `git diff` 審過才手動同步。當前快照已人工審閱：無網路外連、無 subprocess/eval、無破壞性檔案操作、無憑證存取。

## 收錄內容（非全量）

| 路徑（相對本 worktree 根） | 用途 |
|---|---|
| `fable/hooks/inject_protocol.sh` | SessionStart：注入 FABLE-PROTOCOL（`cat` 同目錄 `fable_protocol.md`） |
| `fable/hooks/prompt_nudge.sh` | UserPromptSubmit：每輪微提醒 |
| `fable/hooks/verify_gate.py` | Stop：改碼未跑測試則 block 一次（fail-open） |
| `fable/hooks/fable_protocol.md` | 協議全文（inject_protocol.sh 依賴，須同目錄） |
| `adversarial-review/SKILL.md` | 多方抗辯 skill（junction 進 `~/.claude/skills/`） |
| `fable/agents/{skeptic,red-team,simplifier}.md` | 抗辯三反方子代理 |
| `fable/CLAUDE.slim.md` | 瘦身版全域 CLAUDE.md（canonical 來源） |
| `fable/reference/*` | 參考文件（非 hook 依賴） |
| `fable/LICENSE` | 原專案 MIT 授權 |

## 全域啟用（策略 B）— 路徑一律用本 worktree

1. **備份** `~/.claude/settings.json`、`~/.claude/CLAUDE.md` → `~/.claude/backups/*.bak_<時間戳>`
2. **skill**：`mklink /J ~\.claude\skills\adversarial-review  E:\PythonProject\SKILL-fable\adversarial-review`
3. **agents**：`mklink /J ~\.claude\agents  E:\PythonProject\SKILL-fable\fable\agents`
4. **hooks**：`~/.claude/settings.json` 加 3 條，指向 `E:/PythonProject/SKILL-fable/fable/hooks/`（`.sh` 用 `bash`、`.py` 用 `python`）
5. **CLAUDE.md**：`fable/CLAUDE.slim.md` 覆蓋 `~/.claude/CLAUDE.md`
6. **驗證**：重開 session 問「What's your protocol codename?」→ 應答 `FABLE-PROTOCOL-V1-CANARY`

## 卸載 / 回滾

1. 還原 `~/.claude/settings.json`、`~/.claude/CLAUDE.md` 備份
2. 移除 junction：`rmdir ~\.claude\skills\adversarial-review`、`rmdir ~\.claude\agents`
3. 移除 worktree：`git worktree remove E:/PythonProject/SKILL-fable`
4. （可選）刪分支：`git branch -D fable-harness`
