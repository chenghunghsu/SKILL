---
name: git-worktree-workflow
description: 同一 Git 倉庫有多個工作階段或功能同時開發，需隔離目錄與分支時使用。
---

# 並行開發

循序工作沿用原目錄。並行時保留主目錄的 main，每條工作線各用一個 worktree，避免切換分支影響別人。

## 啟動順序

1. 第一個指令是 `git worktree list`。核對分支、未提交變更、授權及目標路徑。已有合適且閒置的目錄就沿用。
2. 確認需要新目錄且已獲授權，才執行一次 `git worktree add`。分支已被占用時另選分支，不強制簽出。

```bash
git worktree list
# 確認後，為新分支建立目錄
git worktree add -b feat/report ../repo-report
```

若採用既有空閒分支，第二步改用 `git worktree add ../repo-report feat/report`。

## 開始與收尾

進入目標目錄後用 `git status --short --branch` 核對分支與變更，再開始工作。
不要在其他工作階段使用中的目錄切換分支、提交或重設。
建立 worktree、修改忽略清單、提交、合併、推送及清理都依使用者授權與專案規則。外掛預設步驟不授權這些操作。
