from django.contrib import admin

from .models import Attendance, ClassSession, Course, Enrollment


class EnrollmentInline(admin.TabularInline):
    model = Enrollment
    extra = 0
    autocomplete_fields = ("student",)


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("name", "teacher", "weekday", "start_time", "end_time", "classroom", "credits", "total_sessions", "is_open")
    list_filter = ("weekday", "is_open", "credits")
    search_fields = ("name", "teacher__username", "teacher__first_name", "classroom")
    list_select_related = ("teacher",)
    autocomplete_fields = ("teacher",)
    inlines = [EnrollmentInline]


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "course", "kind", "created_at")
    list_filter = ("kind", "course__weekday")
    search_fields = ("student__username", "student__first_name", "course__name")
    list_select_related = ("student", "course")


class AttendanceInline(admin.TabularInline):
    model = Attendance
    extra = 0
    autocomplete_fields = ("student",)


@admin.register(ClassSession)
class ClassSessionAdmin(admin.ModelAdmin):
    list_display = ("course", "date", "topic")
    list_filter = ("course",)
    date_hierarchy = "date"
    inlines = [AttendanceInline]
