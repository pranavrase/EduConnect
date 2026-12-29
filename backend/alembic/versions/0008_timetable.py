"""create timetable slots

Revision ID: 0008
Revises: 0007
"""
import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "timetable_slots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "assignment_id",
            sa.Integer(),
            sa.ForeignKey("subject_assignments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("period", sa.Integer(), nullable=False),
        sa.Column("room", sa.String(20), nullable=True),
        sa.UniqueConstraint("assignment_id", "weekday", "period"),
        sa.CheckConstraint("weekday BETWEEN 1 AND 6", name="slot_weekday_range"),
        sa.CheckConstraint("period BETWEEN 1 AND 10", name="slot_period_range"),
    )


def downgrade() -> None:
    op.drop_table("timetable_slots")
