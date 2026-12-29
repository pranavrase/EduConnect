"""add minors and the marks schemes of semester 8

Revision ID: 0015
Revises: 0014
"""
import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

OLD_SCHEMES = (
    "scheme IN ('standard', 'theory_100', 'theory_50', 'practical_50',"
    " 'continuous_50', 'project_200'"
)


def upgrade() -> None:
    op.add_column("subjects", sa.Column("minor", sa.String(80), nullable=True))
    op.drop_constraint("marks_scheme", "subjects", type_="check")
    op.create_check_constraint(
        "marks_scheme", "subjects", OLD_SCHEMES + ", 'theory_continuous_50', 'internship_300')"
    )
    # The internship has 300 marks.
    op.drop_constraint("mark_score_range", "marks", type_="check")
    op.create_check_constraint("mark_score_range", "marks", "score BETWEEN 0 AND 300")


def downgrade() -> None:
    # Stops with an error if the new schemes or marks above 100 are in use.
    op.drop_constraint("mark_score_range", "marks", type_="check")
    op.create_check_constraint("mark_score_range", "marks", "score BETWEEN 0 AND 100")
    op.drop_constraint("marks_scheme", "subjects", type_="check")
    op.create_check_constraint("marks_scheme", "subjects", OLD_SCHEMES + ")")
    op.drop_column("subjects", "minor")
