"""Project-wide views."""

from django.shortcuts import render


def csrf_failure(request, reason=""):
    """Shown when a form is submitted without a valid CSRF token.

    Django's default page is in English, so we render our own Chinese page.
    """
    return render(request, "403_csrf.html", status=403)
