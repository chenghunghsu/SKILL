## Claude Code

- 使用原生 Skill、AskUserQuestion 與 Agent 工具。專案 CLAUDE.md、路徑規則和本機權限繼續生效。
- 全域技能入口為 `~/.claude/skills`，代理在 `~/.claude/agents`，Hook 在 `~/.claude/settings.json`。
- 使用目前選定的主模型。獲准委派時，重大抗辯優先 Opus，程式與測試可用 Sonnet，例行搜尋整理可用 Haiku。
- 若模型不可用則沿用可用模型，說明影響獨立審查的限制。單步小事不必委派。
- 除錯可用 systematic-debugging，效能退化或多假設調查可用 diagnosing-bugs。按需採用 Superpowers 的 TDD 方法，遵循共用驗證規則。
- 重疊的舊版系統流程、grilling、prototype 或額外 PR 審查只在明確點名時用。保留原生記憶與外掛，不跨帳號同步。
