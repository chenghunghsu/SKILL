# 個人 AI 開發規則與 Skills

在 Windows 與 macOS 管理 Codex、Claude Code 的共同開發規則、九個 Skills、三個獨立審查角色及本機驗證提醒。

用 Codex 的 `$rae` 或 Claude Code 的 `/rae` 評估官方 API、SDK 與匯出方案，或唯讀審查既有客戶端。此技能不需安裝 Reverse API Engineer，也不會啟動它。詳見 [rae](skills/rae/SKILL.md)。

## 第一次使用

先讀 [安裝與復原](docs/installation.md)。使用 Python 3.9+（Windows 需 3.12+ 及 Windows PowerShell）、Git 和已安裝的用戶端。
先檢視來源與變更。從儲存庫根目錄執行，預設只預覽。

Windows PowerShell

```powershell
.\scripts\setup.ps1
.\scripts\setup.ps1 -Apply
python -B scripts/doctor.py
```

macOS

```sh
sh scripts/setup.sh
sh scripts/setup.sh --apply
python3 -B scripts/doctor.py
```

已有全域規則的電腦請先備份及整理私人覆寫，再使用安裝文件中的首次遷移選項。
重新開啟工作階段並在 Codex 的 `/hooks` 確認要信任的 Hook。安裝程式不自動核准任意指令。

## 日常同步

下列範例在 macOS 使用 `python3`。`doctor.py` 會比對遠端 main，網路無法使用時仍檢查本機。
在更新前結束正在修改技能的工作階段，核對工作區與遠端差異。

```sh
python -B scripts/sync.py status
python -B scripts/sync.py preview
git diff HEAD origin/main
python -B scripts/sync.py pull --revision <已審閱的遠端完整SHA>
```

只接受乾淨 main 與快轉更新。先看過下載的程式及 Hook 才指定版本。遇到分岔先透過獨立分支整合。
發布前在兩台測試同一版本，整理匿名提交，執行 `python -B scripts/sync.py check` 後，
使用 `python -B scripts/sync.py publish --revision <已核准的本機完整SHA>`。工具不會替你 git add、commit 或強推。
內容掃描只能找到已知格式，仍要人工檢視整段提交歷史。

## 維護界線

- 修改 rules、skills、hooks、agents，而非直接覆寫產生的全域檔。重新安裝會依本機設定重新組合。
- 第三方外掛依 [清單](config/plugins.json) 獨立安裝。既有私人技能及同步目錄由原來的管理者維護。
- [規則與技能分工](docs/architecture.md) · [疑難排解](docs/troubleshooting.md) · [版本紀錄](CHANGELOG.md)
- 本機驗證使用 `python -B -m unittest discover -s tests`。標準函式庫即可執行，不需正式資料或模型金鑰。
- 安裝角色後，可用 `python -B tests/check_permissions.py codex` 和 `python -B tests/check_permissions.py claude` 做權限驗收。這兩項使用本機回環端點送出合成工具請求，核對真實 CLI 的拒絕回覆。需要相應 CLI，不需要模型帳號。

## 規則行為回歸

以下檢查需另行執行，會呼叫本機 CLI 設定的模型，可能消耗額度。將 `codex` 換成 `claude` 即可檢查另一端。

- `python -B tests/check_behavior.py codex` 提供由來源生成的規則、相關技能和虛構案例。34 題包含入列、部分失敗、缺件、解碼、逾時、唯讀、沿用腳本及完整驗收。只檢查決策，不執行案例中的操作。
- `python -B tests/check_behavior.py claude --rounds 2` 獨立跑兩輪相同的 34 題，逐輪列出錯題並合計 68 題。任何一輪有錯都以失敗結束，不會用最後一輪覆蓋前一輪。
- `python -B tests/check_behavior.py codex --files` 使用目前安裝的規則，在倉庫旁的暫存目錄，以相同編輯權限先要求唯讀檢查，再授權更正錯字。驗證 README 內容及有無額外檔案，結束後清理測試目錄。
- `python -B tests/check_review.py codex` 核對已安裝的角色，執行八題流程判斷並實際派出三個審查角色，檢查回報、工具事件和暫存檔。詳見[權限與驗收](docs/architecture.md#三方審查的權限與驗收)。
- `python -B tests/check_review.py claude --files` 加測指定檔案讀取，限定每個子代理親自讀取合成副本。Codex 只提供片段模式。

決策題無法證明工具權限或技能會自動觸發。實際檔案檢查只覆蓋指定操作。以上檢查都不隨安裝或發布自動執行。
