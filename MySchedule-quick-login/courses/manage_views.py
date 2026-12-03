"""Administrator pages for courses and enrollments (students and teachers get 403)."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import ValidationError
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.roles import student_users, teacher_users

from .forms import AssignForm, CourseForm
from .models import Attendance, Course, Enrollment, student_credits
from .services import (
    attendance_by_course,
    credit_status,
    get_student_courses,
    overall_attendance,
    redirect_back,
    schedule_context,
)


@permission_required("courses.view_course", raise_exception=True)
def course_manage_list(request):
    """課程管理 — every course with teacher, credits, enrolment and progress."""
    query = request.GET.get("q", "").strip()
    courses = Course.objects.select_related("teacher").annotate(
        student_count=Count("enrollments", distinct=True),
        held_count=Count("sessions", distinct=True),
    )
    if query:
        courses = courses.filter(
            Q(name__icontains=query)
            | Q(teacher__first_name__icontains=query)
            | Q(teacher__username__icontains=query)
            | Q(classroom__icontains=query)
        )
    credit_rows = student_users().annotate(credits=Sum("enrollments__course__credits"))
    below_min = sum(1 for s in credit_rows if (s.credits or 0) < settings.CREDIT_MIN)
    context = {
        "courses": courses,
        "query": query,
        "stats": {
            "courses": Course.objects.count(),
            "teachers": teacher_users().count(),
            "students": student_users().count(),
            "below_min": below_min,
        },
        "credit_min": settings.CREDIT_MIN,
        "unassigned": Course.objects.filter(teacher__isnull=True).count(),
    }
    return render(request, "courses/course_manage_list.html", context)


@login_required
@permission_required("courses.add_course", raise_exception=True)
def course_create(request):
    if request.method == "POST":
        form = CourseForm(request.POST)
        if form.is_valid():
            course = form.save()
            messages.success(request, f"已新增課程「{course.name}」。")
            return redirect(course)
    else:
        form = CourseForm()
    return render(request, "courses/course_form.html", {"form": form, "is_edit": False})


@login_required
@permission_required("courses.change_course", raise_exception=True)
def course_update(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if request.method == "POST":
        form = CourseForm(request.POST, instance=course)
        if form.is_valid():
            course = form.save()
            messages.success(request, f"已更新課程「{course.name}」。")
            return redirect(course)
    else:
        form = CourseForm(instance=course)
    return render(request, "courses/course_form.html", {"form": form, "course": course, "is_edit": True})


@login_required
@permission_required("courses.delete_course", raise_exception=True)
def course_delete(request, pk):
    """GET shows a confirmation page; only POST actually deletes."""
    course = get_object_or_404(Course, pk=pk)
    if request.method == "POST":
        name = course.name
        course.delete()  # enrollments, lessons and attendance are deleted too (CASCADE)
        messages.success(request, f"已刪除課程「{name}」。")
        return redirect("courses:course_list")
    context = {
        "course": course,
        "student_count": course.enrollments.count(),
        "session_count": course.sessions.count(),
    }
    return render(request, "courses/course_confirm_delete.html", context)


@login_required
@permission_required("courses.view_enrollment", raise_exception=True)
def student_schedule(request, pk):
    """學生課表 — what the student sees, plus assigning 必修 and removing courses."""
    student = get_object_or_404(student_users(), pk=pk)
    courses = get_student_courses(student)
    records = Attendance.objects.filter(student=student)
    per_course = attendance_by_course(records)
    for course in courses:
        course.attendance = per_course.get(course.pk)
    total = sum(c.credits for c in courses)
    options = []
    for course in Course.objects.exclude(enrollments__student=student).select_related("teacher"):
        conflict = next((c for c in courses if c.overlaps(course)), None)
        too_many = total + course.credits > settings.CREDIT_MAX
        options.append({"course": course, "conflict": conflict, "too_many": too_many})
    context = schedule_context(courses)
    context.update(
        {
            "student": student,
            "options": options,
            "credits": credit_status(total),
            "attendance": overall_attendance(records),
        }
    )
    return render(request, "courses/student_schedule.html", context)


@login_required
@permission_required("courses.add_enrollment", raise_exception=True)
@require_POST
def enrollment_assign(request):
    """指派必修 — same clash and credit checks as student 加選."""
    form = AssignForm(request.POST)
    if not form.is_valid():
        messages.error(request, next(iter(form.errors.values()))[0])
        return redirect_back(request, "courses:course_list")

    student, course = form.cleaned_data["student"], form.cleaned_data["course"]
    name = student.first_name or student.username
    existing = Enrollment.objects.filter(student=student, course=course).first()
    if existing:
        if existing.is_required:
            messages.info(request, f"「{name}」已經是「{course.name}」的必修學生。")
        else:
            existing.kind = Enrollment.Kind.REQUIRED
            existing.save(update_fields=["kind"])
            messages.success(request, f"已將「{name}」的「{course.name}」改為必修。")
        return redirect_back(request, "courses:course_list")

    enrollment = Enrollment(student=student, course=course, kind=Enrollment.Kind.REQUIRED)
    try:
        enrollment.full_clean()
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    else:
        enrollment.save()
        messages.success(
            request,
            f"已將「{course.name}」指派給「{name}」為必修，目前共 {student_credits(student)} 學分。",
        )
    return redirect_back(request, "courses:course_list")


@login_required
@permission_required("courses.delete_enrollment", raise_exception=True)
@require_POST
def enrollment_remove(request, pk):
    """An administrator may remove any enrolment (必修 or 選修)."""
    enrollment = get_object_or_404(Enrollment.objects.select_related("student", "course"), pk=pk)
    student = enrollment.student
    enrollment.delete()
    messages.success(
        request, f"已將「{enrollment.course.name}」從「{student.first_name or student.username}」的課表移除。"
    )
    return redirect_back(request, "courses:course_list")
