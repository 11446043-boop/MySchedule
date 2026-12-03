"""Small helper functions shared by the student, teacher and admin views."""

from collections import defaultdict

from django.conf import settings
from django.db.models import Count
from django.http import Http404
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from accounts.roles import can_manage_courses

from .models import Attendance, Enrollment, summarize_attendance
from .schedule import build_stats, build_timetable, get_upcoming


def get_student_courses(student):
    """The student's courses, each with `.enrollment` (必修/選修) and `.held_count` attached."""
    enrollments = (
        Enrollment.objects.filter(student=student)
        .select_related("course", "course__teacher")
        .annotate(held=Count("course__sessions"))
    )
    courses = []
    for enrollment in enrollments:
        course = enrollment.course
        course.enrollment = enrollment
        course.held_count = enrollment.held
        courses.append(course)
    return sorted(courses, key=lambda c: (c.weekday, c.start_time, c.name))


def attendance_by_course(records):
    """Attendance rows -> {course_id: summary}. `records` is an Attendance queryset."""
    counts = defaultdict(dict)
    for row in records.values("session__course_id", "status").annotate(n=Count("id")):
        counts[row["session__course_id"]][row["status"]] = row["n"]
    return {course_id: summarize_attendance(c) for course_id, c in counts.items()}


def overall_attendance(records):
    counts = {row["status"]: row["n"] for row in records.values("status").annotate(n=Count("id"))}
    return summarize_attendance(counts)


def credit_status(total):
    """Everything the credit meter needs (minimum 15, maximum 24 by default)."""
    low, high = settings.CREDIT_MIN, settings.CREDIT_MAX
    return {
        "total": total,
        "min": low,
        "max": high,
        "percent": min(100, round(total * 100 / high)),
        "min_percent": round(low * 100 / high),
        "ok": low <= total <= high,
        "missing": max(low - total, 0),
        "remaining": max(high - total, 0),
        "semester": settings.SEMESTER_NAME,
    }


def schedule_context(courses):
    """Timetable, statistics and upcoming classes for a list of courses."""
    now = timezone.localtime()  # current time in Asia/Taipei
    upcoming = get_upcoming(courses, now)
    return {
        "courses": courses,
        "stats": build_stats(courses, now),
        "timetable": build_timetable(courses, now),
        "upcoming": upcoming,
        "next_course": upcoming[0] if upcoming else None,
    }


def student_attendance_records(student):
    return Attendance.objects.filter(student=student)


def require_teaching(user, course):
    """Only the course's own teacher or an administrator may continue (else 404)."""
    if can_manage_courses(user) or (course.teacher_id is not None and course.teacher_id == user.pk):
        return
    raise Http404


def redirect_back(request, default, *args):
    """Go back to the page named in the form's `next` field, if it is safe."""
    target = request.POST.get("next", "")
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return redirect(target)
    return redirect(default, *args)
