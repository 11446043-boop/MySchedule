"""URLs for account administration (帳號管理), mounted at /manage/."""

from django.urls import path

from . import views

app_name = "manage"

urlpatterns = [
    path("users/", views.manage_users, name="users"),  # 帳號管理
    path("users/add/", views.account_create, name="user_add"),  # 新增帳號
    path("users/<int:pk>/role/", views.manage_user_role, name="user_role"),  # 變更角色 (POST)
    path("users/<int:pk>/password/", views.reset_password, name="user_password"),  # 重設密碼 (POST)
]
