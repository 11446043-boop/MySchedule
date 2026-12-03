"""Harden Django's built-in user admin for non-superuser administrators.

A 管理員 may manage accounts and roles (groups / is_staff), but must not be
able to grant superuser status or edit a superuser account (for example by
resetting its password) — that would let them escalate their own privileges.
"""

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

User = get_user_model()

admin.site.unregister(User)


@admin.register(User)
class SafeUserAdmin(UserAdmin):
    list_display = ("username", "first_name", "email", "is_staff", "is_superuser", "is_active")

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser:
            readonly += ["is_superuser", "user_permissions", "last_login", "date_joined"]
        return readonly

    def _protects_superuser(self, request, obj):
        return obj is not None and obj.is_superuser and not request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        if self._protects_superuser(request, obj):
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if self._protects_superuser(request, obj):
            return False
        return super().has_delete_permission(request, obj)
