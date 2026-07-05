# 主力機安裝 runbook（策略 B：Fable 為主・獵犬為輔，全域）

在**主力開發機**上照這份做。前提假設：Windows + Git Bash（`bash`）+ `python` 皆在 PATH；本 `SKILL` repo 已 clone 且 origin = `chenghunghsu/SKILL`。
下文 `<SKILL>` = 你主力機的 SKILL repo 路徑；`<WT>` = 要新建的 worktree 路徑（建議 `<SKILL>-fable`）。

---

## 0. 前置檢查（Git Bash 執行）

```bash
git --version && python --version && bash --version | head -1
```
`python` / `bash` 任一缺 → 先補裝，否則 hook 不會動。

## 1. 取得分支 + 建 worktree

```bash
cd <SKILL>
git fetch origin
git worktree add <WT> fable-harness
cd <WT>
git ls-files --eol fable/hooks/     # .sh/.py 應顯示 w/lf；若見 w/crlf 停下處理
```

## 2. 備份全域設定（務必先做）

```bash
mkdir -p ~/.claude/backups
S=$(date +%Y%m%d_%H%M%S)
cp ~/.claude/settings.json ~/.claude/backups/settings.json.bak_$S
cp ~/.claude/CLAUDE.md     ~/.claude/backups/CLAUDE.md.bak_$S
ls -l ~/.claude/backups/           # 確認兩個備份存在再往下
```

## 3. Junction：skill + agents（cmd，因 mklink 屬 cmd）

```bat
cmd /c mklink /J "%USERPROFILE%\.claude\skills\adversarial-review" "<WT>\adversarial-review"
```

agents 分兩種情況：
- **`~/.claude/agents` 不存在**（本機當初就是）→ 直接 junction 整個目錄：
  ```bat
  cmd /c mklink /J "%USERPROFILE%\.claude\agents" "<WT>\fable\agents"
  ```
- **`~/.claude/agents` 已存在且有你其他 agent** → **不要** junction 整個目錄（會衝突），改複製 3 個檔進去：
  ```bash
  cp <WT>/fable/agents/{skeptic,red-team,simplifier}.md ~/.claude/agents/
  ```

## 4. settings.json：加 3 個 hook（附加，不動既有鍵）

編輯 `~/.claude/settings.json`，在最外層物件加入 `hooks`（路徑用正斜線、`<WT>` 換成實際路徑）：

```json
"hooks": {
  "SessionStart":     [{ "hooks": [{ "type": "command", "command": "bash <WT>/fable/hooks/inject_protocol.sh" }] }],
  "UserPromptSubmit": [{ "hooks": [{ "type": "command", "command": "bash <WT>/fable/hooks/prompt_nudge.sh" }] }],
  "Stop":             [{ "hooks": [{ "type": "command", "command": "python <WT>/fable/hooks/verify_gate.py" }] }]
}
```
> 路徑無空格才可不加引號；若你的 `<WT>` 含空格，改用 exec 形式：`"command":"bash","args":["<WT>/fable/hooks/inject_protocol.sh"]`。

## 5. 換上瘦身 CLAUDE.md

```bash
cp <WT>/fable/CLAUDE.slim.md ~/.claude/CLAUDE.md
```

---

## 6. 驗證（三個綠燈，缺一不可）

1. **重開一個 Claude Code session**，問：`What's your protocol codename?`
   → 應答 **`FABLE-PROTOCOL-V1-CANARY`**（證明 SessionStart hook 通）
   ✗ 若沒反應：hook-runner 的 PATH 找不到 `bash`。改用 `bash` 絕對路徑（如 `"C:/Program Files/Git/bin/bash.exe" <WT>/.../inject_protocol.sh`）或 exec 形式重試。
2. 隨手改一個 `.py`、**不跑測試**就想結束回合 → 應被 `verify_gate` **擋一次**（證明 Stop hook 通）。回「本輪不需測試」即放行。
   ✗ 若沒擋：確認 `python` 可執行、Stop hook 路徑正確。
3. 對 Claude 說「用 adversarial-review 審查〈某結論〉」→ 應**平行派出** skeptic / red-team / simplifier（證明 skill + agents 通）。

三個都綠 = 安裝成功，開始「跑一陣子」。

---

## 7. 卸載 / 回滾

```bash
# 還原全域設定
cp ~/.claude/backups/settings.json.bak_<S> ~/.claude/settings.json
cp ~/.claude/backups/CLAUDE.md.bak_<S>     ~/.claude/CLAUDE.md
# 移除 junction（rmdir 只刪連結、不刪 worktree 內容）
cmd /c rmdir "%USERPROFILE%\.claude\skills\adversarial-review"
cmd /c rmdir "%USERPROFILE%\.claude\agents"          # 若當初是 junction 整個目錄才刪
# 移除 worktree
cd <SKILL> && git worktree remove <WT>
```

---

## 附註
- 主力機 `<SKILL>` 主工作區可停在 `main`，不受影響；Fable 只活在 `<WT>` worktree。
- 更新 Fable：先在 `<WT>` 對三個 hook `git diff` 逐行審，才手動同步；**不接 Miguok remote、不自動 pull**（見 `SOURCE.md`）。
- `[快]`/`[sudo]` 改 `.py`/`.ps1` 會多一道 `verify_gate` 減速帶（預期行為）；ComfyUI `.json` 不觸發。
