# MySchedule（我的課表）— 課表與選課管理系統

A university course-scheduling web application built with **Django** for a midterm assignment.
It works like a small real university system: **administrators** create every account and every course and assign teachers; **teachers** see only their own classes and take attendance; **students** choose their courses (15–24 credits, no time clashes) and follow their progress and attendance.

| Project information | |
|---|---|
| Project name | MySchedule（我的課表） |
| Student ID / 學號 | **11446043** |
| Framework | Django 5.2 LTS (Python) |
| Database | SQLite |
| Website language | Traditional Chinese (繁體中文, Taiwan) |

> The website interface is entirely in Traditional Chinese. This README, the code comments and the presentation notes are in English to make the code easier to explain.

---

## 1. Roles and features

### 管理員 Administrator (and 超級管理員 superuser)
- **帳號管理 (`/manage/users/`)** — every account with role tabs (全部 / 學生 / 教師 / 管理員); students below 15 credits are flagged.
- **新增帳號 (`/manage/users/add/`)** — create a 學生, 教師 or 管理員 account. Leave the password empty and a random initial password is generated and shown **once**. There is **no public sign-up page**.
- **變更角色** and **重設密碼** for any account (not your own, not a superuser).
- **課程管理 (`/courses/`)** — every course with teacher, credits, number of students and progress bar.
- **新增課程 / 編輯課程** — name, **授課教師**, weekday, start/end time, classroom, **學分** (1–6), **總堂數** (number of lessons this semester), colour, `開放學生選課`, notes.
- **學生課表 (`/students/<id>/`)** — see a student's timetable, credits and attendance; assign courses as **必修** or remove courses.
- Everything a teacher can do, for every course; plus the Django admin at `/admin/`.

### 教師 Teacher
- **教學總覽 (`/`)** — own courses only: timetable, number of students, progress (`8 / 18 堂`), attendance rate, upcoming classes. The sidebar lists the teacher's courses.
- **課程頁** — roster with each student's 出席 / 遲到 / 缺席 / 請假 counts and attendance rate, and the list of past lessons.
- **點名 (`/courses/<id>/attendance/`)** — pick the date (no future dates, one lesson per date), optional topic, and mark every student. Everyone starts as 出席; buttons for 全部出席 / 全部缺席; a live tally. Each roll call counts as one lesson for the course progress.
- Edit or delete a past lesson's attendance.
- Teachers cannot create or edit courses, cannot open other teachers' courses (404) and cannot manage accounts (403).

### 學生 Student
- **我的課表 (`/`)** — weekly timetable with 必修/選修 tags, credits (`15 / 24`), today's classes, overall attendance rate, credit meter and upcoming classes.
- **課程與出缺席 (`/my-courses/`)** — one card per course: progress bar, attendance rate and 出席/遲到/缺席/請假 counts.
- **選課 (`/courses/`)** — open courses with credits, teacher, number of lessons; each one shows `加選`, `已修`, `時間衝突` or `超過學分上限`.
- **課程詳情** — course information, progress, full attendance history (date, topic, status).
- Students cannot create courses, take attendance, see other students' data or open admin pages.

### Rules enforced on the server
| Rule | Where |
|---|---|
| End time after start time | `Course.clean()` |
| A teacher never teaches two courses at the same time | `Course.clean()` |
| A student never has two courses at the same time (加選, admin assignment, and when an admin moves a course) | `Enrollment.clean()`, `Course.clean()` |
| **Maximum 24 credits** per student | `Enrollment.clean()` |
| **Minimum 15 credits**: a student who has reached 15 cannot drop below 15 (while still below 15 they may change freely); the credit meter and the admin's 帳號管理 page flag students below 15 | `course_drop` view |
| 必修 courses cannot be dropped by the student | `course_drop` view |
| Total lessons cannot be set lower than lessons already held | `Course.clean()` |
| One roll call per course per day, never in the future, never more than 總堂數 | `SessionForm`, `take_attendance` |

The semester name and credit limits are in `config/settings.py` (`SEMESTER_NAME`, `SEMESTER_START`, `CREDIT_MIN`, `CREDIT_MAX`).

## 2. Technology stack

- Python 3.10+ (developed and tested with Python 3.15)
- Django 5.2 LTS — models, ModelForms, function-based views, URL routing, templates, auth (Groups & Permissions), admin
- SQLite (file `db.sqlite3`, created by `migrate`)
- Django templates + Bootstrap 5.3 + Bootstrap Icons, **stored locally in `static/vendor/`** (no CDN needed)
- A small vanilla JavaScript file (`static/js/main.js`) for number count-up, the live attendance tally and auto-hiding messages — the site also works without it
- WhiteNoise — serves CSS/JS with `DEBUG` off
- No JavaScript framework, no external database, no cloud service, no API keys

## 3. Setup and run (fresh clone)

> Internet access is needed **once** to install the Python packages. After that the app runs fully offline.

### Quick start — one command (recommended)

