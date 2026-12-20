# Fable 整合
代理與協議改寫自 [Fable Harness](https://github.com/Miguok/fable-harness) 的 MIT 快照 `9b6ded23bd249ced04dd567a9d8ab59b55acafd2`，保留 [授權](LICENSE)。
納入 fable-harness 分支 3d34eb6 的按風險審查和減少每輪注入設計。全域規則保存詳細流程，SessionStart 只補簡短提醒。
事件適配器以本機工具事件取代解析對話檔。只維護一套啟用中的 Hook。上游更新須檢視差異及測試，不自動追蹤。