---
name: test-code-cleanup
description: 臨時驗證腳本（為了重現問題或確認修改而臨時寫的 test_*.py、scratch 腳本、暫存資料與日誌）執行後必須立即刪除，絕不提交到 Git。專案正式測試目錄（如 tests/）內的測試、TDD 或驗收條件產生的測試不在此限，要保留。
---

# 臨時測試程式碼清理規則

## 先分清楚兩種測試

| 類型 | 判斷方式 | 處理 |
|---|---|---|
| **臨時驗證腳本** | 為了重現 bug、確認修改、試 API 而臨時寫的；放在專案根目錄、scratchpad 或任何正式測試目錄以外的位置 | 跑完**立即刪除**，不 commit |
| **正式測試** | 放在專案既有的測試目錄（`tests/`、`test/`、`src/test/`、`__tests__/` 等），或由 TDD、驗收條件、`superpowers:test-driven-development` 產生 | **保留並 commit** |

拿不準時，看專案裡同類測試平常放在哪裡：跟著既有慣例放進正式目錄的就是正式測試。還是不確定就問使用者，不要自己刪。

## 臨時驗證腳本的規則

- 優先寫在 scratchpad 目錄，不要寫進專案，這樣就沒有清理問題。
- 不得不寫進專案時（例如需要 import 專案模組），檔名加 `tmp_` 或 `scratch_` 前綴，方便辨識。
- 執行完、回報結果後，**立即刪除**該檔案。
- 一併清掉它產生的暫存資料、日誌、輸出檔。
- 不得 `git add` 臨時腳本。

## 刪除時的安全規則

- **只刪自己這次建立的檔案，逐一指名刪除。**
- 禁止用萬用字元刪測試，例如 `rm test_*.py`、`rm *_test.kt`、`rm -rf tests/`：會連正式測試一起刪掉。
- 刪除前用 `git status` 確認該檔案是未追蹤的新檔（`??`）。已被 git 追蹤的檔案不是臨時腳本，不要刪。
- 專案不是 git repo 時，只刪本次對話中自己用 Write 建立、且有 `tmp_`／`scratch_` 前綴或位於 scratchpad 的檔案；其他一律不刪。

## 流程

1. 建立臨時腳本（優先放 scratchpad）
2. 執行並記錄結果
3. 向使用者回報結果
4. `git status` 確認是未追蹤檔 → 指名刪除
5. 清理副作用（暫存檔、日誌、測試資料）

## 範例

```bash
# 1. 寫在專案內（需要 import 專案模組時）
Write tmp_verify_sms.py

# 2. 執行
python tmp_verify_sms.py      # → 6/6 通過

# 3. 確認是未追蹤的新檔再刪
git status --short tmp_verify_sms.py   # → ?? tmp_verify_sms.py
rm tmp_verify_sms.py
```

## 例外

- 使用者明確要求保留臨時腳本 → 保留，但提醒使用者移到正式測試目錄或加進 `.gitignore`。
