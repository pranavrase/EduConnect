"""The PDF hall ticket of one student for one exam."""

from fpdf import FPDF

from app.config import settings
from app.models import ExamForm
from app.pdf import printable

INSTRUCTIONS = [
    "Bring this hall ticket and your college ID card to every paper.",
    "Reach the exam hall 30 minutes before the paper starts.",
    "Mobile phones and smart watches are not allowed in the exam hall.",
]


def build_hall_ticket(form: ExamForm) -> bytes:
    exam, student = form.exam, form.student
    pdf = FPDF(format="A4")
    pdf.set_title(f"Hall ticket {form.number}")
    pdf.set_margin(15)
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 17)
    pdf.multi_cell(
        0, 9, printable(settings.college_name), align="C", new_x="LMARGIN", new_y="NEXT"
    )
    pdf.set_font("Helvetica", "B", 12)
    title = f"Hall ticket: {exam.name}, {exam.academic_year}"
    pdf.multi_cell(0, 7, printable(title), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.line(15, pdf.get_y(), pdf.w - 15, pdf.get_y())
    pdf.ln(5)

    top = pdf.get_y()
    pdf.rect(pdf.w - 50, top, 35, 42)
    pdf.set_font("Helvetica", size=9)
    pdf.set_xy(pdf.w - 50, top + 18)
    pdf.cell(35, 6, "Photo", align="C")
    pdf.set_xy(15, top)
    for label, value in (
        ("Hall ticket number", form.number),
        ("Student", student.user.full_name),
        ("Roll number", student.roll_number),
        ("Course", f"{student.course.name} ({student.course.code})"),
        ("Semester", f"{student.semester_number}, section {student.section}"),
    ):
        pdf.set_font("Helvetica", size=10)
        pdf.cell(38, 7, label)
        pdf.set_font("Helvetica", "B", 10)
        pdf.multi_cell(97, 7, printable(value), new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(max(pdf.get_y(), top + 42) + 6)

    pdf.set_font("Helvetica", size=10)
    papers = sorted(form.papers, key=lambda p: (p.paper.date, p.paper.starts_at))
    with pdf.table(
        col_widths=(28, 32, 25, 60, 35), text_align="LEFT", line_height=6, padding=1
    ) as table:
        table.row(["Date", "Time", "Code", "Subject", "Invigilator"])
        for item in papers:
            paper = item.paper
            name = paper.subject.name + (" (backlog)" if item.backlog else "")
            table.row([
                f"{paper.date:%d %b %Y}",
                f"{paper.starts_at:%H:%M} to {paper.ends_at:%H:%M}",
                printable(paper.subject.code),
                printable(name),
                "",
            ])

    pdf.ln(6)
    pdf.set_font("Helvetica", size=9)
    for number, text in enumerate(INSTRUCTIONS, start=1):
        pdf.cell(0, 5.5, f"{number}. {text}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(22)
    pdf.set_font("Helvetica", size=10)
    pdf.cell(90, 6, "Student's signature")
    pdf.cell(0, 6, "Controller of examinations", align="R")
    return bytes(pdf.output())
