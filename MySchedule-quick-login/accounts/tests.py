"""Tests for authentication (who you are) and authorization (what you may do)."""

import re
from datetime import time
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import NoReverseMatch, reverse

from courses.models import Course, Enrollment

from .roles import ADMIN_GROUP, ROLE_ADMIN, ROLE_STUDENT, ROLE_TEACHER, TEACHER_GROUP, get_role, set_role

User = get_user_model()
PASSWORD = "Str0ng-Test-Passw0rd!"


def make_user(username, role=ROLE_STUDENT):
    user = User.objects.create_user(username=username, password=PASSWORD, first_name=username)
    set_role(user, role)
    return user


def last_message(response):
    return [str(m) for m in response.context["messages"]][-1]


class NoPublicSignUpTests(TestCase):
    def test_register_page_does_not_exist(self):
        self.assertEqual(self.client.get("/accounts/register/").status_code, 404)
        with self.assertRaises(NoReverseMatch):
            reverse("accounts:register")

    def test_login_page_explains_accounts_come_from_admin(self):
        self.assertContains(self.client.get(reverse("accounts:login")), "帳號由學校統一建立")


class LoginLogoutTests(TestCase):
    @override_settings(DEMO_LOGIN_PASSWORD=PASSWORD)
    def test_shortcuts_sign_in_as_each_seeded_account(self):
        call_command("create_demo_users", password=PASSWORD, stdout=StringIO())
        url = reverse("accounts:login")
        page = self.client.get(url)
        self.assertNotContains(page, PASSWORD)
        for account in User.objects.all():
            with self.subTest(account=account.username):
                self.assertContains(page, f'value="{account.username}"')
                response = self.client.post(url, {"demo_account": account.username, "next": reverse("accounts:profile")})
                self.assertRedirects(response, reverse("accounts:profile"))
                self.assertEqual(self.client.session["_auth_user_id"], str(account.pk))
                self.client.logout()

    @override_settings(DEMO_LOGIN_PASSWORD=PASSWORD)
    def test_shortcut_requires_a_listed_account_with_matching_password(self):
        make_user("other_student")
        User.objects.create_user("student_a", password="Changed-Pass-123!")
        for name in ("other_student", "student_a"):
            response = self.client.post(reverse("accounts:login"), {"demo_account": name})
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(DEMO_LOGIN_PASSWORD="")
    def test_shortcuts_disabled_outside_demo(self):
        make_user("superadmin")
        url = reverse("accounts:login")
        self.assertNotContains(self.client.get(url), "demo_account")
        self.client.post(url, {"demo_account": "superadmin"})
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_and_logout(self):
        make_user("student_a")
        response = self.client.post(reverse("accounts:login"), {"username": "student_a", "password": PASSWORD})
        self.assertRedirects(response, reverse("courses:dashboard"))
        response = self.client.post(reverse("accounts:logout"), follow=True)
        self.assertContains(response, "您已成功登出。")
        self.assertRedirects(self.client.get(reverse("courses:dashboard")), f"{reverse('accounts:login')}?next=/")

    def test_wrong_password_shows_chinese_error(self):
        make_user("student_a")
        response = self.client.post(reverse("accounts:login"), {"username": "student_a", "password": "wrong"})
        self.assertContains(response, "帳號或密碼不正確")

    def test_logout_requires_post(self):
        self.client.force_login(make_user("student_a"))
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)

    def test_password_change(self):
        user = make_user("student_a")
        self.client.force_login(user)
        response = self.client.post(
            reverse("accounts:password_change"),
            {"old_password": PASSWORD, "new_password1": "Brand-New-Pass-77", "new_password2": "Brand-New-Pass-77"},
            follow=True,
        )
        self.assertContains(response, "密碼已變更。")
        user.refresh_from_db()
        self.assertTrue(user.check_password("Brand-New-Pass-77"))


