"""Forms for courses, assignments and attendance."""

from django import forms
from django.utils import timezone

from .models import ClassSession, Course, Weekday


def time_widget(placeholder):
    """A plain text box for 24-hour times (e.g. 13:30).

    The browser's built-in type="time" picker shows 上午/下午 (12-hour) on
    Taiwanese systems, so we use text plus a <datalist> of suggestions instead.
    The server still validates the value as a real time.
    """
    return forms.TimeInput(
        format="%H:%M",
        attrs={
            "placeholder": placeholder,
            "list": "time-options",
            "inputmode": "numeric",
            "maxlength": "5",
            "autocomplete": "off",
        },
    )


# 07:00, 07:30, ... 22:00 — suggestions shown under the time fields.
TIME_SUGGESTIONS = [f"{h:02d}:{m:02d}" for h in range(7, 23) for m in (0, 30)][:-1]


def add_bootstrap_classes(form):
    """Give every widget Bootstrap's form-control / form-select CSS class."""
    for field in form.fields.values():
        widget = field.widget
        if isinstance(widget, forms.RadioSelect):
            continue
        if isinstance(widget, forms.CheckboxInput):
            widget.attrs["class"] = "form-check-input"
            continue
        css = "form-select" if isinstance(widget, forms.Select) else "form-control"
        widget.attrs["class"] = css


class CourseForm(forms.ModelForm):
    """ModelForm = a form generated from the Course model (administrators only)."""

    class Meta:
        model = Course
        fields = [
            "name",
            "teacher",
            "weekday",
            "start_time",
            "end_time",
            "classroom",
            "credits",
            "total_sessions",
            "color",
            "is_open",
            "notes",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "例如：企業個案分析"}),
            "start_time": time_widget("例如：09:00"),
            "end_time": time_widget("例如：11:00"),
            "classroom": forms.TextInput(attrs={"placeholder": "例如：A301"}),
            "credits": forms.NumberInput(attrs={"min": 1, "max": 6}),
            "total_sessions": forms.NumberInput(attrs={"min": 1, "max": 36}),
            "color": forms.RadioSelect,
            "notes": forms.Textarea(attrs={"rows": 3, "placeholder": "例如：評分方式、需攜帶的教材等"}),
        }
        error_messages = {
            "name": {"required": "請輸入課程名稱。", "max_length": "課程名稱最多 150 個字。"},
            "weekday": {"required": "請選擇上課星期。"},
            "start_time": {"required": "請輸入上課時間。", "invalid": "請輸入有效的時間，例如 09:00。"},
            "end_time": {"required": "請輸入下課時間。", "invalid": "請輸入有效的時間，例如 11:00。"},
            "credits": {
                "required": "請輸入學分數。",
                "min_value": "學分至少為 1。",
                "max_value": "學分最多為 6。",
                "invalid": "請輸入整數。",
            },
            "total_sessions": {
                "required": "請輸入總堂數。",
                "min_value": "總堂數至少為 1。",
                "max_value": "總堂數最多為 36。",
                "invalid": "請輸入整數。",
            },
        }

    def __init__(self, *args, **kwargs):
        from accounts.roles import teacher_users

        super().__init__(*args, **kwargs)
        self.fields["weekday"].choices = [("", "請選擇星期")] + list(Weekday.choices)
        teacher = self.fields["teacher"]
        teacher.queryset = teacher_users()
        teacher.empty_label = "尚未指派"
        teacher.label_from_instance = lambda u: f"{u.first_name or u.username}（{u.username}）"
        teacher.help_text = "同一位教師在同一時段只能授課一門課程。"
        self.time_suggestions = TIME_SUGGESTIONS
        add_bootstrap_classes(self)


class AssignForm(forms.Form):
    """Administrator assigns a course to a student as 必修 (required)."""

    student = forms.ModelChoiceField(
        queryset=None, label="學生", error_messages={"required": "請選擇學生。", "invalid_choice": "找不到這位學生。"}
    )
    course = forms.ModelChoiceField(
        queryset=Course.objects.all(),
        label="課程",
        error_messages={"required": "請選擇課程。", "invalid_choice": "找不到這門課程。"},
    )

    def __init__(self, *args, **kwargs):
        from accounts.roles import student_users

        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = student_users()


class SessionForm(forms.ModelForm):
    """Date and topic of one lesson (the attendance itself is posted per student)."""

    class Meta:
        model = ClassSession
        fields = ["date", "topic"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "topic": forms.TextInput(attrs={"placeholder": "例如：第三章 跨境物流（選填）"}),
        }
        error_messages = {"date": {"required": "請選擇上課日期。", "invalid": "請輸入有效的日期。"}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        add_bootstrap_classes(self)

    def clean_date(self):
        date = self.cleaned_data["date"]
        if date > timezone.localdate():
            raise forms.ValidationError("不能為未來的日期點名。")
        duplicate = ClassSession.objects.filter(course_id=self.instance.course_id, date=date)
        if duplicate.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("這一天已經點過名，請直接編輯該堂紀錄。")
        return date
