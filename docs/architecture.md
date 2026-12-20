# 規則與技能分工

`rules/core.md` 加上模型規則、平台規則和本機覆寫，由 scripts/render_rules.py 組成兩份全域檔。
Codex 讀 `~/.codex/AGENTS.md` 與 `~/.agents/skills`。Claude 讀 `~/.claude/CLAUDE.md` 與 `~/.claude/skills`。
兩端的技能連結指向同一棵 Git 工作樹。修改會即時影響兩個工具，開發新版本請先用不同工作目錄。

| Skill | 職責 |
|---|---|
| task-level-check | 依完整語義區分唯讀和 L1–L4 |
| system-development-flow | 大型系統、盤點、決策紀錄、架構和驗收 |
| document-generation | 大綱、格式及文件交付 |
| frontend-compilation | 原生與網頁建置分工 |
| test-code-cleanup | 測試資料隔離和臨時檔清理 |
| git-worktree-workflow | 同時進行的多條工作線 |
| adversarial-review | 三位獨立審查者及適用條件 |
| ui-design-workflow | 介面設計與驗證 |

## Hook 與資料

[Claude 事件](https://code.claude.com/docs/en/hooks) 與 [Codex 事件](https://learn.chatgpt.com/docs/hooks) 分別註冊在原生 JSON，保留無關設定。
SessionStart 注入簡短的 [Fable 協議](../harness/SOURCE.md)。UserPromptSubmit 更新本輪語言偏好。
PostToolUse 記錄已知編輯和測試事件。Claude 同時使用 PostToolUseFailure。Stop 與 SubagentStop 最多提示一次。
狀態目錄 `~/.ai-workflow/events` 只存工作階段雜湊檔名、布林值與測試狀態，不儲存原始指令及對話。
Shell 間接寫檔、複合指令及未知工具格式可能漏判或出現保守提醒。測試退出碼不能取代對實際結果的判斷。
