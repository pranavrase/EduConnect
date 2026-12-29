"""save the mobile number in the account, and use each number only once

Revision ID: 0018
Revises: 0017
"""
import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Empty for accounts from before this change. Empty values do not clash.
    op.add_column("users", sa.Column("mobile", sa.String(10)))
    op.create_unique_constraint("users_mobile_key", "users", ["mobile"])
    op.create_index(
        "uq_account_requests_pending_mobile",
        "account_requests",
        ["mobile"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_index("uq_account_requests_pending_mobile", "account_requests")
    op.drop_constraint("users_mobile_key", "users", type_="unique")
    op.drop_column("users", "mobile")
