# 報告檢查清單 — MySchedule（我的課表）｜學號 11446043

報告前與報告中逐項打勾。詳細講稿請看 `PRESENTATION_GUIDE.md`。

## A. 報告前（前一天）

- [ ] GitHub 儲存庫已設為 **Public**，用無痕視窗確認可以開啟
- [ ] 電腦已安裝 Python 3.10 以上（`py --version`）
- [ ] 在一般終端機（不是 VS Code）執行過一次 `py start.py`，確認瀏覽器會自動開啟
- [ ] 想要乾淨資料：停止伺服器 → 刪除 `db.sqlite3` → 再執行 `py start.py`
- [ ] `.venv\Scripts\python manage.py test` 全部通過（83 個測試）
- [ ] 記住示範密碼：**`Demo-Pass-2026!`**
- [ ] 依照 `PRESENTATION_GUIDE.md` 完整演練一次並計時

## B. 示範帳號

| 帳號 | 角色 | 密碼 |
|---|---|---|
| `superadmin` | 超級管理員 | `Demo-Pass-2026!` |
| `admin_demo` | 管理員 | `Demo-Pass-2026!` |
| `teacher_lin`／`teacher_chen`／`teacher_wang` | 教師 | `Demo-Pass-2026!` |
| `student_a`（已有 15 學分）／`student_b`（空白課表） | 學生 | `Demo-Pass-2026!` |

## C. 報告當天流程

**啟動**
- [ ] 開啟 GitHub 專案頁面 https://github.com/11446043-boop/MySchedule ，指出綠色「Code」按鈕（不用點）、README、`start.py`
- [ ] 點工作列「搜尋」→ 輸入 `PowerShell` → 點「Windows PowerShell」
- [ ] 輸入 `cd "C:\Users\USER\OneDrive\Desktop\MySchedule"` → Enter
- [ ] 輸入 `py start.py` → Enter，說明 6 個步驟
- [ ] 瀏覽器自動開啟登入頁 → 用 `superadmin` / `Demo-Pass-2026!` 登入
- [ ] 報告中不要關閉 PowerShell 視窗

**超級管理員 `superadmin`**
- [ ] 登入 → 課程管理（統計卡片、進度條）
- [ ] 課程詳情（修課學生出席率、點名紀錄）
- [ ] 新增課程 `Accounting Basics`、林老師、星期一 09:00–11:00 → 出現「同一時段不可授課兩門課程」
- [ ] 改為星期三 15:00–17:00 → 新增成功
- [ ] 帳號管理（分頁、未達 15 學分提示）
- [ ] 新增帳號 `s001`（密碼留白）→ 顯示初始密碼
- [ ] student_b「課表」→ 指派必修 International Commercial Disputes
- [ ] Django 系統管理（群組）→ 個人資料 → 登出

**教師 `teacher_lin`**
- [ ] 登入 → 教學總覽（只看到自己的課，含 Accounting Basics）
- [ ] Chinese Language and Culture →「點名」→ 示範學生 A 設為「遲到」→ 完成點名 → 進度 +1
- [ ] 網址輸入 `/courses/2/` → 404；`/courses/add/` → 403
- [ ] 登出

**學生 `student_b`**
- [ ] 登入 → 我的課表（3/24、尚差 12 學分、必修標籤）
- [ ] 選課：加選 Chinese、Cross-Border、Enterprise、Taiwan Culture → 15 學分變綠色
- [ ] Data Analysis with Python 顯示「時間衝突」
- [ ] 課程與出缺席 → 退選 Taiwan Culture →「低於最低 15 學分，無法退選」
- [ ] `/manage/users/` → 403 → 登出

**學生 `student_a`**
- [ ] 登入 → 課程與出缺席（進度條、出席率）
- [ ] 出缺席明細：看到剛才老師點名的「遲到」
- [ ] 選課：加選 Business English、Digital Marketing、Project Management → 23 學分；Japanese for Business 顯示「超過學分上限」
- [ ] 登出

**收尾**
- [ ] VS Code 說明 models、roles、views、teacher_views
- [ ] 終端機 Ctrl + C → `.venv\Scripts\python manage.py test` → OK
- [ ] 結語（學號 11446043）

## D. 繳交

- [ ] GitHub 公開網址已繳交
- [ ] 錄影 **20 分鐘以內**，已上傳 **Zuvio**（或老師接受的 YouTube 連結）
