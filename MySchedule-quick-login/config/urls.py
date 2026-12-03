"""Top-level URL configuration for MySchedule."""

from django.contrib import admin
from django.urls import include, path

# Traditional Chinese titles for the built-in Django admin site.
admin.site.site_header = "MySchedule 系統管理"
admin.site.site_title = "MySchedule 系統管理"
admin.site.index_title = "資料管理"

urlpatterns = [
    path("admin/", admin.site.urls),  # Django admin (staff only)
    path("accounts/", include("accounts.urls")),  # 登入 / 註冊 / 登出 / 個人資料
    path("manage/", include("accounts.manage_urls")),  # 管理員專區
    path("", include("courses.urls")),  # 我的課表 / 課程管理
]
