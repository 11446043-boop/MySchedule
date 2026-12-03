"""Authentication (who are you?) and account administration (who may do what?).

There is no public sign-up: like a real university, administrators create
every account (學生 / 教師 / 管理員) and hand out the initial password.
"""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.views import LoginView
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from courses.services import redirect_back

from .demo import DEMO_LOGINS
from .forms import (
    AccountCreateForm,
    LoginForm,
    ProfileForm,
    RoleForm,
    StyledPasswordChangeForm,
    generate_password,
)
from .roles import (
    ROLE_CHOICES,
    ROLE_STUDENT,
    ROLE_TEACHER,
    get_role,
    get_role_label,
    set_role,
)

User = get_user_model()


# ---------------------------------------------------------------------------
# Authentication: login, logout, profile, password
# ---------------------------------------------------------------------------


class SignInView(LoginView):
    """登入 — Django's LoginView checks the hashed password for us."""

    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if settings.DEMO_LOGIN_PASSWORD:
            context["demo_accounts"] = DEMO_LOGINS.items()
        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        selected = self.request.POST.get("demo_account")
        if settings.DEMO_LOGIN_PASSWORD and selected in DEMO_LOGINS:
            kwargs["data"] = {"username": selected, "password": settings.DEMO_LOGIN_PASSWORD}
        return kwargs

    def form_valid(self, form):
        user = form.get_user()
        messages.success(self.request, f"歡迎回來，{user.first_name or user.username}！")
        return super().form_valid(form)


@require_POST
def logout_view(request):
    """登出 — POST only (with CSRF token), then the session is cleared."""
    logout(request)
    messages.success(request, "您已成功登出。")
    return redirect("accounts:login")


@login_required
def profile(request):
    """個人資料 — always the logged-in user's own profile; the role is read-only."""
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "個人資料已更新。")
            return redirect("accounts:profile")
    else:
        form = ProfileForm(instance=request.user)
    user = request.user
    context = {
        "form": form,
        "role": get_role(user),
        "course_count": user.enrollments.count(),
        "credit_total": user.enrollments.aggregate(t=Sum("course__credits"))["t"] or 0,
        "teaching_count": user.teaching_courses.count(),
    }
    return render(request, "accounts/profile.html", context)


@login_required
def password_change(request):
    """變更密碼 — users should replace the initial password from the administrator."""
    if request.method == "POST":
        form = StyledPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)  # stay logged in
            messages.success(request, "密碼已變更。")
            return redirect("accounts:profile")
    else:
        form = StyledPasswordChangeForm(request.user)
    return render(request, "accounts/password_change.html", {"form": form})


# ---------------------------------------------------------------------------
# 帳號管理 (administrators). Permission checks happen on the server:
# students and teachers who type these URLs get HTTP 403.
# ---------------------------------------------------------------------------


@login_required
@permission_required("auth.view_user", raise_exception=True)
def manage_users(request):
    """帳號管理 — every account, filterable by role."""
    users = (
        User.objects.annotate(
            course_count=Count("enrollments", distinct=True),
            teaching_count=Count("teaching_courses", distinct=True),
            credit_total=Sum("enrollments__course__credits"),
        )
        .prefetch_related("groups")
        .order_by("-is_superuser", "-is_staff", "username")
    )
    rows = [{"user": u, "role": get_role(u), "role_label": get_role_label(u)} for u in users]
    counts = {role: sum(1 for r in rows if r["role"] == role) for role, _ in ROLE_CHOICES}
    tab = request.GET.get("role", "")
    if tab in counts:
        rows = [r for r in rows if r["role"] == tab]
    context = {
        "rows": rows,
        "counts": counts,
        "total": sum(counts.values()),
        "tab": tab,
        "role_choices": ROLE_CHOICES,
        "can_change": request.user.has_perm("auth.change_user"),
        "credit_min": settings.CREDIT_MIN,
        "credit_max": settings.CREDIT_MAX,
    }
    return render(request, "accounts/manage_users.html", context)


@login_required
@permission_required("auth.add_user", raise_exception=True)
def account_create(request):
    """新增帳號 — the initial password is shown once to the administrator."""
    if request.method == "POST":
        form = AccountCreateForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(
                request,
                f"已建立{get_role_label(user)}帳號「{user.username}」。初始密碼：{form.generated_password}"
                "（只會顯示這一次，請轉交給使用者並提醒登入後變更密碼）",
            )
            return redirect(f"{redirect('manage:users').url}?role={form.cleaned_data['role']}")
    else:
        form = AccountCreateForm(initial={"role": request.GET.get("role", ROLE_STUDENT)})
    return render(request, "accounts/account_form.html", {"form": form})


def _protected(request, target):
    """Administrators may not change their own account or a superuser here."""
    if target == request.user:
        messages.error(request, "無法在此變更自己的帳號，請使用「個人資料」。")
        return True
    if target.is_superuser:
        messages.error(request, "超級管理員的帳號無法在此變更。")
        return True
    return False


@login_required
@permission_required("auth.change_user", raise_exception=True)
@require_POST
def manage_user_role(request, pk):
    """Change one user's role (學生 / 教師 / 管理員)."""
    target = get_object_or_404(User, pk=pk)
    form = RoleForm(request.POST)
    if not form.is_valid():
        messages.error(request, "角色選項無效。")
    elif not _protected(request, target):
        new_role = form.cleaned_data["role"]
        teaching = target.teaching_courses.count()
        enrolled = target.enrollments.count()
        if new_role != ROLE_TEACHER and teaching:
            messages.error(request, f"「{target.username}」仍是 {teaching} 門課程的授課教師，請先更換授課教師。")
        elif new_role != ROLE_STUDENT and enrolled:
            messages.error(request, f"「{target.username}」仍有 {enrolled} 門選課紀錄，請先移除後再變更角色。")
        else:
            set_role(target, new_role)
            messages.success(request, f"已將「{target.username}」的角色變更為{get_role_label(target)}。")
    return redirect_back(request, "manage:users")


@login_required
@permission_required("auth.change_user", raise_exception=True)
@require_POST
def reset_password(request, pk):
    """重設密碼 — generates a new random password and shows it once."""
    target = get_object_or_404(User, pk=pk)
    if not _protected(request, target):
        password = generate_password()
        target.set_password(password)
        target.save(update_fields=["password"])
        messages.success(request, f"已重設「{target.username}」的密碼。新密碼：{password}（只會顯示這一次）")
    return redirect_back(request, "manage:users")
