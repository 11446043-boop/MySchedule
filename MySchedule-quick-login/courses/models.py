"""Database models for MySchedule.

    Course        a class offered this semester, taught by one teacher (教師)
    Enrollment    "this student takes this course" — 必修 (assigned) or 選修 (chosen)
    ClassSession  one lesson that actually took place (used for progress)
    Attendance    whether a student was 出席 / 遲到 / 缺席 / 請假 in one lesson

Rules that are enforced here (so they apply everywhere — website and Django admin):
- end time must be after start time
- a teacher never teaches two courses at the same time
- a student never has two courses at the same time
- a student never goes above CREDIT_MAX credits
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.urls import reverse


class Weekday(models.IntegerChoices):
    """Day of the week. Numbers match Python's date.weekday() (Monday = 0)."""

    MONDAY = 0, "星期一"
    TUESDAY = 1, "星期二"
    WEDNESDAY = 2, "星期三"
    THURSDAY = 3, "星期四"
    FRIDAY = 4, "星期五"
    SATURDAY = 5, "星期六"
    SUNDAY = 6, "星期日"


class CourseColor(models.TextChoices):
    """A small, safe palette. The value is used as a CSS class name."""

    INDIGO = "indigo", "靛藍"
    BLUE = "blue", "湛藍"
    TEAL = "teal", "青綠"
    GREEN = "green", "松綠"
    AMBER = "amber", "琥珀"
    ROSE = "rose", "玫瑰"
    SLATE = "slate", "石板灰"


def overlapping(queryset, weekday, start_time, end_time):
    """Rows of `queryset` on the same weekday whose time overlaps start–end.

    Two time ranges overlap when each one starts before the other ends,
    so 09:00–10:00 and 10:00–11:00 do NOT overlap.
    """
    return queryset.filter(weekday=weekday, start_time__lt=end_time, end_time__gt=start_time)


class Course(models.Model):
    name = models.CharField("課程名稱", max_length=150)
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="teaching_courses",
        verbose_name="授課教師",
    )
    weekday = models.PositiveSmallIntegerField("星期", choices=Weekday.choices)
    start_time = models.TimeField("上課時間")
    end_time = models.TimeField("下課時間")
    classroom = models.CharField("教室／地點", max_length=100, blank=True)
    credits = models.PositiveSmallIntegerField(
        "學分", default=3, validators=[MinValueValidator(1), MaxValueValidator(6)]
    )
    total_sessions = models.PositiveSmallIntegerField(
        "總堂數",
        default=18,
        validators=[MinValueValidator(1), MaxValueValidator(36)],
        help_text="本學期預計上課次數，例如每週一次共 18 週。",
    )
    color = models.CharField(
        "課程顏色", max_length=20, choices=CourseColor.choices, default=CourseColor.INDIGO
    )
    is_open = models.BooleanField(
        "開放學生選課",
        default=True,
        help_text="勾選後，學生可在「選課」頁面自行加選；未勾選則只能由管理員指派。",
    )
    notes = models.TextField("備註", blank=True)
    created_at = models.DateTimeField("建立時間", auto_now_add=True)
    updated_at = models.DateTimeField("更新時間", auto_now=True)

    class Meta:
        ordering = ["weekday", "start_time", "name"]
        verbose_name = "課程"
        verbose_name_plural = "課程"

    def __str__(self):
        return f"{self.name}（{self.get_weekday_display()} {self.time_range}）"

    def get_absolute_url(self):
        return reverse("courses:course_detail", args=[self.pk])

    # ----- Helpers used by templates and statistics -----

    @property
    def time_range(self):
        """e.g. '09:00–11:00' (24-hour clock)."""
        if not (self.start_time and self.end_time):
            return ""
        return f"{self.start_time:%H:%M}–{self.end_time:%H:%M}"

    @property
    def duration_minutes(self):
        if not (self.start_time and self.end_time):
            return 0
        start = self.start_time.hour * 60 + self.start_time.minute
        end = self.end_time.hour * 60 + self.end_time.minute
        return max(end - start, 0)

    @property
    def teacher_name(self):
        if not self.teacher:
            return "未指派"
        return self.teacher.first_name or self.teacher.username

    @property
    def held_sessions(self):
        """How many lessons have taken place (uses an annotation when present)."""
        if hasattr(self, "held_count"):
            return self.held_count
        return self.sessions.count()

    @property
    def progress_percent(self):
        if not self.total_sessions:
            return 0
        return min(100, round(self.held_sessions * 100 / self.total_sessions))

    def overlaps(self, other):
        return (
            self.weekday == other.weekday
            and self.start_time < other.end_time
            and other.start_time < self.end_time
        )

    def clean(self):
        """Server-side validation. Runs for ModelForms and the Django admin."""
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "下課時間必須晚於上課時間。"})
        has_schedule = self.weekday is not None and self.start_time and self.end_time
        if not has_schedule:
            return

        # 1. A teacher cannot teach two classes at the same time.
        if self.teacher_id:
            clash = overlapping(
                Course.objects.filter(teacher_id=self.teacher_id), self.weekday, self.start_time, self.end_time
            ).exclude(pk=self.pk).first()
            if clash:
                raise ValidationError(
                    {"teacher": f"此教師在{clash.get_weekday_display()} {clash.time_range} 已有「{clash.name}」，同一時段不可授課兩門課程。"}
                )

        if not self.pk:
            return

        # 2. Total sessions cannot be lower than lessons already held.
        held = self.sessions.count()
        if self.total_sessions is not None and self.total_sessions < held:
            raise ValidationError({"total_sessions": f"已上課 {held} 堂，總堂數不可少於已上課堂數。"})

        # 3. Moving the course must not create a clash for an enrolled student.
        for enrollment in self.enrollments.select_related("student"):
            conflict = find_conflict(enrollment.student, self)
            if conflict:
                name = enrollment.student.first_name or enrollment.student.username
                raise ValidationError(
                    f"修改後的時段會與學生「{name}」已修的「{conflict.name}」"
                    f"（{conflict.get_weekday_display()} {conflict.time_range}）重疊，請調整時間。"
                )


