"""Create local demo accounts for the classroom demonstration.

    python manage.py create_demo_users

    superadmin     超級管理員 (Django superuser: every permission)
    admin_demo     管理員 (administrator, is_staff, NOT superuser)
    teacher_lin    教師
    teacher_chen   教師
    teacher_wang   教師
    student_a      學生
    student_b      學生

You are asked to type a password, so no password is ever stored in the
repository. Existing accounts are left unchanged (their password is not reset).
For automated scripts you may pass --password, but avoid committing it anywhere.
"""

import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from accounts.demo import DEMO_USERS, SUPERUSER
from accounts.roles import set_role


class Command(BaseCommand):
    help = "Create local demo accounts (1 superuser, 1 admin, 3 teachers, 2 students)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            help="Password for all new demo accounts (you are prompted if omitted).",
        )

    def handle(self, *args, **options):
        User = get_user_model()
        usernames = [SUPERUSER[0]] + [row[0] for row in DEMO_USERS]
        if all(User.objects.filter(username=name).exists() for name in usernames):
            self.stdout.write("All demo accounts already exist. Nothing to do.")
            return

        password = options["password"] or self._ask_password()
        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError("Password rejected: " + " ".join(exc.messages))

        username, display_name = SUPERUSER
        if User.objects.filter(username=username).exists():
            self.stdout.write(f"- {username}: already exists, unchanged")
        else:
            User.objects.create_superuser(username=username, email="", password=password, first_name=display_name)
            self.stdout.write(self.style.SUCCESS(f"- {username}: created ({display_name}, superuser)"))

        for username, display_name, role in DEMO_USERS:
            if User.objects.filter(username=username).exists():
                self.stdout.write(f"- {username}: already exists, unchanged")
                continue
            user = User.objects.create_user(username=username, password=password, first_name=display_name)
            set_role(user, role)
            self.stdout.write(self.style.SUCCESS(f"- {username}: created ({display_name}, {role})"))

    def _ask_password(self):
        password = getpass.getpass("Password for the demo accounts: ")
        if password != getpass.getpass("Password (again): "):
            raise CommandError("Passwords did not match.")
        if not password:
            raise CommandError("Password cannot be empty.")
        return password
