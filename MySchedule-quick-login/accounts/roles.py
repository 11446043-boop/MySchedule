"""Roles are implemented with Django's built-in Groups and Permissions.

- 學生 (student): no model permissions. A student can only see their own
  timetable, choose (加選/退選) open courses within the credit limits,
  and see their own progress and attendance.
- 教師 (teacher): no model permissions either. A teacher can only see the
  courses where Course.teacher is them, and take attendance for those courses.
- 管理員 (administrator): is_staff=True and the permissions below — creates
  accounts, courses, assigns teachers and 必修, and can do everything a
  teacher can for any course.

Superusers (`createsuperuser`) automatically have every permission (超級管理員).
Accounts are created only by administrators — there is no public sign-up.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission

STUDENT_GROUP = "學生"
TEACHER_GROUP = "教師"
ADMIN_GROUP = "管理員"

ROLE_STUDENT = "student"
ROLE_TEACHER = "teacher"
ROLE_ADMIN = "admin"
ROLE_CHOICES = [(ROLE_STUDENT, "學生"), (ROLE_TEACHER, "教師"), (ROLE_ADMIN, "管理員")]
ROLE_GROUPS = {ROLE_STUDENT: STUDENT_GROUP, ROLE_TEACHER: TEACHER_GROUP, ROLE_ADMIN: ADMIN_GROUP}

ADMIN_PERMISSIONS = [
    ("courses", "view_course"),
    ("courses", "add_course"),
    ("courses", "change_course"),
    ("courses", "delete_course"),
    ("courses", "view_enrollment"),
    ("courses", "add_enrollment"),
    ("courses", "change_enrollment"),
    ("courses", "delete_enrollment"),
    ("courses", "view_classsession"),
    ("courses", "add_classsession"),
    ("courses", "change_classsession"),
    ("courses", "delete_classsession"),
    ("courses", "view_attendance"),
    ("courses", "add_attendance"),
    ("courses", "change_attendance"),
    ("courses", "delete_attendance"),
    ("auth", "view_user"),
    ("auth", "add_user"),
    ("auth", "change_user"),
    ("auth", "view_group"),
]


def ensure_role_groups():
    """Create the three groups (if missing) and give the admin group its permissions."""
    groups = {role: Group.objects.get_or_create(name=name)[0] for role, name in ROLE_GROUPS.items()}
    for app_label, codename in ADMIN_PERMISSIONS:
        perm = Permission.objects.filter(content_type__app_label=app_label, codename=codename).first()
        if perm:  # permissions are created by Django during migrate
            groups[ROLE_ADMIN].permissions.add(perm)
    return groups


def get_role(user):
    """'admin', 'teacher' or 'student' (anonymous users count as students)."""
    if not (user and user.is_authenticated):
        return ROLE_STUDENT
    if user.is_superuser:
        return ROLE_ADMIN
    names = {group.name for group in user.groups.all()}  # works with prefetch_related
    if ADMIN_GROUP in names:
        return ROLE_ADMIN
    if TEACHER_GROUP in names:
        return ROLE_TEACHER
    return ROLE_STUDENT


def get_role_label(user):
    if user and user.is_authenticated and user.is_superuser:
        return "超級管理員"
    return dict(ROLE_CHOICES)[get_role(user)]


def is_admin(user):
    return get_role(user) == ROLE_ADMIN


def can_manage_courses(user):
    """Administrators (and superusers) manage courses and accounts."""
    return bool(user and user.is_authenticated and user.has_perm("courses.change_course"))


def student_users():
    """Active accounts with the 學生 role."""
    return (
        get_user_model()
        .objects.filter(is_active=True, is_staff=False, is_superuser=False, groups__name=STUDENT_GROUP)
        .order_by("username")
    )


def teacher_users():
    """Active accounts with the 教師 role."""
    return (
        get_user_model()
        .objects.filter(is_active=True, is_superuser=False, groups__name=TEACHER_GROUP)
        .order_by("username")
    )


def set_role(user, role):
    """Give a user exactly one role. Never touches is_superuser."""
    groups = ensure_role_groups()
    for other_role, group in groups.items():
        if other_role == role:
            user.groups.add(group)
        else:
            user.groups.remove(group)
    user.is_staff = role == ROLE_ADMIN  # only admins may enter /admin/
    user.save(update_fields=["is_staff"])