def find_conflict(student, course):
    """Return a course the student already takes that overlaps `course`, or None."""
    taken = Course.objects.filter(enrollments__student=student)
    return overlapping(taken, course.weekday, course.start_time, course.end_time).exclude(pk=course.pk).first()


def student_credits(student, exclude_course=None):
    """Total credits of all courses the student is enrolled in."""
    enrollments = Enrollment.objects.filter(student=student)
    if exclude_course is not None:
        enrollments = enrollments.exclude(course=exclude_course)
    return enrollments.aggregate(total=Sum("course__credits"))["total"] or 0


class Enrollment(models.Model):
    class Kind(models.TextChoices):
        REQUIRED = "required", "必修"  # assigned by an administrator, student cannot drop it
        ELECTIVE = "elective", "選修"  # chosen by the student

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enrollments", verbose_name="學生"
    )
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="enrollments", verbose_name="課程"
    )
    kind = models.CharField("修課類別", max_length=10, choices=Kind.choices, default=Kind.ELECTIVE)
    created_at = models.DateTimeField("加入時間", auto_now_add=True)

    class Meta:
        ordering = ["course__weekday", "course__start_time"]
        verbose_name = "選課紀錄"
        verbose_name_plural = "選課紀錄"
        constraints = [
            models.UniqueConstraint(fields=["student", "course"], name="unique_student_course"),
        ]

    def __str__(self):
        return f"{self.student} — {self.course.name}（{self.get_kind_display()}）"

    @property
    def is_required(self):
        return self.kind == self.Kind.REQUIRED

    def clean(self):
        if not (self.student_id and self.course_id):
            return
        duplicate = Enrollment.objects.filter(student_id=self.student_id, course_id=self.course_id)
        if duplicate.exclude(pk=self.pk).exists():
            raise ValidationError("已經修習這門課程，不需要重複加入。")

        conflict = find_conflict(self.student, self.course)
        if conflict:
            raise ValidationError(
                f"時間衝突：「{self.course.name}」（{self.course.get_weekday_display()} "
                f"{self.course.time_range}）與已修的「{conflict.name}」（{conflict.time_range}）重疊。"
            )

        total = student_credits(self.student, exclude_course=self.course) + self.course.credits
        if total > settings.CREDIT_MAX:
            raise ValidationError(
                f"超過學分上限：加入「{self.course.name}」（{self.course.credits} 學分）後共 {total} 學分，"
                f"本學期最多 {settings.CREDIT_MAX} 學分。"
            )


class ClassSession(models.Model):
    """One lesson that took place. Created when the teacher takes attendance."""

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="sessions", verbose_name="課程")
    date = models.DateField("上課日期")
    topic = models.CharField("上課主題", max_length=200, blank=True)
    created_at = models.DateTimeField("建立時間", auto_now_add=True)

    class Meta:
        ordering = ["date"]
        verbose_name = "上課紀錄"
        verbose_name_plural = "上課紀錄"
        constraints = [models.UniqueConstraint(fields=["course", "date"], name="unique_course_date")]

    def __str__(self):
        return f"{self.course.name} {self.date:%Y/%m/%d}"


class Attendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = "present", "出席"
        LATE = "late", "遲到"
        ABSENT = "absent", "缺席"
        LEAVE = "leave", "請假"

    session = models.ForeignKey(
        ClassSession, on_delete=models.CASCADE, related_name="records", verbose_name="上課紀錄"
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attendance_records", verbose_name="學生"
    )
    status = models.CharField("出缺席", max_length=10, choices=Status.choices, default=Status.PRESENT)

    class Meta:
        ordering = ["session__date"]
        verbose_name = "出缺席紀錄"
        verbose_name_plural = "出缺席紀錄"
        constraints = [models.UniqueConstraint(fields=["session", "student"], name="unique_session_student")]

    def __str__(self):
        return f"{self.student} {self.session} {self.get_status_display()}"


ATTENDED = {Attendance.Status.PRESENT, Attendance.Status.LATE}


def summarize_attendance(status_counts):
    """{'present': 5, 'late': 1, ...} -> counts plus an attendance rate.

    出席 and 遲到 count as attended; the rate is attended / recorded lessons.
    """
    summary = {status: status_counts.get(status, 0) for status in Attendance.Status.values}
    total = sum(summary.values())
    attended = summary["present"] + summary["late"]
    summary.update(
        {
            "total": total,
            "attended": attended,
            "rate": round(attended * 100 / total) if total else None,
        }
    )
    return summary
