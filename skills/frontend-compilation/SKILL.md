---
name: frontend-compilation
description: 前後端驗證、行動 App 編譯或桌面打包時使用，區分 AI 自行驗證和使用者負責的原生建置。
---

# 建置責任

| 情境 | 預設執行者 |
|---|---|
| Web 的 npm run build、vite build、型別檢查、單元測試、lint | AI |
| 後端 pytest、ruff、go test、cargo build/test 等 | AI |
| Android 所有 Gradle 任務，包括 lint、test、assemble、detekt | 使用者 |
| xcodebuild、Flutter 或 React Native 的原生建置、桌面安裝檔打包 | 使用者 |

判斷實際下游指令。npm 腳本若會啟動原生建置或部署，適用真正的操作邊界。
使用者當下明確指派 AI 執行原生任務時才執行。不同專案可保留更嚴格的安全限制。
仍要跑其他可驗證的檢查。回報具體結果，涉及未執行的原生任務時說明「編譯與測試未經 AI 驗證，請你執行確認」並提供適用指令。
未取得執行結果前，只能說明已修改與尚待驗證內容。
