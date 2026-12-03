"""Login, account and profile forms (all labels in Traditional Chinese)."""

import secrets

from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm

from courses.forms import add_bootstrap_classes

from .roles import ROLE_CHOICES, ROLE_STUDENT, set_role

User = get_user_model()

PASSWORD_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789"


def generate_password():
    """A random, easy-to-read initial password such as 'Xk7m-Pq2r-Tz9w'."""
    groups = ["".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(4)) for _ in range(3)]
    return "-".join(groups)


class AccountCreateForm(forms.ModelForm):
    """新增帳號 — only administrators create accounts (like a real university)."""

    role = forms.ChoiceField(label="角色", choices=ROLE_CHOICES, initial=ROLE_STUDENT)
    password = forms.CharField(
        label="初始密碼（選填）",
        required=False,
        strip=False,
        widget=forms.TextInput(attrs={"placeholder": "留白則自動產生", "autocomplete": "off"}),
        help_text="留白時系統會自動產生一組隨機密碼，建立後顯示一次，請轉交給使用者。",
    )

    class Meta:
        model = User
        fields = ("username", "first_name", "email")
        labels = {"username": "帳號", "first_name": "姓名", "email": "電子郵件（選填）"}
        help_texts = {"username": "例如學號或教職員編號；可使用英文字母、數字及 @ . + - _。"}
        error_messages = {
            "username": {"unique": "此帳號已存在，請使用其他帳號。"},
            "email": {"invalid": "請輸入有效的電子郵件地址。"},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs["placeholder"] = "例如：s11446043"
        self.fields["username"].error_messages["required"] = "請輸入帳號。"
        self.fields["first_name"].required = True
        self.fields["first_name"].error_messages["required"] = "請輸入姓名。"
        self.fields["first_name"].widget.attrs["placeholder"] = "例如：王小明"
        add_bootstrap_classes(self)

    def clean_password(self):
        password = self.cleaned_data.get("password") or ""
        if password:
            password_validation.validate_password(password)
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        self.generated_password = self.cleaned_data["password"] or generate_password()
        user.set_password(self.generated_password)  # stored as a hash, never in plain text
        user.is_superuser = False
        if commit:
            user.save()
            set_role(user, self.cleaned_data["role"])
        return user


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "帳號或密碼不正確，請再試一次（英文字母區分大小寫）。",
        "inactive": "此帳號已被停用。",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "帳號"
        self.fields["username"].widget.attrs["placeholder"] = "請輸入帳號"
        self.fields["username"].error_messages["required"] = "請輸入帳號。"
        self.fields["password"].label = "密碼"
        self.fields["password"].widget.attrs["placeholder"] = "請輸入密碼"
        self.fields["password"].error_messages["required"] = "請輸入密碼。"
        add_bootstrap_classes(self)


class ProfileForm(forms.ModelForm):
    """A user may edit their name and e-mail — but not their role."""

    class Meta:
        model = User
        fields = ("first_name", "email")
        labels = {"first_name": "姓名", "email": "電子郵件"}
        error_messages = {"email": {"invalid": "請輸入有效的電子郵件地址。"}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].required = True
        self.fields["first_name"].error_messages["required"] = "請輸入姓名。"
        add_bootstrap_classes(self)


class StyledPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "目前密碼"
        self.fields["new_password1"].label = "新密碼"
        self.fields["new_password2"].label = "確認新密碼"
        add_bootstrap_classes(self)


class RoleForm(forms.Form):
    """Used by administrators on the 帳號管理 page."""

    role = forms.ChoiceField(choices=ROLE_CHOICES, label="角色")
