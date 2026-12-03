"""Student pages and pages shared by all roles.

Three roles (see accounts/roles.py):
  學生 student  — own timetable, 選課 within 15–24 credits, own progress & attendance
  教師 teacher  — only their own courses, takes attendance  (teacher_views.py)
  管理員 admin  — accounts, courses, assignments            (manage_views.py)
Every rule is checked here on the server, not only hidden in the page.
"""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.roles import ROLE_ADMIN, ROLE_STUDENT, ROLE_TEACHER, get_role

from . import manage_views, teacher_views
from .models import Attendance, Course, Enrollment, student_credits, summarize_attendance
from .services import (
    attendance_by_course,
    credit_status,
    get_student_courses,
    overall_attendance,
    redirect_back,
    schedule_context,
)


def require_student(user):
    if get_role(user) != ROLE_STUDENT:
        raise PermissionDenied


@login_required
def dashboard(request):
    """The home page depends on the role."""
    role = get_role(request.user)
    if role == ROLE_ADMIN:
        return redirect("courses:course_list")
    if role == ROLE_TEACHER:
        return teacher_views.teacher_dashboard(request)

    # 我的課表 — student
    courses = get_student_courses(request.user)
    context = schedule_context(courses)
    context["credits"] = credit_status(sum(c.credits for c in courses))
    context["attendance"] = overall_attendance(Attendance.objects.filter(student=request.user))
    return render(request, "courses/dashboard.html", context)


@login_required
def my_courses(request):
    """我的課程 — progress and attendance for every course the student takes."""
    require_student(request.user)
    courses = get_student_courses(request.user)
    stats = attendance_by_course(Attendance.objects.filter(student=request.user))
    for course in courses:
        course.attendance = stats.get(course.pk) or summarize_attendance({})
    context = {"courses": courses, "credits": credit_status(sum(c.credits for c in courses))}
    return render(request, "courses/my_courses.html", context)


@login_required
def course_list(request):
    """/courses/ — admins: 課程管理. Students: 選課. Teachers: back to their overview."""
    role = get_role(request.user)
    if role == ROLE_ADMIN:
        return manage_views.course_manage_list(request)
    if role == ROLE_TEACHER:
        return redirect("courses:dashboard")

    query = request.GET.get("q", "").strip()
    my_list = get_student_courses(request.user)
    mine = {course.pk: course.enrollment for course in my_list}
    total = sum(c.credits for c in my_list)

    catalog = Course.objects.filter(is_open=True).select_related("teacher")
    if query:
        catalog = catalog.filter(
            Q(name__icontains=query) | Q(teacher__first_name__icontains=query) | Q(classroom__icontains=query)
        )
    rows = []
    for course in catalog.annotate(student_count=Count("enrollments")):
        enrollment = mine.get(course.pk)
        conflict = None if enrollment else next((c for c in my_list if c.overlaps(course)), None)
        too_many = not enrollment and total + course.credits > settings.CREDIT_MAX
        rows.append({"course": course, "enrollment": enrollment, "conflict": conflict, "too_many": too_many})
    context = {
        "rows": rows,
        "query": query,
        "credits": credit_status(total),
        "open_total": Course.objects.filter(is_open=True).count(),
    }
    return render(request, "courses/course_catalog.html", context)


@login_required
def course_detail(request, pk):
    course = get_object_or_404(Course.objects.select_related("teacher"), pk=pk)
    role = get_role(request.user)
    is_course_teacher = role == ROLE_TEACHER and course.teacher_id == request.user.pk

    if role == ROLE_ADMIN or is_course_teacher:
        return teacher_views.course_staff_detail(request, course)
    if role == ROLE_TEACHER:
        raise Http404  # teachers only see the courses they teach

    # Student view
    enrollment = Enrollment.objects.filter(student=request.user, course=course).first()
    if not enrollment and not course.is_open:
        raise Http404  # students only see their own courses and open ones
    records = Attendance.objects.filter(student=request.user, session__course=course).select_related("session")
    context = {"course": course, "enrollment": enrollment, "records": records}
    if enrollment:
        context["attendance"] = summarize_attendance(
            {row["status"]: row["n"] for row in records.values("status").annotate(n=Count("id"))}
        )
    else:
        my_list = get_student_courses(request.user)
        context["conflict"] = next((c for c in my_list if c.overlaps(course)), None)
        context["too_many"] = sum(c.credits for c in my_list) + course.credits > settings.CREDIT_MAX
    return render(request, "courses/course_detail.html", context)


@login_required
@require_POST
def course_enroll(request, pk):
    """加選 — checks: open course, no duplicate, no time clash, max credits."""
    require_student(request.user)
    course = get_object_or_404(Course, pk=pk, is_open=True)
    enrollment = Enrollment(student=request.user, course=course, kind=Enrollment.Kind.ELECTIVE)
    try:
        enrollment.full_clean()  # runs Enrollment.clean()
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    else:
        enrollment.save()
        total = student_credits(request.user)
        messages.success(request, f"已加選「{course.name}」（{course.credits} 學分），目前共 {total} 學分。")
    return redirect_back(request, "courses:course_list")


@login_required
@require_POST
def course_drop(request, pk):
    """退選 — 必修 cannot be dropped, and you cannot fall below the credit minimum."""
    require_student(request.user)
    enrollment = get_object_or_404(Enrollment.objects.select_related("course"), course_id=pk, student=request.user)
    total = student_credits(request.user)
    after = total - enrollment.course.credits
    if enrollment.is_required:
        messages.error(request, "必修課程由管理員指派，無法自行退選。")
    elif total >= settings.CREDIT_MIN > after:
        messages.error(
            request, f"退選後學分將降為 {after} 學分，低於最低 {settings.CREDIT_MIN} 學分，無法退選。"
        )
    else:
        enrollment.delete()
        messages.success(request, f"已退選「{enrollment.course.name}」，目前共 {after} 學分。")
    return redirect_back(request, "courses:my_courses")

