"""create class sessions and attendance records

Revision ID: 0004
Revises: 0003
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "class_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "assignment_id",
            sa.Integer(),
            sa.ForeignKey("subject_assignments.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("period", sa.Integer(), nullable=False),
        sa.UniqueConstraint("assignment_id", "date", "period"),
        sa.CheckConstraint("period BETWEEN 1 AND 10", name="session_period_range"),
    )
    op.create_table(
        "attendance_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "session_id",
            sa.Integer(),
            sa.ForeignKey("class_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "enrollment_id",
            sa.Integer(),
            sa.ForeignKey("enrollments.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("present", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("session_id", "enrollment_id"),
    )
    op.create_index("ix_attendance_records_enrollment_id", "attendance_records", ["enrollment_id"])


def downgrade() -> None:
    op.drop_table("attendance_records")
    op.drop_table("class_sessions")
