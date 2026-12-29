"""The text and the PDF of a bonafide or attendance certificate."""

from fpdf import FPDF

from app.academic import current_academic_year
from app.attendance import attendance_stats
from app.config import settings
from app.models import BonafideRequest, CertificateKind
from app.pdf import printable
from app.schemas import MySubjectAttendance

# Room for the list of subjects on an attendance certificate, in mm
SUBJECTS_HEIGHT = 66


def write_statement(request: BonafideRequest) -> str:
    """What the certificate says. Saved when it is issued, so that a later
    change, such as moving to the next semester, does not alter it."""
    student = request.student
    return (
        f"This is to certify that {student.user.full_name}, roll number "
        f"{student.roll_number}, is a bonafide student of this college, studying in "
        f"semester {student.semester_number}, section {student.section} of "
        f"{student.course.name} ({student.course.code}) in the academic year "
        f"{current_academic_year()}."
    )


def write_attendance_statement(
    request: BonafideRequest, subjects: list[MySubjectAttendance]
) -> str:
    """The first line is the total, then comes one line for each subject."""
    student = request.student
    attended = sum(row.stats.attended for row in subjects)
    held = sum(row.stats.held for row in subjects)
    total = attendance_stats(attended, held, settings.attendance_minimum)
    lines = [
        f"This is to certify that {student.user.full_name}, roll number "
        f"{student.roll_number}, studying in semester {student.semester_number}, section "
        f"{student.section} of {student.course.name} ({student.course.code}), has attended "
        f"{attended} of {held} classes, which is {total.percentage}%, in the academic year "
        f"{current_academic_year()}. Classes missed on approved leave are not counted."
    ]
    lines += [
        f"{row.assignment.subject.name}: {row.stats.attended} of {row.stats.held}, "
        f"{row.stats.percentage}%"
        for row in subjects
    ]
    return "\n".join(lines)


def build_certificate(request: BonafideRequest) -> bytes:
    title = (
        "Attendance certificate"
        if request.kind == CertificateKind.ATTENDANCE
        else "Bonafide certificate"
    )
    statement, *subjects = request.statement.split("\n")
    pdf = FPDF(format="A4")
    pdf.set_title(f"{title} {request.number}")
    pdf.set_margin(25)
    pdf.set_auto_page_break(False)
    pdf.add_page()
    pdf.rect(12, 12, pdf.w - 24, pdf.h - 24)

    pdf.set_y(30)
    pdf.set_font("Helvetica", "B", 20)
    pdf.multi_cell(
        0, 10, printable(settings.college_name), align="C", new_x="LMARGIN", new_y="NEXT"
    )
    pdf.ln(4)
    pdf.line(25, pdf.get_y(), pdf.w - 25, pdf.get_y())
    pdf.ln(6)
    pdf.set_font("Helvetica", size=11)
    pdf.cell(80, 7, f"Certificate number: {request.number}")
    pdf.cell(0, 7, f"Date: {request.closed_at.astimezone():%d %b %Y}", align="R",
             new_x="LMARGIN", new_y="NEXT")

    pdf.ln(18)
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, title.upper(), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(12)
    pdf.set_font("Helvetica", size=12)
    pdf.multi_cell(0, 8, printable(statement), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)
    if subjects:
        pdf.set_font("Helvetica", size=10)
        for line in subjects:
            height = min(6, SUBJECTS_HEIGHT / len(subjects))
            pdf.multi_cell(0, height, printable(line), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(5)
        pdf.set_font("Helvetica", size=12)
    purpose = (
        f"This certificate is issued at the student's request for this purpose: {request.purpose}."
    )
    pdf.multi_cell(0, 8, printable(purpose), new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(-65)
    pdf.set_font("Helvetica", size=11)
    pdf.cell(80, 6, "College seal")
    pdf.cell(0, 6, "Authorised signatory", align="R")
    return bytes(pdf.output())
