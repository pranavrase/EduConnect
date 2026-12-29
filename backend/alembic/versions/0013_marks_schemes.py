"""add marks schemes and official results

Revision ID: 0013
Revises: 0012
"""
import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

OLD_PARTS = "component IN ('assignment', 'unit_test_1', 'unit_test_2', 'end_sem')"
NEW_PARTS = "component IN ('assignment', 'unit_test_1', 'unit_test_2', 'end_sem', 'continuous')"


def upgrade() -> None:
    op.add_column(
        "subjects",
        sa.Column("scheme", sa.String(20), server_default="standard", nullable=False),
    )
    op.create_check_constraint(
        "marks_scheme",
        "subjects",
        "scheme IN ('standard', 'theory_100', 'theory_50', 'practical_50',"
        " 'continuous_50', 'project_200')",
    )
    op.drop_constraint("mark_component", "marks", type_="check")
    op.create_check_constraint("mark_component", "marks", NEW_PARTS)
    op.create_table(
        "official_results",
        sa.Column(
            "enrollment_id",
            sa.Integer(),
            sa.ForeignKey("enrollments.id", ondelete="RESTRICT"),
            primary_key=True,
            autoincrement=False,
        ),
        sa.Column("total", sa.Numeric(4, 1), nullable=False),
        sa.Column("grade", sa.String(3), nullable=False),
        sa.CheckConstraint("total >= 0", name="official_total_not_negative"),
    )


def downgrade() -> None:
    op.drop_table("official_results")
    # Stops with an error if marks of the new kind exist, rather than deleting them.
    op.drop_constraint("mark_component", "marks", type_="check")
    op.create_check_constraint("mark_component", "marks", OLD_PARTS)
    op.drop_constraint("marks_scheme", "subjects", type_="check")
    op.drop_column("subjects", "scheme")
