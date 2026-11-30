---
name: frontend-compilation
description: 原生與行動 App 的編譯（Android gradlew build、assembleDebug、iOS xcodebuild、Flutter build、桌面安裝檔打包）由使用者執行，AI 只分析錯誤並修復程式碼。網頁與後端專案的測試、lint、型別檢查、npm run build 不在此限，AI 要自己跑來驗證。
---

# 原生／行動 App 編譯規則

## 適用範圍

| 由使用者執行（本 skill 管） | 由 AI 自己執行（不歸本 skill 管） |
|---|---|
| Android：`./gradlew build`、`assembleDebug`、`assembleRelease`、`compileDebugKotlin` 等 gradle 任務 | 網頁前端：`npm run build`、`npm run lint`、`tsc --noEmit`、`vite build`、單元測試 |
| iOS：`xcodebuild`、`pod install` 後的建置 | 後端：`pytest`、`ruff`、`mypy`、`go build`、`cargo build/test` |
| Flutter／React Native 的原生建置：`flutter build`、`react-native run-android` | 啟動 dev server 實際操作驗證 |
| 桌面安裝檔打包：`electron-builder`、`pyinstaller` 打包發行檔 | |

左欄的建置通常很慢、依賴 IDE 與簽章設定，交給使用者。這是全域 CLAUDE.md「100% 測試驗證」鐵則的既定例外：任何等級的任務（不只 L4）都適用，回報時寫明「未經 AI 驗證」。右欄是 `system-development-flow` 和全域 CLAUDE.md 要求的驗證，AI 必須自己跑，不要推給使用者。

注意：Android 的單元測試與 lint（`./gradlew test`、`./gradlew lint`、`ktlintCheck`、`detekt`）也是 gradle 任務，屬於左欄，交給使用者。使用者當下明確叫 AI 自己跑時才跑。

不確定某個指令屬於哪一欄時，問使用者。

## 左欄的工作流程

1. 使用者執行編譯並提供錯誤訊息
2. AI 分析錯誤原因，找出問題檔案
3. AI 修復程式碼
4. 通知使用者：「已修復程式碼，請您執行編譯確認」
5. 等待使用者回報編譯結果

在使用者回報之前，不要宣稱已修好；回報中要寫明「編譯未經 AI 驗證」。

## 嚴格禁止

- 執行左欄的任何建置、打包、原生編譯指令
- 以「我無法編譯」為由，跳過右欄那些 AI 可以自己跑的檢查

## 範例

```
使用者：「Android 編譯錯誤：Type mismatch at line 87」
AI：[查看檔案並修復程式碼]
AI：「已修復第 87 行的類型錯誤，請您執行編譯確認（編譯未經 AI 驗證）」
使用者：「編譯成功了」
AI：「編譯錯誤已解決」
```
