## 文件體系

檔案是系統唯一可靠的記憶。

```
CLAUDE.md                       專案入口，每次都會被讀（目標 150 行內）
docs/
  product/scope.md              範圍、不做的事、成功指標
  domain/glossary.md            詞彙表
  domain/model.md               實體、狀態機、業務規則
  architecture/overview.md      模組地圖、依賴方向、資料流
  architecture/modules/*.md     各模組的職責、介面、資料
  adr/NNNN-標題.md              架構決策紀錄
  roadmap.md                    切片清單、依賴與狀態
  runbook/*.md                  部署、回滾、備份還原、故障處理
  superpowers/specs/*.md        切片規格（superpowers 慣例，沿用不另開）
  superpowers/plans/*.md        實作計畫（superpowers 慣例，沿用不另開）
```

專案已有其他慣例（例如 `docs/DATABASE_SCHEMA.md`）時沿用既有位置，在 CLAUDE.md 的文件索引寫明，不要另開第二份。

**格式**：上面這些檔案都進 git，一律用 Markdown（符合全域開發規範「進 Git diff 的文件保持 Markdown」）。在決策關卡要給使用者審閱的東西（架構方案比較、範圍總覽、畫面示意），可另外產出 HTML 檢視版給使用者看，但以 Markdown 檔為準，HTML 不進 repo。

### 更新規則

- 變更影響既有規範時，同步相關入口和文件。L1–L3 只更新受影響內容。
- 決策改變時新增 ADR，並把舊的標記為「已取代」，不改寫歷史。
- 工作階段結束前更新 `docs/roadmap.md` 的狀態。
- 推測的內容標註「待確認」，不要寫成事實。

### CLAUDE.md 範本

CLAUDE.md 是入口，不是百科。每次都會被讀，所以只放每次都需要的資訊，細節用路徑指出去。

```
# <專案名稱>
<一句話：替誰解決什麼問題>

## 技術棧與版本
## 目錄結構
## 常用指令（啟動、測試、lint、型別檢查、建置、遷移）
## 模組索引（模組、職責、說明檔路徑）
## 開發規則（命名、分層、禁止事項）
## 文件索引
## 目前狀態（進行中的里程碑與切片 → 指向 docs/roadmap.md）
```

### ADR 範本

```
# ADR-NNNN：<決策標題>
- 狀態：提議／已採納／已取代（由 ADR-NNNN）
- 日期：
- 決策者：

## 背景
## 選項與取捨
## 決定
## 後果（包含日後要改變的成本）
```
