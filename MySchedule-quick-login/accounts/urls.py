from django.urls import path

from . import views

app_name = "accounts"

# There is no sign-up page: administrators create accounts (帳號管理).
urlpatterns = [
    path("login/", views.SignInView.as_view(), name="login"),  # 登入
    path("logout/", views.logout_view, name="logout"),  # 登出 (POST only)
    path("profile/", views.profile, name="profile"),  # 個人資料
    path("password/", views.password_change, name="password_change"),  # 變更密碼
]
