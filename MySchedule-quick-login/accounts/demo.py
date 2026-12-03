"""Accounts offered by the local classroom demo."""

from .roles import ROLE_ADMIN, ROLE_STUDENT, ROLE_TEACHER

SUPERUSER = ("superadmin", "系統超級管理員")
DEMO_USERS = [
    ("admin_demo", "示範管理員", ROLE_ADMIN),
    ("teacher_lin", "林老師", ROLE_TEACHER),
    ("teacher_chen", "陳老師", ROLE_TEACHER),
    ("teacher_wang", "王老師", ROLE_TEACHER),
    ("student_a", "示範學生 A", ROLE_STUDENT),
    ("student_b", "示範學生 B", ROLE_STUDENT),
]

DEMO_LOGINS = dict([SUPERUSER] + [(name, label) for name, label, _ in DEMO_USERS])
