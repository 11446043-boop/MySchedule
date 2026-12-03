"""Values available in every template (see TEMPLATES in settings.py)."""

from django.conf import settings
from django.utils import timezone

from accounts.roles import ROLE_TEACHER, get_role, get_role_label

from .schedule import format_date_zh

STUDENT_ID = "11446043"


def site_context(request):
    user = getattr(request, "user", None)
    context = {
        "STUDENT_ID": STUDENT_ID,
        "SEMESTER_NAME": settings.SEMESTER_NAME,
        "today_label": format_date_zh(timezone.localdate()),
    }
    if user and user.is_authenticated:
        role = get_role(user)
        context.update({"role": role, "user_role": get_role_label(user)})
        if role == ROLE_TEACHER:
            # The teacher's own courses are listed in the sidebar.
            context["nav_teaching"] = user.teaching_courses.only("id", "name", "color")
    return context
