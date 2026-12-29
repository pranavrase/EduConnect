"""create teacher feedback and the academic calendar

Revision ID: 0012
Revises: 0011
"""
import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

QUESTIONS = ("clarity", "preparation", "pace", "support", "fairness")


def link(name: str, target: str, **options) -> sa.Column:
    return sa.Column(
        name, sa.Integer(), sa.ForeignKey(target, ondelete="RESTRICT"), nullable=False, **options
    )


def upgrade() -> None:
    op.create_table(
        "feedback_rounds",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("academic_year", sa.String(7), nullable=False),
        sa.Column("odd_semesters", sa.Boolean(), nullable=False),
        sa.Column("opens_on", sa.Date(), nullable=False),
        sa.Column("closes_on", sa.Date(), nullable=False),
        sa.UniqueConstraint("academic_year", "odd_semesters"),
        sa.CheckConstraint("closes_on >= opens_on", name="feedback_round_dates"),
    )
    op.create_table(
        "feedback_receipts",
        link("round_id", "feedback_rounds.id", primary_key=True, autoincrement=False),
        link("enrollment_id", "enrollments.id", primary_key=True, autoincrement=False),
    )
    op.create_index("ix_feedback_receipts_enrollment_id", "feedback_receipts", ["enrollment_id"])
    op.create_table(
        "feedback_responses",
        sa.Column("id", sa.Uuid(), primary_key=True),
        link("round_id", "feedback_rounds.id"),
        link("assignment_id", "subject_assignments.id"),
        *(sa.Column(name, sa.SmallInteger(), nullable=False) for name in QUESTIONS),
        sa.Column("comment", sa.String(1000), nullable=True),
        *(
            sa.CheckConstraint(f"{name} BETWEEN 1 AND 5", name=f"feedback_{name}_range")
            for name in QUESTIONS
        ),
    )
    op.create_index(
        "ix_feedback_responses_assignment_id", "feedback_responses", ["assignment_id"]
    )
    op.create_table(
        "calendar_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "holiday", "exam", "event",
                name="event_kind", native_enum=False, create_constraint=True, length=20,
            ),
            nullable=False,
        ),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=False),
        sa.CheckConstraint("ends_on >= starts_on", name="calendar_event_dates"),
    )
    op.create_index("ix_calendar_events_ends_on", "calendar_events", ["ends_on"])


def downgrade() -> None:
    op.drop_table("calendar_events")
    op.drop_table("feedback_responses")
    op.drop_table("feedback_receipts")
    op.drop_table("feedback_rounds")
