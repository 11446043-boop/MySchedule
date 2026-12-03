"""Tests for courses: 選課 rules (clashes, 15–24 credits), teacher attendance,
course progress, admin course management, timetable logic and seeding.

Run with:  python manage.py test
"""

from datetime import datetime, time, timedelta
from io import StringIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.roles import ROLE_ADMIN, ROLE_STUDENT, ROLE_TEACHER, set_role

from .models import Attendance, ClassSession, Course, Enrollment, Weekday, summarize_attendance
from .schedule import build_stats, build_timetable, get_upcoming

User = get_user_model()
PASSWORD = "Str0ng-Test-Passw0rd!"
REQUIRED, ELECTIVE = Enrollment.Kind.REQUIRED, Enrollment.Kind.ELECTIVE


def make_user(username, role=ROLE_STUDENT):
    user = User.objects.create_user(username=username, password=PASSWORD, first_name=username)
    set_role(user, role)
    return user


def make_course(name="Course", weekday=Weekday.WEDNESDAY, start=(13, 0), end=(15, 0), **kwargs):
    kwargs.setdefault("credits", 3)
    return Course.objects.create(
        name=name, weekday=weekday, start_time=time(*start), end_time=time(*end), classroom="C402", **kwargs
    )


def enroll(student, course, kind=REQUIRED):
    return Enrollment.objects.create(student=student, course=course, kind=kind)


