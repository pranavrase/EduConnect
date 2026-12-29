"""The PDF receipt for one payment."""

from datetime import date
from decimal import Decimal

from fpdf import FPDF

from app.config import settings
from app.models import Payment
from app.pdf import printable


def rupees(amount: Decimal) -> str:
    """Format with Indian digit grouping: 1234567.5 -> Rs. 12,34,567.50"""
    whole, paise = f"{amount:.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return f"Rs. {','.join([*groups, tail])}.{paise}"


def build_receipt(payment: Payment, balance: Decimal) -> bytes:
    """`balance` is what the student still owes on this fee today."""
    student_fee = payment.student_fee
    student, fee = student_fee.student, student_fee.fee_structure
    course = fee.semester.course

    pdf = FPDF(format="A5", orientation="landscape")
    pdf.set_title(f"Fee receipt {payment.receipt_number}")
    pdf.set_margin(14)
    pdf.set_auto_page_break(False)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 9, printable(settings.college_name), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=11)
    pdf.cell(0, 6, "Fee receipt", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.line(14, pdf.get_y(), pdf.w - 14, pdf.get_y())
    pdf.ln(3)

    rows = [
        ("Receipt number", payment.receipt_number),
        ("Payment date", f"{payment.paid_on:%d %b %Y}"),
        ("Student", f"{student.user.full_name} ({student.roll_number})"),
        ("Course", f"{course.name} ({course.code})"),
        ("Fee for", f"Semester {fee.semester.number}, {fee.academic_year}"),
        ("Paid by", payment.method.value.replace("_", " ").title().replace("Upi", "UPI")),
    ]
    if payment.reference:
        rows.append(("Reference", payment.reference))
    for label, value in rows:
        pdf.set_font("Helvetica", size=10)
        pdf.cell(42, 6.5, label)
        pdf.set_font("Helvetica", "B", 10)
        # Long names wrap onto a second line instead of running off the page.
        pdf.multi_cell(0, 6.5, printable(value), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(42, 11, "  Amount paid", border="TBL")
    pdf.cell(0, 11, f"{rupees(payment.amount)}  ", border="TBR", align="R",
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    pdf.cell(0, 8, f"Balance on {date.today():%d %b %Y}: {rupees(balance)}", align="R",
             new_x="LMARGIN", new_y="NEXT")
    if payment.reversed_at:
        pdf.set_text_color(180, 0, 0)
        pdf.set_font("Helvetica", "B", 11)
        reason = f"REVERSED. This receipt is not valid. Reason: {payment.reverse_reason}"
        pdf.multi_cell(0, 6, printable(reason), new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)

    pdf.set_y(-14)
    pdf.set_font("Helvetica", size=8)
    pdf.cell(0, 5, "Computer-generated receipt. No signature is needed.", align="C")
    return bytes(pdf.output())
