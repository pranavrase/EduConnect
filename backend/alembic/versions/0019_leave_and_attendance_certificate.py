"""add leave applications, and attendance certificates next to bonafide ones

Revision ID: 0019
Revises: 0018
"""
import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None

OPEN = sa.text("status IN ('pending', 'approved')")


def upgrade() -> None:
    op.create_table(
        "leave_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "student_id",
            sa.Integer(),
            sa.ForeignKey("students.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("ends_on", sa.Date(), nullable=False),
        sa.Column("reason", sa.String(200), nullable=False),
        sa.Column("size", sa.Integer()),
        sa.Column("content", sa.LargeBinary()),
        sa.Column(
            "status",
            sa.Enum(
                "pending",
                "approved",
                "rejected",
                name="leave_status",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("reject_reason", sa.String(200)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("decided_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.CheckConstraint("ends_on >= starts_on", name="leave_dates"),
        sa.CheckConstraint("(size IS NULL) = (content IS NULL)", name="leave_file"),
        sa.CheckConstraint(
            "(status = 'rejected') = (reject_reason IS NOT NULL)", name="leave_reject_reason"
        ),
        sa.CheckConstraint(
            "(status = 'pending') = (decided_at IS NULL)", name="leave_decided_at"
        ),
    )
    op.create_index("ix_leave_requests_student_id", "leave_requests", ["student_id"])
    op.create_index("ix_leave_requests_decided_by_id", "leave_requests", ["decided_by_id"])

    op.add_column(
        "bonafide_requests",
        sa.Column(
            "kind",
            sa.Enum(
                "bonafide",
                "attendance",
                name="certificate_kind",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            server_default="bonafide",
            nullable=False,
        ),
    )
    op.drop_index("uq_bonafide_requests_open", "bonafide_requests")
    op.create_index(
        "uq_bonafide_requests_open",
        "bonafide_requests",
        ["student_id", "kind"],
        unique=True,
        postgresql_where=OPEN,
    )


def downgrade() -> None:
    # Stops with an error if a student has an open application of both kinds.
    op.drop_index("uq_bonafide_requests_open", "bonafide_requests")
    op.create_index(
        "uq_bonafide_requests_open",
        "bonafide_requests",
        ["student_id"],
        unique=True,
        postgresql_where=OPEN,
    )
    op.drop_column("bonafide_requests", "kind")
    op.drop_table("leave_requests")
