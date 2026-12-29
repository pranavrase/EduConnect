"""create homework and submissions

Revision ID: 0011
Revises: 0010
"""
import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def link(name: str, target: str) -> sa.Column:
    return sa.Column(name, sa.Integer(), sa.ForeignKey(target, ondelete="RESTRICT"), nullable=False)


def upgrade() -> None:
    op.create_table(
        "homework",
        sa.Column("id", sa.Integer(), primary_key=True),
        link("assignment_id", "subject_assignments.id"),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("due_on", sa.Date(), nullable=False),
        sa.Column("allow_late", sa.Boolean(), nullable=False),
        sa.Column("max_marks", sa.Integer(), nullable=False),
        sa.CheckConstraint("max_marks BETWEEN 1 AND 100", name="homework_max_marks"),
    )
    op.create_index("ix_homework_assignment_id", "homework", ["assignment_id"])
    op.create_table(
        "submissions",
        sa.Column("id", sa.Integer(), primary_key=True),
        link("homework_id", "homework.id"),
        link("enrollment_id", "enrollments.id"),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("score", sa.Numeric(4, 1), nullable=True),
        sa.Column("feedback", sa.String(1000), nullable=True),
        sa.UniqueConstraint("homework_id", "enrollment_id"),
        sa.CheckConstraint("score BETWEEN 0 AND 100", name="submission_score_range"),
        sa.CheckConstraint(
            "feedback IS NULL OR score IS NOT NULL", name="submission_feedback_with_score"
        ),
    )
    op.create_index("ix_submissions_enrollment_id", "submissions", ["enrollment_id"])


def downgrade() -> None:
    op.drop_table("submissions")
    op.drop_table("homework")
