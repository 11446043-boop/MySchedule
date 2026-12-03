"""Plain Python helpers that turn a list of Course objects into what the
dashboard needs: statistics, the weekly timetable grid, and upcoming classes.

Keeping this logic out of the view makes the view short and easy to test.
"""

from datetime import timedelta

from .models import Weekday

WEEKDAY_LABELS = dict(Weekday.choices)  # {0: "星期一", ...}
WEEKDAY_SHORT = {0: "週一", 1: "週二", 2: "週三", 3: "週四", 4: "週五", 5: "週六", 6: "週日"}

HOUR_HEIGHT = 64  # pixels used for one hour in the timetable grid
DEFAULT_FIRST_HOUR = 8
DEFAULT_LAST_HOUR = 18


def format_date_zh(day):
    """2026-11-05 -> '2026年11月5日 星期四'."""
    return f"{day.year}年{day.month}月{day.day}日 {WEEKDAY_LABELS[day.weekday()]}"


def format_hours(minutes):
    """150 -> '2.5', 120 -> '2'."""
    hours = minutes / 60
    return f"{hours:.1f}".rstrip("0").rstrip(".")


def build_stats(courses, now):
    """Numbers for the KPI tiles, calculated from the user's real records."""
    total_minutes = sum(course.duration_minutes for course in courses)
    today_courses = [course for course in courses if course.weekday == now.weekday()]
    return {
        "total": len(courses),
        "weekly_hours": format_hours(total_minutes),
        "today": len(today_courses),
    }


def _minutes(t):
    return t.hour * 60 + t.minute


def build_timetable(courses, now):
    """Data for the weekly grid.

    Monday–Friday are always shown. Saturday and Sunday are added only when
    the user actually has a weekend course, so weekend classes never disappear.
    Each course gets a `top` and `height` (in pixels) based on its time.
    """
    first_hour = DEFAULT_FIRST_HOUR
    last_hour = DEFAULT_LAST_HOUR
    for course in courses:
        first_hour = min(first_hour, course.start_time.hour)
        end_hour = course.end_time.hour + (1 if course.end_time.minute else 0)
        last_hour = max(last_hour, end_hour)
    last_hour = min(last_hour, 24)

    has_weekend = any(course.weekday >= Weekday.SATURDAY for course in courses)
    days = range(7) if has_weekend else range(5)

    columns = []
    for day in days:
        items = []
        for course in courses:
            if course.weekday != day:
                continue
            top = (_minutes(course.start_time) - first_hour * 60) * HOUR_HEIGHT / 60
            height = course.duration_minutes * HOUR_HEIGHT / 60
            items.append(
                {
                    "course": course,
                    "top": round(top),
                    "height": max(round(height), 30),
                    "compact": course.duration_minutes < 60,
                }
            )
        columns.append(
            {
                "weekday": day,
                "label": WEEKDAY_LABELS[day],
                "short": WEEKDAY_SHORT[day],
                "is_today": day == now.weekday(),
                "items": items,
            }
        )

    hours = [
        {"label": f"{hour:02d}:00", "top": (hour - first_hour) * HOUR_HEIGHT}
        for hour in range(first_hour, last_hour)
    ]
    return {
        "columns": columns,
        "hours": hours,
        "height": (last_hour - first_hour) * HOUR_HEIGHT,
        "hour_height": HOUR_HEIGHT,
        "has_weekend": has_weekend,
    }


def get_upcoming(courses, now, limit=5):
    """The next classes from *now* (Taiwan time), soonest first.

    A class that already ended today is counted for next week instead,
    so past classes are never shown as "upcoming".
    """
    today = now.weekday()
    current_time = now.time()
    upcoming = []
    for course in courses:
        days_ahead = (course.weekday - today) % 7
        in_progress = False
        if days_ahead == 0:
            if course.end_time <= current_time:
                days_ahead = 7  # already finished today -> next week
            elif course.start_time <= current_time:
                in_progress = True

        if in_progress:
            label = "進行中"
        elif days_ahead == 0:
            label = "今天"
        elif days_ahead == 1:
            label = "明天"
        elif days_ahead == 7:
            label = "下週" + WEEKDAY_SHORT[course.weekday][1]
        else:
            label = WEEKDAY_LABELS[course.weekday]

        date = now.date() + timedelta(days=days_ahead)
        upcoming.append(
            {
                "course": course,
                "label": label,
                "in_progress": in_progress,
                "is_today": days_ahead == 0,
                "date": f"{date.month}/{date.day}",
                "sort_key": (days_ahead, course.start_time),
            }
        )
    upcoming.sort(key=lambda item: item["sort_key"])
    return upcoming[:limit]
