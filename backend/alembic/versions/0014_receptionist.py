"""add the receptionist role and who closed a bonafide application

Revision ID: 0014
Revises: 0013
"""
import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("user_role", "users", type_="check")
    op.create_check_constraint(
        "user_role", "users", "role IN ('admin', 'hod', 'faculty', 'student', 'receptionist')"
    )
    op.add_column(
        "bonafide_requests",
        sa.Column("closed_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
    )
    op.create_index("ix_bonafide_requests_closed_by_id", "bonafide_requests", ["closed_by_id"])


def downgrade() -> None:
    # Stops with an error if there are receptionists, rather than deleting them.
    op.drop_constraint("user_role", "users", type_="check")
    op.create_check_constraint(
        "user_role", "users", "role IN ('admin', 'hod', 'faculty', 'student')"
    )
    op.drop_index("ix_bonafide_requests_closed_by_id", "bonafide_requests")
    op.drop_column("bonafide_requests", "closed_by_id")