def fill_credits(student, credits):
    """Give the student non-overlapping 3-credit courses until `credits` is reached."""
    slots = [(d, h) for d in range(5) for h in (8, 10, 13, 15, 17)]
    for i in range(credits // 3):
        day, hour = slots[i]
        enroll(student, make_course(f"Filler {i}", weekday=day, start=(hour, 0), end=(hour + 2, 0)))


def form_data(**kwargs):
    data = {
        "name": "Taiwan Culture",
        "teacher": "",
        "weekday": "4",
        "start_time": "14:00",
        "end_time": "16:00",
        "classroom": "B301",
        "credits": "3",
        "total_sessions": "18",
        "color": "teal",
        "is_open": "on",
        "notes": "",
    }
    data.update(kwargs)
    return data


def taipei(year, month, day, hour, minute=0):
    return timezone.make_aware(datetime(year, month, day, hour, minute))


# ---------------------------------------------------------------------------
# Student: pages and 選課 rules
# ---------------------------------------------------------------------------


class StudentPagesTests(TestCase):
    def setUp(self):
        self.student = make_user("student_a")
        self.client.force_login(self.student)

    def test_dashboard_loads(self):
        response = self.client.get(reverse("courses:dashboard"))
        self.assertContains(response, "我的課表")
        self.assertContains(response, "目前課表中沒有課程")
        self.assertContains(response, 'lang="zh-Hant"')
        self.assertContains(response, "學號：11446043")
        self.assertContains(response, "尚差 15 學分")

    def test_student_menu_has_no_admin_or_teacher_actions(self):
        response = self.client.get(reverse("courses:dashboard"))
        for text in ("新增課程", "課程管理", "管理員專區", "教學總覽", "帳號管理"):
            self.assertNotContains(response, text)
        self.assertContains(response, "選課")

    def test_dashboard_shows_only_own_courses(self):
        enroll(self.student, make_course("Mine"))
        make_course("Not Mine", weekday=Weekday.FRIDAY)
        response = self.client.get(reverse("courses:dashboard"))
        self.assertContains(response, "Mine")
        self.assertNotContains(response, "Not Mine")

    def test_my_courses_shows_progress_and_attendance(self):
        course = make_course("Core")
        enroll(self.student, course)
        for i, status in enumerate(["present", "late", "absent", "present"]):
            session = ClassSession.objects.create(course=course, date=timezone.localdate() - timedelta(days=7 * (i + 1)))
            Attendance.objects.create(session=session, student=self.student, status=status)
        response = self.client.get(reverse("courses:my_courses"))
        self.assertContains(response, "4 / 18 堂")  # progress
        self.assertContains(response, "75%")  # 3 of 4 attended (late counts as attended)

    def test_course_detail_lists_my_attendance(self):
        course = make_course("Core")
        enroll(self.student, course)
        session = ClassSession.objects.create(course=course, date=timezone.localdate(), topic="第一章")
        Attendance.objects.create(session=session, student=self.student, status="leave")
        response = self.client.get(reverse("courses:course_detail", args=[course.pk]))
        self.assertContains(response, "第一章")
        self.assertContains(response, "請假")

    def test_catalog_shows_only_open_courses(self):
        make_course("Open Course", is_open=True)
        make_course("Closed Course", weekday=Weekday.MONDAY, is_open=False)
        response = self.client.get(reverse("courses:course_list"))
        self.assertContains(response, "Open Course")
        self.assertNotContains(response, "Closed Course")


class EnrollmentRulesTests(TestCase):
    def setUp(self):
        self.student = make_user("student_a")
        self.client.force_login(self.student)
        self.core = make_course("Core", weekday=Weekday.MONDAY, start=(9, 0), end=(10, 30), is_open=False)
        enroll(self.student, self.core, REQUIRED)

    def post_enroll(self, course):
        return self.client.post(reverse("courses:course_enroll", args=[course.pk]), follow=True)

    def test_enroll_in_open_course(self):
        course = make_course("Business English", weekday=Weekday.THURSDAY, credits=2)
        response = self.post_enroll(course)
        self.assertContains(response, "已加選「Business English」（2 學分），目前共 5 學分。")
        self.assertEqual(Enrollment.objects.get(student=self.student, course=course).kind, ELECTIVE)

    def test_overlapping_course_rejected(self):
        clash = make_course("Clash", weekday=Weekday.MONDAY, start=(10, 0), end=(11, 30))
        response = self.post_enroll(clash)
        self.assertContains(response, "時間衝突")
        self.assertFalse(Enrollment.objects.filter(course=clash).exists())

    def test_back_to_back_course_allowed(self):
        nxt = make_course("Next", weekday=Weekday.MONDAY, start=(10, 30), end=(12, 0))
        self.post_enroll(nxt)
        self.assertTrue(Enrollment.objects.filter(student=self.student, course=nxt).exists())

    def test_cannot_exceed_24_credits(self):
        fill_credits(self.student, 21)  # 3 (core) + 21 = 24
        extra = make_course("One Too Many", weekday=Weekday.SATURDAY, credits=1)
        response = self.post_enroll(extra)
        self.assertContains(response, "超過學分上限")
        self.assertFalse(Enrollment.objects.filter(course=extra).exists())

    def test_exactly_24_credits_allowed(self):
        fill_credits(self.student, 18)  # 3 + 18 = 21
        last = make_course("Last", weekday=Weekday.SATURDAY, credits=3)
        self.post_enroll(last)
        self.assertTrue(Enrollment.objects.filter(course=last).exists())

    def test_cannot_enroll_twice(self):
        course = make_course("Once", weekday=Weekday.FRIDAY)
        self.post_enroll(course)
        self.post_enroll(course)
        self.assertEqual(Enrollment.objects.filter(course=course).count(), 1)

    def test_cannot_self_enroll_in_closed_course(self):
        closed = make_course("Closed", weekday=Weekday.FRIDAY, is_open=False)
        self.assertEqual(self.client.post(reverse("courses:course_enroll", args=[closed.pk])).status_code, 404)

    def test_enroll_requires_post(self):
        course = make_course("Open", weekday=Weekday.FRIDAY)
        self.assertEqual(self.client.get(reverse("courses:course_enroll", args=[course.pk])).status_code, 405)

    def test_drop_elective(self):
        course = make_course("Extra", weekday=Weekday.FRIDAY)
        enroll(self.student, course, ELECTIVE)
        response = self.client.post(reverse("courses:course_drop", args=[course.pk]), follow=True)
        self.assertContains(response, "已退選「Extra」")
        self.assertFalse(Enrollment.objects.filter(course=course).exists())

    def test_cannot_drop_required(self):
        response = self.client.post(reverse("courses:course_drop", args=[self.core.pk]), follow=True)
        self.assertContains(response, "必修課程由管理員指派，無法自行退選。")
        self.assertTrue(Enrollment.objects.filter(course=self.core).exists())

    def test_cannot_drop_below_15_credits(self):
        fill_credits(self.student, 9)  # 3 + 9 = 12
        elective = make_course("Elective", weekday=Weekday.SATURDAY, credits=3)
        enroll(self.student, elective, ELECTIVE)  # 15 credits now
        response = self.client.post(reverse("courses:course_drop", args=[elective.pk]), follow=True)
        self.assertContains(response, "低於最低 15 學分")
        self.assertTrue(Enrollment.objects.filter(course=elective).exists())

    def test_can_drop_while_still_below_minimum(self):
        elective = make_course("Elective", weekday=Weekday.SATURDAY)
        enroll(self.student, elective, ELECTIVE)  # 6 credits: still building the schedule
        self.client.post(reverse("courses:course_drop", args=[elective.pk]))
        self.assertFalse(Enrollment.objects.filter(course=elective).exists())

    def test_cannot_drop_someone_elses_enrollment(self):
        other = make_user("student_b")
        course = make_course("Theirs", weekday=Weekday.FRIDAY)
        enroll(other, course, ELECTIVE)
        self.assertEqual(self.client.post(reverse("courses:course_drop", args=[course.pk])).status_code, 404)

    def test_detail_access(self):
        self.assertEqual(self.client.get(reverse("courses:course_detail", args=[self.core.pk])).status_code, 200)
        hidden = make_course("Hidden", weekday=Weekday.FRIDAY, is_open=False)
        self.assertEqual(self.client.get(reverse("courses:course_detail", args=[hidden.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("courses:course_detail", args=[99999])).status_code, 404)


class StudentForbiddenTests(TestCase):
    """Students cannot manage courses, take attendance or see others' data."""

    def setUp(self):
        self.student = make_user("student_a")
        self.other = make_user("student_b")
        self.course = make_course("Core")
        enroll(self.student, self.course)
        self.client.force_login(self.student)

    def test_admin_pages_return_403(self):
        for url in [
            reverse("courses:course_create"),
            reverse("courses:course_update", args=[self.course.pk]),
            reverse("courses:course_delete", args=[self.course.pk]),
            reverse("courses:student_schedule", args=[self.other.pk]),
        ]:
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_crafted_posts_are_rejected(self):
        responses = [
            self.client.post(reverse("courses:course_create"), form_data(name="Hacked")),
            self.client.post(reverse("courses:course_update", args=[self.course.pk]), form_data(name="Hacked")),
            self.client.post(reverse("courses:course_delete", args=[self.course.pk])),
            self.client.post(reverse("courses:enrollment_assign"), {"student": self.other.pk, "course": self.course.pk}),
        ]
        self.assertEqual([r.status_code for r in responses], [403, 403, 403, 403])
        self.assertFalse(Course.objects.filter(name="Hacked").exists())
        self.assertFalse(Enrollment.objects.filter(student=self.other).exists())

    def test_student_cannot_take_attendance(self):
        url = reverse("courses:take_attendance", args=[self.course.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.post(url, {"date": timezone.localdate().isoformat(), f"status_{self.student.pk}": "present"})
        self.assertFalse(ClassSession.objects.exists())

    def test_other_students_schedule_is_private(self):
        self.client.force_login(self.other)
        response = self.client.get(reverse("courses:dashboard"))
        self.assertNotContains(response, "Core")
        self.assertEqual(response.context["stats"]["total"], 0)


# ---------------------------------------------------------------------------
# Teacher: own courses only, attendance, progress
# ---------------------------------------------------------------------------


class TeacherTests(TestCase):
    def setUp(self):
        self.teacher = make_user("teacher_lin", ROLE_TEACHER)
        self.other_teacher = make_user("teacher_chen", ROLE_TEACHER)
        self.student = make_user("student_a")
        self.student2 = make_user("student_b")
        self.course = make_course("Mine", teacher=self.teacher, total_sessions=2)
        self.other_course = make_course("Theirs", weekday=Weekday.FRIDAY, teacher=self.other_teacher)
        enroll(self.student, self.course)
        enroll(self.student2, self.course, ELECTIVE)
        self.client.force_login(self.teacher)
        self.url = reverse("courses:take_attendance", args=[self.course.pk])

    def attendance_data(self, day=None, **statuses):
        data = {"date": (day or timezone.localdate()).isoformat(), "topic": "第一章"}
        data.update({f"status_{self.student.pk}": "present", f"status_{self.student2.pk}": "absent"})
        data.update(statuses)
        return data

    def test_teacher_dashboard_shows_only_own_courses(self):
        response = self.client.get(reverse("courses:dashboard"))
        self.assertContains(response, "教學總覽")
        self.assertContains(response, "Mine")
        self.assertNotContains(response, "Theirs")

    def test_teacher_cannot_open_other_teachers_course(self):
        self.assertEqual(self.client.get(reverse("courses:course_detail", args=[self.other_course.pk])).status_code, 404)
        self.assertEqual(
            self.client.get(reverse("courses:take_attendance", args=[self.other_course.pk])).status_code, 404
        )

    def test_teacher_cannot_manage_courses_or_enroll(self):
        self.assertEqual(self.client.get(reverse("courses:course_create")).status_code, 403)
        self.assertEqual(self.client.get(reverse("courses:course_update", args=[self.course.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("courses:course_enroll", args=[self.other_course.pk])).status_code, 403)

    def test_course_page_shows_roster(self):
        response = self.client.get(reverse("courses:course_detail", args=[self.course.pk]))
        self.assertContains(response, "修課學生")
        self.assertContains(response, "student_a")
        self.assertContains(response, "student_b")

    def test_take_attendance(self):
        response = self.client.post(self.url, self.attendance_data(), follow=True)
        self.assertContains(response, "已完成第 1 堂點名")
        session = ClassSession.objects.get(course=self.course)
        self.assertEqual(session.topic, "第一章")
        self.assertEqual(Attendance.objects.get(session=session, student=self.student).status, "present")
        self.assertEqual(Attendance.objects.get(session=session, student=self.student2).status, "absent")
        self.course.refresh_from_db()
        self.assertEqual((self.course.held_sessions, self.course.progress_percent), (1, 50))

    def test_future_date_rejected(self):
        response = self.client.post(self.url, self.attendance_data(day=timezone.localdate() + timedelta(days=1)))
        self.assertContains(response, "不能為未來的日期點名。")
        self.assertFalse(ClassSession.objects.exists())

    def test_same_date_twice_rejected(self):
        self.client.post(self.url, self.attendance_data())
        response = self.client.post(self.url, self.attendance_data())
        self.assertContains(response, "這一天已經點過名")
        self.assertEqual(ClassSession.objects.count(), 1)

    def test_cannot_exceed_total_sessions(self):
        today = timezone.localdate()
        self.client.post(self.url, self.attendance_data(day=today - timedelta(days=7)))
        self.client.post(self.url, self.attendance_data(day=today))
        response = self.client.get(self.url, follow=True)
        self.assertContains(response, "已完成全部 2 堂課")
        self.assertEqual(ClassSession.objects.count(), 2)

    def test_invalid_status_defaults_to_present(self):
        self.client.post(self.url, self.attendance_data(**{f"status_{self.student.pk}": "hacked"}))
        self.assertEqual(Attendance.objects.get(student=self.student).status, "present")

    def test_edit_and_delete_session(self):
        self.client.post(self.url, self.attendance_data())
        session = ClassSession.objects.get()
        edit_url = reverse("courses:edit_session", args=[session.pk])
        self.client.post(edit_url, self.attendance_data(**{f"status_{self.student2.pk}": "leave"}))
        self.assertEqual(Attendance.objects.get(student=self.student2).status, "leave")
        self.client.post(reverse("courses:delete_session", args=[session.pk]))
        self.assertFalse(ClassSession.objects.exists())
        self.assertFalse(Attendance.objects.exists())

    def test_other_teacher_cannot_edit_session(self):
        self.client.post(self.url, self.attendance_data())
        session = ClassSession.objects.get()
        self.client.force_login(self.other_teacher)
        self.assertEqual(self.client.get(reverse("courses:edit_session", args=[session.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("courses:delete_session", args=[session.pk])).status_code, 404)
        self.assertTrue(ClassSession.objects.exists())

    def test_student_sees_attendance_taken_by_teacher(self):
        self.client.post(self.url, self.attendance_data())
        self.client.force_login(self.student2)
        response = self.client.get(reverse("courses:my_courses"))
        self.assertContains(response, "1 / 2 堂")
        self.assertContains(response, "0%")  # one lesson, absent


# ---------------------------------------------------------------------------
# Administrator: courses, teachers, assignments
# ---------------------------------------------------------------------------


class AdminCourseTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin_demo", ROLE_ADMIN)
        self.teacher = make_user("teacher_lin", ROLE_TEACHER)
        self.student = make_user("student_a")
        self.client.force_login(self.admin)

    def test_admin_home_is_course_management(self):
        self.assertRedirects(self.client.get(reverse("courses:dashboard")), reverse("courses:course_list"))
        self.assertContains(self.client.get(reverse("courses:course_list")), "課程管理")

    def test_create_course_with_teacher(self):
        response = self.client.post(reverse("courses:course_create"), form_data(teacher=self.teacher.pk, credits="2"))
        course = Course.objects.get()
        self.assertRedirects(response, course.get_absolute_url())
        self.assertEqual((course.teacher, course.credits, course.total_sessions), (self.teacher, 2, 18))
        self.client.force_login(self.teacher)
        self.assertContains(self.client.get(reverse("courses:dashboard")), "Taiwan Culture")

    def test_teacher_clash_rejected(self):
        make_course("Existing", weekday=Weekday.FRIDAY, start=(13, 0), end=(15, 0), teacher=self.teacher)
        response = self.client.post(reverse("courses:course_create"), form_data(teacher=self.teacher.pk))
        self.assertEqual(response.status_code, 200)
        self.assertIn("同一時段不可授課兩門課程", response.context["form"].errors["teacher"][0])
        self.assertEqual(Course.objects.count(), 1)

    def test_students_cannot_be_chosen_as_teacher(self):
        response = self.client.post(reverse("courses:course_create"), form_data(teacher=self.student.pk))
        self.assertIn("teacher", response.context["form"].errors)

    def test_total_sessions_not_below_held(self):
        course = make_course()
        for i in range(3):
            ClassSession.objects.create(course=course, date=timezone.localdate() - timedelta(days=7 * i))
        response = self.client.post(
            reverse("courses:course_update", args=[course.pk]),
            form_data(name="Course", weekday="2", start_time="13:00", end_time="15:00", total_sessions="2"),
        )
        self.assertIn("已上課 3 堂", response.context["form"].errors["total_sessions"][0])

    def test_assign_required_respects_credit_limit(self):
        fill_credits(self.student, 24)
        course = make_course("Extra", weekday=Weekday.SATURDAY, credits=1)
        response = self.client.post(
            reverse("courses:enrollment_assign"), {"student": self.student.pk, "course": course.pk}, follow=True
        )
        self.assertContains(response, "超過學分上限")
        self.assertFalse(Enrollment.objects.filter(course=course).exists())

    def test_assign_conflicting_course_rejected(self):
        enroll(self.student, make_course("Morning", weekday=Weekday.MONDAY, start=(9, 0), end=(11, 0)))
        clash = make_course("Clash", weekday=Weekday.MONDAY, start=(10, 0), end=(12, 0))
        response = self.client.post(
            reverse("courses:enrollment_assign"), {"student": self.student.pk, "course": clash.pk}, follow=True
        )
        self.assertContains(response, "時間衝突")

    def test_cannot_assign_course_to_teacher(self):
        course = make_course()
        self.client.post(reverse("courses:enrollment_assign"), {"student": self.teacher.pk, "course": course.pk})
        self.assertFalse(Enrollment.objects.exists())

    def test_admin_can_take_attendance_for_any_course(self):
        course = make_course(teacher=self.teacher)
        enroll(self.student, course)
        self.client.post(
            reverse("courses:take_attendance", args=[course.pk]),
            {"date": timezone.localdate().isoformat(), f"status_{self.student.pk}": "late"},
        )
        self.assertEqual(Attendance.objects.get().status, "late")

    def test_delete_course_cascades(self):
        course = make_course()
        enroll(self.student, course)
        session = ClassSession.objects.create(course=course, date=timezone.localdate())
        Attendance.objects.create(session=session, student=self.student)
        response = self.client.get(reverse("courses:course_delete", args=[course.pk]))
        self.assertContains(response, "1 堂上課與點名紀錄")
        self.client.post(reverse("courses:course_delete", args=[course.pk]))
        self.assertFalse(Enrollment.objects.exists() or ClassSession.objects.exists() or Attendance.objects.exists())

    def test_student_schedule_page(self):
        enroll(self.student, make_course("Core"))
        response = self.client.get(reverse("courses:student_schedule", args=[self.student.pk]))
        self.assertContains(response, "student_a 的課表")
        self.assertContains(response, "尚差 12 學分")

    def test_moving_course_into_student_conflict_rejected(self):
        enroll(self.student, make_course("Fixed", weekday=Weekday.MONDAY, start=(9, 0), end=(11, 0)))
        moving = make_course("Moving", weekday=Weekday.TUESDAY, start=(9, 0), end=(11, 0))
        enroll(self.student, moving)
        response = self.client.post(
            reverse("courses:course_update", args=[moving.pk]),
            form_data(name="Moving", weekday="0", start_time="10:00", end_time="12:00"),
        )
        self.assertIn("重疊", response.context["form"].non_field_errors()[0])


class CourseValidationTests(TestCase):
    def setUp(self):
        self.client.force_login(make_user("admin_demo", ROLE_ADMIN))
        self.url = reverse("courses:course_create")

    def assertRejected(self, data, field, message):
        response = self.client.post(self.url, data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Course.objects.exists())
        self.assertIn(message, response.context["form"].errors[field])

    def test_end_time_must_be_after_start_time(self):
        self.assertRejected(form_data(start_time="10:00", end_time="09:00"), "end_time", "下課時間必須晚於上課時間。")
        self.assertRejected(form_data(start_time="10:00", end_time="10:00"), "end_time", "下課時間必須晚於上課時間。")

    def test_empty_course_name_rejected(self):
        self.assertRejected(form_data(name="   "), "name", "請輸入課程名稱。")

    def test_invalid_time_rejected(self):
        self.assertRejected(form_data(start_time="25:99"), "start_time", "請輸入有效的時間，例如 09:00。")

    def test_missing_weekday_rejected(self):
        self.assertRejected(form_data(weekday=""), "weekday", "請選擇上課星期。")

    def test_credits_range(self):
        self.assertRejected(form_data(credits="0"), "credits", "學分至少為 1。")
        self.assertRejected(form_data(credits="7"), "credits", "學分最多為 6。")


# ---------------------------------------------------------------------------
# Helpers, timetable logic and seeding
# ---------------------------------------------------------------------------


class ScheduleLogicTests(TestCase):
    def setUp(self):
        self.mon = make_course("Mon", weekday=0, start=(9, 0), end=(11, 0))
        self.wed = make_course("Wed", weekday=2, start=(13, 0), end=(14, 30))
        self.courses = [self.mon, self.wed]

    def test_stats(self):
        self.assertEqual(build_stats(self.courses, taipei(2026, 11, 2, 8)), {"total": 2, "weekly_hours": "3.5", "today": 1})

    def test_dashboard_stats_use_database(self):
        student = make_user("student_a")
        enroll(student, self.mon)
        enroll(student, self.wed, ELECTIVE)
        self.client.force_login(student)
        with mock.patch("courses.services.timezone.localtime", return_value=taipei(2026, 11, 4, 8)):
            response = self.client.get(reverse("courses:dashboard"))
        self.assertEqual(response.context["stats"], {"total": 2, "weekly_hours": "3.5", "today": 1})
        self.assertEqual(response.context["credits"]["total"], 6)

    def test_timetable_positions_and_weekend(self):
        table = build_timetable(self.courses, taipei(2026, 11, 2, 8))
        self.assertEqual(len(table["columns"]), 5)
        item = table["columns"][0]["items"][0]
        self.assertEqual((item["top"], item["height"]), (64, 128))
        self.courses.append(make_course("Weekend", weekday=Weekday.SATURDAY, start=(10, 0), end=(12, 0)))
        self.assertEqual(len(build_timetable(self.courses, taipei(2026, 11, 2, 8))["columns"]), 7)

    def test_upcoming(self):
        upcoming = get_upcoming(self.courses, taipei(2026, 11, 2, 12))  # Monday noon
        self.assertEqual([u["course"].name for u in upcoming], ["Wed", "Mon"])
        self.assertEqual(upcoming[1]["label"], "下週一")
        self.assertEqual(get_upcoming(self.courses, taipei(2026, 11, 2, 10))[0]["label"], "進行中")

    def test_summarize_attendance(self):
        summary = summarize_attendance({"present": 6, "late": 1, "absent": 2, "leave": 1})
        self.assertEqual((summary["total"], summary["attended"], summary["rate"]), (10, 7, 70))
        self.assertIsNone(summarize_attendance({})["rate"])


class SeedCommandTests(TestCase):
    def test_seed_is_idempotent(self):
        teacher = make_user("teacher_lin", ROLE_TEACHER)
        student = make_user("student_a")
        for _ in range(2):
            call_command("seed_courses", student="student_a", stdout=StringIO())
        self.assertEqual(Course.objects.count(), 10)
        self.assertEqual(Enrollment.objects.filter(student=student, kind=REQUIRED).count(), 5)
        self.assertEqual(sum(e.course.credits for e in student.enrollments.all()), 15)
        self.assertEqual(Course.objects.get(name="Taiwan Culture").teacher, teacher)
        sessions = ClassSession.objects.count()
        call_command("seed_courses", stdout=StringIO())
        self.assertEqual(ClassSession.objects.count(), sessions)

    def test_seed_unknown_user_fails_clearly(self):
        with self.assertRaises(CommandError):
            call_command("seed_courses", student="nobody", stdout=StringIO())
