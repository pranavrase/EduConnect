"""create notices, add token_version to users

Revision ID: 0007
Revises: 0006
"""
import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def optional_reference(column: str, target: str, ondelete: str) -> sa.Column:
    return sa.Column(
        column, sa.Integer(), sa.ForeignKey(target, ondelete=ondelete), nullable=True
    )


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("token_version", sa.Integer(), server_default="1", nullable=False)
    )
    op.create_table(
        "notices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        optional_reference("department_id", "departments.id", "CASCADE"),
        optional_reference("assignment_id", "subject_assignments.id", "CASCADE"),
        optional_reference("author_id", "users.id", "SET NULL"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "department_id IS NULL OR assignment_id IS NULL", name="notice_one_audience"
        ),
    )
    for column in ("department_id", "assignment_id", "author_id"):
        op.create_index(f"ix_notices_{column}", "notices", [column])


def downgrade() -> None:
    op.drop_table("notices")
    op.drop_column("users", "token_version")