class AnonymousAccessTests(TestCase):
    def test_private_pages_redirect_to_login(self):
        student = make_user("student_a")
        course = Course.objects.create(name="C", weekday=0, start_time=time(9), end_time=time(11))
        urls = [
            reverse("courses:dashboard"),
            reverse("courses:my_courses"),
            reverse("courses:course_list"),
            reverse("courses:course_create"),
            reverse("courses:course_detail", args=[course.pk]),
            reverse("courses:take_attendance", args=[course.pk]),
            reverse("courses:student_schedule", args=[student.pk]),
            reverse("accounts:profile"),
            reverse("accounts:password_change"),
            reverse("manage:users"),
            reverse("manage:user_add"),
        ]
        for url in urls:
            self.assertRedirects(self.client.get(url), f"{reverse('accounts:login')}?next={url}", msg_prefix=url)


class AccountCreationTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin_demo", ROLE_ADMIN)
        self.client.force_login(self.admin)

    def create(self, **data):
        payload = {"role": ROLE_STUDENT, "username": "s001", "first_name": "王小明", "email": "", "password": ""}
        payload.update(data)
        return self.client.post(reverse("manage:user_add"), payload, follow=True)

    def test_admin_creates_student_with_generated_password(self):
        response = self.create()
        message = last_message(response)
        password = re.search(r"初始密碼：(\S+?)（", message).group(1)
        user = User.objects.get(username="s001")
        self.assertEqual(get_role(user), ROLE_STUDENT)
        self.assertFalse(user.is_staff)
        self.assertNotEqual(user.password, password)  # stored as a hash
        self.client.logout()
        login = self.client.post(reverse("accounts:login"), {"username": "s001", "password": password})
        self.assertRedirects(login, reverse("courses:dashboard"))

    def test_admin_creates_teacher_and_admin(self):
        self.create(username="t001", role=ROLE_TEACHER, password="Teacher-Pass-2026")
        teacher = User.objects.get(username="t001")
        self.assertTrue(teacher.groups.filter(name=TEACHER_GROUP).exists())
        self.assertTrue(teacher.check_password("Teacher-Pass-2026"))
        self.assertFalse(teacher.is_staff)
        self.create(username="a001", role=ROLE_ADMIN)
        self.assertTrue(User.objects.get(username="a001").is_staff)

    def test_duplicate_username_and_weak_password_rejected(self):
        self.create()
        response = self.create(first_name="另一人")
        self.assertContains(response, "此帳號已存在")
        response = self.create(username="s002", password="123")
        self.assertFalse(User.objects.filter(username="s002").exists())


class StudentAndTeacherRestrictionTests(TestCase):
    def setUp(self):
        self.student = make_user("student_a")
        self.teacher = make_user("teacher_lin", ROLE_TEACHER)
        self.other = make_user("student_b")

    def test_cannot_open_account_pages_or_django_admin(self):
        for user in (self.student, self.teacher):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("manage:users")).status_code, 403)
            self.assertEqual(self.client.get(reverse("manage:user_add")).status_code, 403)
            self.assertRedirects(self.client.get("/admin/"), "/admin/login/?next=/admin/")

    def test_cannot_create_accounts_change_roles_or_reset_passwords(self):
        for user in (self.student, self.teacher):
            self.client.force_login(user)
            create = self.client.post(reverse("manage:user_add"), {"role": "admin", "username": "x", "first_name": "x"})
            role = self.client.post(reverse("manage:user_role", args=[user.pk]), {"role": ROLE_ADMIN})
            reset = self.client.post(reverse("manage:user_password", args=[self.other.pk]))
            self.assertEqual([create.status_code, role.status_code, reset.status_code], [403, 403, 403])
        self.assertFalse(User.objects.filter(username="x").exists())
        self.assertEqual(get_role(User.objects.get(pk=self.student.pk)), ROLE_STUDENT)
        self.other.refresh_from_db()
        self.assertTrue(self.other.check_password(PASSWORD))

    def test_profile_edit_cannot_change_role(self):
        self.client.force_login(self.student)
        self.client.post(
            reverse("accounts:profile"), {"first_name": "新名字", "email": "a@example.com", "is_staff": "on", "role": "admin"}
        )
        self.student.refresh_from_db()
        self.assertEqual(self.student.first_name, "新名字")
        self.assertFalse(self.student.is_staff)
        self.assertEqual(get_role(self.student), ROLE_STUDENT)


class AdministratorTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin_demo", ROLE_ADMIN)
        self.student = make_user("student_a")
        self.teacher = make_user("teacher_lin", ROLE_TEACHER)
        self.client.force_login(self.admin)

    def test_users_page_with_role_tabs(self):
        response = self.client.get(reverse("manage:users"), {"role": ROLE_TEACHER})
        self.assertContains(response, "teacher_lin")
        self.assertNotContains(response, "student_a")
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_change_role(self):
        url = reverse("manage:user_role", args=[self.student.pk])
        self.client.post(url, {"role": ROLE_TEACHER})
        self.assertEqual(get_role(User.objects.get(pk=self.student.pk)), ROLE_TEACHER)
        self.client.post(url, {"role": ROLE_ADMIN})
        promoted = User.objects.get(pk=self.student.pk)
        self.assertTrue(promoted.is_staff and promoted.groups.filter(name=ADMIN_GROUP).exists())
        self.assertFalse(promoted.is_superuser)

    def test_teacher_with_courses_cannot_be_demoted(self):
        Course.objects.create(name="C", weekday=0, start_time=time(9), end_time=time(11), teacher=self.teacher)
        response = self.client.post(reverse("manage:user_role", args=[self.teacher.pk]), {"role": ROLE_STUDENT}, follow=True)
        self.assertContains(response, "請先更換授課教師")
        self.assertEqual(get_role(User.objects.get(pk=self.teacher.pk)), ROLE_TEACHER)

    def test_student_with_enrollments_cannot_change_role(self):
        course = Course.objects.create(name="C", weekday=0, start_time=time(9), end_time=time(11))
        Enrollment.objects.create(student=self.student, course=course)
        self.client.post(reverse("manage:user_role", args=[self.student.pk]), {"role": ROLE_TEACHER})
        self.assertEqual(get_role(User.objects.get(pk=self.student.pk)), ROLE_STUDENT)

    def test_reset_password(self):
        response = self.client.post(reverse("manage:user_password", args=[self.student.pk]), follow=True)
        password = re.search(r"新密碼：(\S+?)（", last_message(response)).group(1)
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password(password))

    def test_cannot_change_self_or_superuser(self):
        root = User.objects.create_superuser("root", password=PASSWORD)
        self.client.post(reverse("manage:user_role", args=[self.admin.pk]), {"role": ROLE_STUDENT})
        self.client.post(reverse("manage:user_role", args=[root.pk]), {"role": ROLE_STUDENT})
        self.client.post(reverse("manage:user_password", args=[root.pk]))
        self.assertTrue(User.objects.get(pk=self.admin.pk).is_staff)
        root.refresh_from_db()
        self.assertTrue(root.is_staff and root.check_password(PASSWORD))

    def test_role_change_requires_post(self):
        self.assertEqual(self.client.get(reverse("manage:user_role", args=[self.student.pk])).status_code, 405)

    def test_cannot_take_over_superuser_in_django_admin(self):
        root = User.objects.create_superuser("root", password=PASSWORD)
        response = self.client.post(
            f"/admin/auth/user/{root.pk}/password/", {"password1": "Another-Passw0rd!", "password2": "Another-Passw0rd!"}
        )
        self.assertEqual(response.status_code, 403)

    def test_cannot_grant_superuser_in_django_admin(self):
        response = self.client.get(f"/admin/auth/user/{self.student.pk}/change/")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'name="is_superuser"')


class DemoUsersCommandTests(TestCase):
    def test_creates_roles_and_is_idempotent(self):
        call_command("create_demo_users", password=PASSWORD, stdout=StringIO())
        call_command("create_demo_users", password=PASSWORD, stdout=StringIO())
        self.assertEqual(User.objects.count(), 7)
        self.assertTrue(User.objects.get(username="superadmin").is_superuser)
        self.assertEqual(get_role(User.objects.get(username="admin_demo")), ROLE_ADMIN)
        self.assertEqual(get_role(User.objects.get(username="teacher_lin")), ROLE_TEACHER)
        self.assertEqual(get_role(User.objects.get(username="student_b")), ROLE_STUDENT)
        self.assertFalse(User.objects.get(username="admin_demo").is_superuser)
