"""create marks and add results_published to subject assignments

Revision ID: 0005
Revises: 0004
"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "subject_assignments",
        sa.Column("results_published", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_table(
        "marks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "enrollment_id",
            sa.Integer(),
            sa.ForeignKey("enrollments.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("component", sa.String(20), nullable=False),
        sa.Column("score", sa.Numeric(4, 1), nullable=True),
        sa.UniqueConstraint("enrollment_id", "component"),
        sa.CheckConstraint(
            "component IN ('assignment', 'unit_test_1', 'unit_test_2', 'end_sem')",
            name="mark_component",
        ),
        sa.CheckConstraint("score BETWEEN 0 AND 100", name="mark_score_range"),
    )


def downgrade() -> None:
    op.drop_table("marks")
    op.drop_column("subject_assignments", "results_published")