Download the project (green **Code** button → *Download ZIP*, or `git clone https://github.com/11446043-boop/MySchedule.git`), open a terminal **in the project folder** and run:

```powershell
py start.py          # Windows (or double-click start.bat)
python3 start.py     # macOS / Linux
```

`start.py` uses only Python's standard library. It creates `.venv`, installs `requirements.txt`, runs `migrate`, creates the demo accounts, loads the demo semester, starts the server and **opens the browser** at http://127.0.0.1:8000/. Running it again is safe (nothing is duplicated). Use `py start.py 8080` for another port; stop with **Ctrl + C**. To reset all data, stop the server, delete `db.sqlite3` and run it again.

### Manual setup — Windows (PowerShell)

```powershell
git clone https://github.com/11446043-boop/MySchedule.git
cd MySchedule                      # the folder created by git clone
py -m venv .venv                   # or: python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py create_demo_users                  # asks you to type a password for the demo accounts
python manage.py seed_courses --student student_a
python manage.py runserver
```

If PowerShell says *"running scripts is disabled on this system"*, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in the same window, or use Command Prompt and `.venv\Scripts\activate.bat`.

### Manual setup — macOS / Linux

```bash
git clone https://github.com/11446043-boop/MySchedule.git
cd MySchedule
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py create_demo_users
python manage.py seed_courses --student student_a
python manage.py runserver
```

Open **http://127.0.0.1:8000/** — you will see the 登入 page.

### Demo accounts (local demo data only)

`start.py` creates these accounts with the demo password **`Demo-Pass-2026!`** (override with the environment variable `DEMO_PASSWORD`). When you run `python manage.py create_demo_users` yourself, it asks you to type a password instead. These accounts exist only in your local `db.sqlite3` — never use the demo password for a real deployment.

| Username | Role | Notes |
|---|---|---|
| `superadmin` | 超級管理員 | Django superuser — every permission; other admins cannot modify it |
| `admin_demo` | 管理員 | `is_staff`, **not** a superuser |
| `teacher_lin` | 教師 | 林老師 — Chinese Language and Culture, Taiwan Culture, Business English |
| `teacher_chen` | 教師 | 陳老師 — Cross-Border E-commerce, Digital Marketing, Project Management |
| `teacher_wang` | 教師 | 王老師 — Enterprise Case Analysis, International Commercial Disputes, Data Analysis with Python, Japanese for Business |
| `student_a` | 學生 | 5 core courses as 必修 = **15 credits**, with attendance history |
| `student_b` | 學生 | empty timetable — use it to demonstrate 選課 |

Running it again creates only missing accounts and never resets passwords. You can also create your own superuser with `python manage.py createsuperuser`. All other accounts are created on the website by an administrator (帳號管理 → 新增帳號).

The full presentation script (in Traditional Chinese, from GitHub → terminal → superadmin → teacher → student) is in [PRESENTATION_GUIDE.md](PRESENTATION_GUIDE.md).

`python manage.py seed_courses [--student <username>]` creates 10 **fictional** courses with teachers and credits, and the past lessons of this semester (from `SEMESTER_START` until yesterday) with attendance for enrolled students, so progress bars and attendance rates have realistic values. `Data Analysis with Python` (Mon 10:00–12:00) deliberately clashes with `Chinese Language and Culture` (Mon 09:00–11:00), and `International Commercial Disputes` is assign-only (not open for 選課). The command can be run any number of times without duplicating anything.

### Optional settings (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `DJANGO_DEBUG` | `0` | `1` shows Django's detailed error pages while developing. With `0`, visitors see the Chinese 404/403/500 pages. |
| `DJANGO_SECRET_KEY` | development key | Set a real secret for any deployment. |
| `DJANGO_ALLOWED_HOSTS` | (empty) | Extra host names, comma separated. |

## 4. Authentication and authorization

**Authentication** establishes *who a user is* (login with username + password).
**Authorization** controls *what that user may access or change* (roles, permissions and ownership checks).

Roles are Django **Groups**, created automatically by `migrate` ([accounts/roles.py](accounts/roles.py)):

| Group | `is_staff` | Model permissions | Access is decided by |
|---|---|---|---|
| 學生 | no | none | `Enrollment.student == request.user` |
| 教師 | no | none | `Course.teacher == request.user` |
| 管理員 | yes | add/change/delete/view for courses, enrollments, lessons, attendance; add/change/view users | `@permission_required(...)` |

| Action | Visitor | 學生 | 教師 | 管理員 |
|---|---|---|---|---|
| Log in | ✅ | — | — | — |
| Sign up | ❌ (no such page) | — | — | creates accounts |
| Own timetable / progress / attendance | → login | ✅ | ✅ (teaching) | — |
| 選課 加選 / 退選 (with clash + credit rules) | → login | ✅ | ❌ 403 | assigns 必修 |
| Course they are not part of | → login | ❌ 404 (unless open for 選課) | ❌ 404 | ✅ |
| Take / edit attendance | → login | ❌ 404 | ✅ own courses | ✅ all |
| Create / edit / delete courses | → login | ❌ 403 | ❌ 403 | ✅ |
| Accounts, roles, passwords | → login | ❌ 403 | ❌ 403 | ✅ (not self / superuser) |
| `/admin/` | → admin login | ❌ | ❌ | ✅ |

