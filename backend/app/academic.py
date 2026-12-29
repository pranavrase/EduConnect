"""The academic year."""

from datetime import date, timedelta

FIRST_MONTH = 7  # July


def current_academic_year() -> str:
    today = date.today()
    start = today.year if today.month >= FIRST_MONTH else today.year - 1
    return f"{start}-{(start + 1) % 100:02}"


def year_dates(academic_year: str) -> tuple[date, date]:
    """The first and last day of an academic year such as 2026-27"""
    start = int(academic_year[:4])
    return date(start, FIRST_MONTH, 1), date(start + 1, FIRST_MONTH, 1) - timedelta(days=1)
