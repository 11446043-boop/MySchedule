"""Load an illustrative semester: courses, teachers, lessons and attendance.

Usage:
    python manage.py seed_courses                      # courses + past lessons
    python manage.py seed_courses --student student_a  # + 5 core courses as 必修 for that student

Run `python manage.py create_demo_users` first so the teacher accounts exist
(teacher_lin, teacher_chen, teacher_wang); otherwise courses have no teacher.

Safe to run many times: nothing is duplicated. All data is fictional.
"""

from datetime import date, time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from courses.models import Attendance, ClassSession, Course, CourseColor, Enrollment, Weekday

W = Weekday
C = CourseColor
# name, teacher, weekday, start, end, room, credits, colour, open for 選課, core (必修 for --student)
COURSES = [
    ("Chinese Language and Culture", "teacher_lin", W.MONDAY, (9, 0), (11, 0), "A301", 3, C.INDIGO, True, True),
    ("Cross-Border E-commerce", "teacher_chen", W.TUESDAY, (10, 0), (12, 0), "B205", 3, C.BLUE, True, True),
    ("Enterprise Case Analysis", "teacher_wang", W.WEDNESDAY, (13, 0), (15, 0), "C402", 3, C.TEAL, True, True),
    ("International Commercial Disputes", "teacher_wang", W.THURSDAY, (9, 0), (11, 0), "A203", 3, C.AMBER, False, True),
    ("Taiwan Culture", "teacher_lin", W.FRIDAY, (14, 0), (16, 0), "B301", 3, C.GREEN, True, True),
    ("Business English", "teacher_lin", W.THURSDAY, (13, 0), (15, 0), "D105", 2, C.ROSE, True, False),
    ("Digital Marketing", "teacher_chen", W.TUESDAY, (13, 0), (15, 0), "B108", 3, C.SLATE, True, False),
    # Overlaps Chinese Language and Culture (Mon 09:00–11:00) -> shows the clash check.
    ("Data Analysis with Python", "teacher_wang", W.MONDAY, (10, 0), (12, 0), "E201", 3, C.BLUE, True, False),
    ("Project Management", "teacher_chen", W.FRIDAY, (9, 0), (12, 0), "F201", 3, C.TEAL, True, False),
    ("Japanese for Business", "teacher_wang", W.WEDNESDAY, (9, 0), (11, 0), "D203", 2, C.INDIGO, True, False),
]


def lesson_dates(course, until):
    """Every meeting day of the course from the semester start until `until`."""
    first = date.fromisoformat(settings.SEMESTER_START)
    day = first + timedelta(days=(course.weekday - first.weekday()) % 7)
    dates = []
    while day < until and len(dates) < course.total_sessions:
        dates.append(day)
        day += timedelta(days=7)
    return dates


def demo_status(week, course_id, student_id):
    """A fixed, realistic-looking pattern: mostly 出席, sometimes 遲到/請假/缺席."""
    value = (week * 7 + course_id * 3 + student_id * 5) % 20
    if value == 0:
        return Attendance.Status.ABSENT
    if value == 1:
        return Attendance.Status.LATE
    if value == 2:
        return Attendance.Status.LEAVE
    return Attendance.Status.PRESENT


class Command(BaseCommand):
    help = "Create sample courses, teachers' lessons and attendance (no duplicates)."

    def add_arguments(self, parser):
        parser.add_argument("--student", help="Username that receives the 5 core courses as 必修, e.g. student_a")

    def handle(self, *args, **options):
        User = get_user_model()
        created = 0
        for name, teacher, weekday, start, end, room, credits, color, is_open, _core in COURSES:
            course, was_created = Course.objects.get_or_create(
                name=name,
                defaults={
                    "teacher": User.objects.filter(username=teacher).first(),
                    "weekday": weekday,
                    "start_time": time(*start),
                    "end_time": time(*end),
                    "classroom": room,
                    "credits": credits,
                    "color": color,
                    "is_open": is_open,
                },
            )
            if not was_created and course.teacher is None:
                course.teacher = User.objects.filter(username=teacher).first()
                course.save(update_fields=["teacher"])
            created += was_created
        self.stdout.write(self.style.SUCCESS(f"Courses: {created} created, {Course.objects.count()} in total."))

        if options.get("student"):
            self.assign_core(User, options["student"])
        self.create_lessons()

    def assign_core(self, User, username):
        try:
            student = User.objects.get(username=username)
        except User.DoesNotExist:
            raise CommandError(
                f"User '{username}' does not exist. Run `python manage.py create_demo_users` first."
            )
        assigned = 0
        for name, *_rest, core in COURSES:
            if not core:
                continue
            course = Course.objects.get(name=name)
            if Enrollment.objects.filter(student=student, course=course).exists():
                continue
            enrollment = Enrollment(student=student, course=course, kind=Enrollment.Kind.REQUIRED)
            try:
                enrollment.full_clean()  # same clash and credit checks as the website
            except ValidationError as exc:
                self.stdout.write(self.style.WARNING(f"Skipped '{name}': {exc.messages[0]}"))
                continue
            enrollment.save()
            assigned += 1
        self.stdout.write(self.style.SUCCESS(f"Required courses for '{username}': {assigned} newly assigned."))

    def create_lessons(self):
        """Past lessons up to yesterday, with attendance for the enrolled students."""
        today = timezone.localdate()
        lessons = records = 0
        for course in Course.objects.prefetch_related("enrollments"):
            student_ids = [e.student_id for e in course.enrollments.all()]
            for week, day in enumerate(lesson_dates(course, today)):
                session, made = ClassSession.objects.get_or_create(
                    course=course, date=day, defaults={"topic": f"第 {week + 1} 週課程"}
                )
                lessons += made
                for student_id in student_ids:
                    _, made = Attendance.objects.get_or_create(
                        session=session,
                        student_id=student_id,
                        defaults={"status": demo_status(week, course.pk, student_id)},
                    )
                    records += made
        self.stdout.write(self.style.SUCCESS(f"Lessons: {lessons} created; attendance records: {records} created."))
