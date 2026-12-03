from django.urls import path

from . import manage_views, teacher_views, views

app_name = "courses"

urlpatterns = [
    # Everyone (the page content depends on the role)
    path("", views.dashboard, name="dashboard"),  # 我的課表／教學總覽
    path("courses/", views.course_list, name="course_list"),  # 學生：選課／管理員：課程管理
    path("courses/<int:pk>/", views.course_detail, name="course_detail"),  # 課程詳情
    # Students
    path("my-courses/", views.my_courses, name="my_courses"),  # 我的課程
    path("courses/<int:pk>/enroll/", views.course_enroll, name="course_enroll"),  # 加選 (POST)
    path("courses/<int:pk>/drop/", views.course_drop, name="course_drop"),  # 退選 (POST)
    # Teachers (own courses) and administrators
    path("courses/<int:pk>/attendance/", teacher_views.take_attendance, name="take_attendance"),  # 點名
    path("sessions/<int:pk>/", teacher_views.edit_session, name="edit_session"),  # 編輯點名
    path("sessions/<int:pk>/delete/", teacher_views.delete_session, name="delete_session"),  # (POST)
    # Administrators
    path("courses/add/", manage_views.course_create, name="course_create"),  # 新增課程
    path("courses/<int:pk>/edit/", manage_views.course_update, name="course_update"),  # 編輯課程
    path("courses/<int:pk>/delete/", manage_views.course_delete, name="course_delete"),  # 刪除課程
    path("students/<int:pk>/", manage_views.student_schedule, name="student_schedule"),  # 學生課表
    path("enrollments/assign/", manage_views.enrollment_assign, name="enrollment_assign"),  # 指派 (POST)
    path("enrollments/<int:pk>/remove/", manage_views.enrollment_remove, name="enrollment_remove"),  # (POST)
]
