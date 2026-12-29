"""remember when a user last asked for a password reset email

Revision ID: 0016
Revises: 0015
"""
import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("reset_requested_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("users", "reset_requested_at")
