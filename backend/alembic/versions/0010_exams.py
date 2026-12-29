"""create exams, papers and exam forms

Revision ID: 0010
Revises: 0009
"""
import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def link(name: str, target: str, ondelete: str) -> sa.Column:
    return sa.Column(name, sa.Integer(), sa.ForeignKey(target, ondelete=ondelete), nullable=False)


def upgrade() -> None:
    op.create_table(
        "exams",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("academic_year", sa.String(7), nullable=False),
        sa.Column("opens_on", sa.Date(), nullable=False),
        sa.Column("closes_on", sa.Date(), nullable=False),
        sa.Column("released", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.UniqueConstraint("name", "academic_year"),
        sa.CheckConstraint("closes_on >= opens_on", name="exam_form_dates"),
    )
    op.create_table(
        "exam_papers",
        sa.Column("id", sa.Integer(), primary_key=True),
        link("exam_id", "exams.id", "CASCADE"),
        link("subject_id", "subjects.id", "RESTRICT"),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("starts_at", sa.Time(), nullable=False),
        sa.Column("ends_at", sa.Time(), nullable=False),
        sa.UniqueConstraint("exam_id", "subject_id"),
        sa.CheckConstraint("ends_at > starts_at", name="exam_paper_times"),
    )
    op.create_index("ix_exam_papers_subject_id", "exam_papers", ["subject_id"])
    op.create_table(
        "exam_forms",
        sa.Column("id", sa.Integer(), primary_key=True),
        link("exam_id", "exams.id", "RESTRICT"),
        link("student_id", "students.id", "RESTRICT"),
        sa.Column("status", sa.String(20), server_default="submitted", nullable=False),
        sa.Column("reject_reason", sa.String(200), nullable=True),
        sa.Column("exemption_reason", sa.String(200), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("exam_id", "student_id"),
        sa.CheckConstraint(
            "status IN ('submitted', 'approved', 'rejected')", name="exam_form_status"
        ),
        sa.CheckConstraint(
            "(status = 'rejected') = (reject_reason IS NOT NULL)", name="exam_form_reject_reason"
        ),
        sa.CheckConstraint(
            "exemption_reason IS NULL OR status = 'approved'", name="exam_form_exemption"
        ),
    )
    op.create_index("ix_exam_forms_student_id", "exam_forms", ["student_id"])
    op.create_table(
        "exam_form_papers",
        sa.Column("id", sa.Integer(), primary_key=True),
        link("form_id", "exam_forms.id", "CASCADE"),
        link("paper_id", "exam_papers.id", "RESTRICT"),
        sa.Column("backlog", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("form_id", "paper_id"),
    )
    op.create_index("ix_exam_form_papers_paper_id", "exam_form_papers", ["paper_id"])


def downgrade() -> None:
    op.drop_table("exam_form_papers")
    op.drop_table("exam_forms")
    op.drop_table("exam_papers")
    op.drop_table("exams")
