from django.apps import AppConfig
from django.db.models.signals import post_migrate


def create_role_groups(sender, **kwargs):
    """After every `migrate`, make sure the 學生 / 管理員 groups exist."""
    from .roles import ensure_role_groups

    ensure_role_groups()


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "帳號與角色"

    def ready(self):
        # No sender filter: this runs after each app is migrated, so the
        # course permissions already exist by the time the last call runs.
        post_migrate.connect(create_role_groups, dispatch_uid="accounts_create_role_groups")
