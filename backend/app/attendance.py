"""Attendance calculations. Whole numbers only, so there are no rounding surprises."""

from app.schemas import AttendanceStats


def attendance_stats(attended: int, held: int, minimum: int) -> AttendanceStats:
    is_low = 100 * attended < minimum * held
    # Smallest n for which (attended + n) / (held + n) reaches the minimum.
    # -(-a // b) divides and rounds up.
    needed = -(-(minimum * held - 100 * attended) // (100 - minimum)) if is_low else 0
    return AttendanceStats(
        attended=attended,
        held=held,
        # Rounded down to one decimal, so 74.96% never shows as 75%.
        percentage=(1000 * attended // held) / 10 if held else None,
        is_low=is_low,
        classes_needed=needed,
    )
