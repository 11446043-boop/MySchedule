#!/usr/bin/env python3
"""MySchedule（我的課表）one-command launcher.

    Windows:      py start.py          (or double-click start.bat)
    macOS/Linux:  python3 start.py

It only uses Python's standard library, so it works right after downloading:
  1. creates the virtual environment .venv (first time only)
  2. installs the packages from requirements.txt
  3. creates / updates the SQLite database (migrate)
  4. creates the demo accounts (superadmin, admin_demo, teachers, students)
  5. loads the demo courses, lessons and attendance
  6. starts the Django server and opens the browser at http://127.0.0.1:8000/

Running it again is safe: nothing is duplicated and existing data is kept.
Optional: `py start.py 8080` uses another port.
The demo password is for this local demo only; override it with the
environment variable DEMO_PASSWORD if you like.
"""

import os
import subprocess
import sys
import threading
import time
import urllib.request
import venv
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_DIR = ROOT / ".venv"
VENV_PYTHON = VENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "Demo-Pass-2026!")
PORT = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].isdigit() else "8000"
URL = f"http://127.0.0.1:{PORT}/"

try:  # make sure Chinese text prints on every console
    sys.stdout.reconfigure(errors="replace")
except (AttributeError, ValueError):
    pass


def step(number, text):
    print(f"\n[{number}/6] {text}", flush=True)


def run(*args):
    subprocess.run([str(VENV_PYTHON), *args], cwd=ROOT, check=True)


def open_browser_when_ready():
    for _ in range(60):
        try:
            urllib.request.urlopen(URL + "accounts/login/", timeout=1)
            if not os.environ.get("NO_BROWSER"):  # NO_BROWSER=1 skips opening a window
                webbrowser.open(URL)
            print(f"\n  >> 已開啟瀏覽器：{URL}\n  >> 要停止伺服器，請在此視窗按 Ctrl + C\n", flush=True)
            return
        except Exception:
            time.sleep(0.5)
    print(f"\n  >> 請手動開啟瀏覽器並前往 {URL}\n", flush=True)


def main():
    if sys.version_info < (3, 10):
        sys.exit("需要 Python 3.10 以上版本，請先至 https://www.python.org/downloads/ 安裝。")

    print("=" * 56)
    print("  MySchedule 我的課表 — 課表與選課管理系統")
    print("  期中作業｜學號：11446043")
    print("=" * 56)

    step(1, "建立虛擬環境 .venv")
    if VENV_PYTHON.exists():
        print("  已存在，略過。")
    else:
        venv.create(VENV_DIR, with_pip=True)
        print("  完成。")

    step(2, "安裝套件（第一次需要網路）")
    run("-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", "requirements.txt")
    print("  完成。")

    step(3, "建立／更新資料庫")
    run("manage.py", "migrate", "--verbosity", "0")
    print("  完成。")

    step(4, "建立示範帳號")
    run("manage.py", "create_demo_users", "--password", DEMO_PASSWORD)

    step(5, "載入示範課程、上課紀錄與出缺席")
    run("manage.py", "seed_courses", "--student", "student_a")

    step(6, f"啟動伺服器 {URL}")
    print("  示範帳號：superadmin / admin_demo / teacher_lin / teacher_chen / teacher_wang / student_a / student_b")
    print(f"  示範密碼：{DEMO_PASSWORD}", flush=True)
    threading.Thread(target=open_browser_when_ready, daemon=True).start()
    try:
        subprocess.call(
            [str(VENV_PYTHON), "manage.py", "runserver", f"127.0.0.1:{PORT}"],
            cwd=ROOT,
            env={**os.environ, "MYSCHEDULE_DEMO_LOGIN_PASSWORD": DEMO_PASSWORD},
        )
    except KeyboardInterrupt:
        pass
    print("\n伺服器已停止。再次執行 start.py 即可重新啟動（資料會保留）。")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(f"\n執行失敗：{' '.join(map(str, exc.cmd))}\n請檢查網路連線或上方的錯誤訊息後再試一次。")
