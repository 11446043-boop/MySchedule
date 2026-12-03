"""Teacher pages: teaching overview, course roster, and taking attendance (點名).

A teacher may only open courses where Course.teacher is them; administrators
may open every course. require_teaching() enforces this (404 otherwise).
"""

from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.roles import ROLE_ADMIN, get_role, student_users

from .forms import SessionForm
from .models import Attendance, ClassSession, Course, Enrollment, summarize_attendance
from .services import attendance_by_course, overall_attendance, require_teaching, schedule_context

STATUS_CHOICES = Attendance.Status.choices


def sessions_with_counts(course):
    """The course's lessons, each with the number of 出席/遲到/缺席/請假."""
    counts = {
        status: Count("records", filter=Q(records__status=status)) for status in Attendance.Status.values
    }
    return course.sessions.annotate(**counts).order_by("-date")


def teacher_dashboard(request):
    """教學總覽 — the teacher's timetable, courses, progress and attendance."""
    courses = list(
        Course.objects.filter(teacher=request.user).annotate(
            held_count=Count("sessions", distinct=True),
            student_count=Count("enrollments", distinct=True),
        )
    )
    records = Attendance.objects.filter(session__course__teacher=request.user)
    per_course = attendance_by_course(records)
    today = timezone.localdate().weekday()
    for course in courses:
        course.attendance = per_course.get(course.pk)
        course.is_today = course.weekday == today
    context = schedule_context(courses)
    context.update(
        {
            "student_total": Enrollment.objects.filter(course__teacher=request.user)
            .values("student")
            .distinct()
            .count(),
            "attendance": overall_attendance(records),
        }
    )
    return render(request, "courses/teacher_dashboard.html", context)


def course_staff_detail(request, course):
    """Course page for its teacher and for administrators."""
    course.held_count = course.sessions.count()
    enrollments = list(course.enrollments.select_related("student").order_by("student__username"))
    stats = {}
    for row in (
        Attendance.objects.filter(session__course=course).values("student_id", "status").annotate(n=Count("id"))
    ):
        stats.setdefault(row["student_id"], {})[row["status"]] = row["n"]
    for enrollment in enrollments:
        enrollment.attendance = summarize_attendance(stats.get(enrollment.student_id, {}))

    is_admin = get_role(request.user) == ROLE_ADMIN
    context = {
        "course": course,
        "roster": enrollments,
        "sessions": sessions_with_counts(course),
        "attendance": overall_attendance(Attendance.objects.filter(session__course=course)),
        "is_admin": is_admin,
        "can_take": course.held_count < course.total_sessions,
    }
    if is_admin:
        enrolled_ids = [e.student_id for e in enrollments]
        context["assignable_students"] = student_users().exclude(pk__in=enrolled_ids)
    return render(request, "courses/course_staff_detail.html", context)


def default_session_date(course):
    """The course's most recent meeting day (today if it meets today).

    If attendance was already taken on that day, suggest today instead
    (e.g. a make-up lesson), so the form never starts with a duplicate date.
    """
    today = timezone.localdate()
    last_meeting = today - timedelta(days=(today.weekday() - course.weekday) % 7)
    if course.sessions.filter(date=last_meeting).exists():
        return today
    return last_meeting


def save_attendance(request, session, students):
    """Create or update one Attendance row per student from the posted radio buttons."""
    valid = set(Attendance.Status.values)
    totals = dict.fromkeys(valid, 0)
    for student in students:
        status = request.POST.get(f"status_{student.pk}")
        if status not in valid:
            status = Attendance.Status.PRESENT
        Attendance.objects.update_or_create(session=session, student=student, defaults={"status": status})
        totals[status] += 1
    return totals


def totals_message(totals):
    labels = dict(STATUS_CHOICES)
    return "、".join(f"{labels[s]} {totals[s]} 人" for s in Attendance.Status.values)


@login_required
def take_attendance(request, pk):
    """點名 — create a lesson record and mark every enrolled student."""
    course = get_object_or_404(Course, pk=pk)
    require_teaching(request.user, course)
    held = course.sessions.count()
    if held >= course.total_sessions:
        messages.error(request, f"本課程已完成全部 {course.total_sessions} 堂課，無法再新增點名。")
        return redirect(course)

    students = [e.student for e in course.enrollments.select_related("student").order_by("student__username")]
    session = ClassSession(course=course)
    if request.method == "POST":
        form = SessionForm(request.POST, instance=session)
        if form.is_valid():
            with transaction.atomic():
                session = form.save()
                totals = save_attendance(request, session, students)
            messages.success(request, f"已完成第 {held + 1} 堂點名：{totals_message(totals)}。")
            return redirect(course)
        current = {s.pk: request.POST.get(f"status_{s.pk}", "present") for s in students}
    else:
        form = SessionForm(instance=session, initial={"date": default_session_date(course)})
        current = {}
    context = {
        "course": course,
        "form": form,
        "rows": [{"student": s, "status": current.get(s.pk, "present")} for s in students],
        "status_choices": STATUS_CHOICES,
        "lesson_number": held + 1,
        "is_new": True,
    }
    return render(request, "courses/attendance_form.html", context)


@login_required
def edit_session(request, pk):
    """Edit one lesson's date, topic and attendance."""
    session = get_object_or_404(ClassSession.objects.select_related("course"), pk=pk)
    course = session.course
    require_teaching(request.user, course)

    records = {r.student_id: r for r in session.records.select_related("student")}
    students = {e.student_id: e.student for e in course.enrollments.select_related("student")}
    for student_id, record in records.items():
        students.setdefault(student_id, record.student)  # keep students who dropped later
    students = sorted(students.values(), key=lambda s: s.username)

    if request.method == "POST":
        form = SessionForm(request.POST, instance=session)
        if form.is_valid():
            with transaction.atomic():
                form.save()
                totals = save_attendance(request, session, students)
            messages.success(request, f"已更新 {session.date:%m/%d} 的點名紀錄：{totals_message(totals)}。")
            return redirect(course)
        current = {s.pk: request.POST.get(f"status_{s.pk}", "present") for s in students}
    else:
        form = SessionForm(instance=session)
        current = {student_id: r.status for student_id, r in records.items()}

    number = course.sessions.filter(date__lt=session.date).count() + 1
    context = {
        "course": course,
        "session": session,
        "form": form,
        "rows": [{"student": s, "status": current.get(s.pk, "present")} for s in students],
        "status_choices": STATUS_CHOICES,
        "lesson_number": number,
        "is_new": False,
    }
    return render(request, "courses/attendance_form.html", context)


@login_required
@require_POST
def delete_session(request, pk):
    session = get_object_or_404(ClassSession.objects.select_related("course"), pk=pk)
    require_teaching(request.user, session.course)
    course = session.course
    session.delete()
    messages.success(request, f"已刪除 {session.date:%m/%d} 的上課與點名紀錄。")
    return redirect(course)