Other protections: every form has a CSRF token; logout, 加選, 退選, assignments, role changes, password resets and deletes are POST-only; passwords are stored hashed; generated passwords are shown only once; non-superuser admins cannot grant superuser status or edit a superuser in the Django admin; `next` redirects are checked to stay on this site.

## 5. How the code is organised

```text
start.py / start.bat    one-command launcher (setup + demo data + server + browser)
config/                 settings (zh-hant, Asia/Taipei, semester & credit rules), URLs
accounts/               login, profile, password, account administration
  roles.py              學生 / 教師 / 管理員 groups and permissions
  forms.py              AccountCreateForm, LoginForm, ProfileForm, password form
  views.py              login, logout, profile, password, 帳號管理 views
  management/commands/create_demo_users.py
courses/
  models.py             Course, Enrollment, ClassSession, Attendance + all scheduling rules
  forms.py              CourseForm, AssignForm, SessionForm
  views.py              student pages + role-aware home and course page
  teacher_views.py      教學總覽, course roster, 點名 (take/edit/delete attendance)
  manage_views.py       admin course CRUD, 學生課表, assign/remove enrolments
  services.py           shared helpers (credits, attendance summaries, access check)
  schedule.py           statistics, timetable grid, upcoming classes
  management/commands/seed_courses.py
  migrations/0001_initial.py
templates/              base.html (role-based sidebar), auth pages, error pages
  courses/              dashboard, teacher_dashboard, my_courses, course_catalog,
                        course_manage_list, course_form, course_detail, course_staff_detail,
                        attendance_form, student_schedule, course_confirm_delete, includes/
  accounts/             login, profile, password_change, manage_users, account_form
static/css/style.css    the business theme and animations
static/js/main.js       count-up numbers, attendance tally, message auto-hide
static/vendor/          Bootstrap 5.3.3 and Bootstrap Icons 1.11.3 (local copies)
```

**Data model**

```text
User ──< Enrollment >── Course ──< ClassSession ──< Attendance >── User
 (student)  必修/選修      │  teacher ──> User           (出席/遲到/缺席/請假)
                         │  credits, total_sessions
```

- **Course progress** = number of `ClassSession` rows ÷ `total_sessions`.
- **Attendance rate** = (出席 + 遲到) ÷ lessons with a record for that student.

**Example flow — a teacher takes attendance**
1. `點名` opens `courses/<id>/attendance/` → `take_attendance` in [courses/teacher_views.py](courses/teacher_views.py).
2. `require_teaching()` allows only the course's teacher or an admin (others get 404).
3. `SessionForm` validates the date (not in the future, not already used).
4. In one database transaction a `ClassSession` is created and one `Attendance` row per enrolled student (`status_<student id>` radio buttons).
5. The course progress and every student's attendance rate update immediately, because they are calculated from these rows.

## 6. Tests

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

83 automated tests cover: no public sign-up; admin account creation (generated password works for login), role changes and their safety rules, password reset and change; anonymous redirects; students/teachers blocked from admin features (also with crafted POSTs); 選課 with time clashes, back-to-back courses, duplicates, closed courses, the 24-credit maximum, the 15-credit drop rule and 必修 drops; teachers seeing only their own courses; taking, editing and deleting attendance, future/duplicate dates, the total-lessons limit; students seeing their teacher's attendance; course validation (teacher clash, credits range, end ≤ start, total lessons below held); course deletion cascading; timetable, statistics and attendance calculations; idempotent seeding and demo accounts; Django admin hardening.

## 7. Publishing to GitHub

1. Create a new **public** repository on https://github.com/new without a README (this project: https://github.com/11446043-boop/MySchedule).
2. In this project folder:

```bash
git init                 # skip if the folder is already a Git repository
git add .
git commit -m "MySchedule: Django course scheduling system (11446043)"
git branch -M main
git remote add origin https://github.com/11446043-boop/MySchedule.git
git push -u origin main
```

3. If it was created private: **Settings → General → Danger Zone → Change repository visibility → Public**.
4. Open the repository in a private/incognito window to confirm it is public, then submit the URL.

`.gitignore` keeps `.venv/`, `__pycache__/`, `.env` and the local `db.sqlite3` out of Git.

## 8. Known limitations

- Designed for local use with `runserver` (classroom demo); a real deployment needs a production server, a secret key from the environment and HTTPS.
- One semester at a time (configured in `settings.py`); no history of past semesters.
- No e-mail (administrators reset passwords on the 帳號管理 page).
- No course capacity limit or classroom double-booking check.
- Time fields accept 24-hour text such as `09:00` (with suggestions), because the browser's time picker shows 上午/下午 on Taiwanese systems.

---

期中作業｜學號：11446043
