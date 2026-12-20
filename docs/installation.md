# 安裝、遷移與復原

## 首次部署

1. 在穩定路徑放置 Git 工作區。Windows 用 Junction，macOS 用 symlink。不要在未審查的分支直接安裝。
2. 將既有規則、技能內容及連結目標、代理、Hooks、設定和 Git 工作區（含 staged、unstaged、untracked）備份到本機，驗證雜湊及還原。Git bundle 僅涵蓋提交歷史。
3. 從 config/local.example.json 複製到 `~/.ai-workflow/local.json`，只填本機規則與文件指引。不要放進密碼或金鑰。
4. 有既有規則時先執行 `python -B scripts/install.py --adopt` 檢查預覽。確認已保存舊版內容後才加上 `--apply`。此選項允許首次替換同名全域規則與角色，無法代替人工整理個人偏好。
5. 既有同名實體技能目錄會阻擋安裝。先比對並保全差異，只遷移確認過的目錄。第三方技能可放在本機 `~/.ai-workflow/external/<name>/` 供兩客戶端共用。
6. 安裝後跑 doctor，檢查 Codex /hooks、Claude /hooks 與 /skills。Codex 有 AGENTS.override.md 時，須檢查覆蓋來源。
7. 執行測試時一併驗證改動、測試失敗、測試通過及重複安裝。用新的工作階段驗證真實行為。

## 回滾

安裝前會將管理範圍內的原始檔案、連結目標及指紋寫入本機 `~/.ai-workflow/transactions`。
先執行 `python -B scripts/rollback.py` 預覽，確認無新修改後加上 `--apply`。還原遇到新修改會停止，保留差異後再處理。

若版本更新同時移動了技能或腳本，先保留新版工具副本，再切回舊版來源。原始連結目標必須已存在。
依照下列順序還原，避開正在工作的其他會話。

1. 核對目前分支與待保留的未提交變更，保存最新內容及上一版完整 SHA。
2. 保留現行 main，在舊 SHA 建立新的復原分支。若遷移前保留了 stash，確認識別碼與原始版本後使用 `git stash apply --index <識別碼>`，成功前保留 stash。
3. 用先前保留的新版 `scripts/rollback.py` 還原安裝交易。此工具只處理受管理檔案和連結，不會改寫 Git 歷史。
4. 比對備份、還原後設定與原始 Git 狀態，重開工作階段。未完成的交易可重試，不要手動抹除交易紀錄。
