"""create fee structures, student fees and payments

Revision ID: 0006
Revises: 0005
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def reference(column: str, target: str) -> sa.Column:
    return sa.Column(
        column, sa.Integer(), sa.ForeignKey(target, ondelete="RESTRICT"), nullable=False
    )


def upgrade() -> None:
    op.create_table(
        "fee_structures",
        sa.Column("id", sa.Integer(), primary_key=True),
        reference("semester_id", "semesters.id"),
        sa.Column("academic_year", sa.String(7), nullable=False),
        sa.Column("amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.UniqueConstraint("semester_id", "academic_year"),
        sa.CheckConstraint("amount > 0", name="fee_amount_positive"),
    )
    op.create_table(
        "student_fees",
        sa.Column("id", sa.Integer(), primary_key=True),
        reference("fee_structure_id", "fee_structures.id"),
        reference("student_id", "students.id"),
        sa.Column("concession", sa.Numeric(10, 2), server_default="0", nullable=False),
        sa.UniqueConstraint("fee_structure_id", "student_id"),
        sa.CheckConstraint("concession >= 0", name="concession_not_negative"),
    )
    op.create_index("ix_student_fees_student_id", "student_fees", ["student_id"])
    op.create_table(
        "payments",
        sa.Column("id", sa.Integer(), primary_key=True),
        reference("student_fee_id", "student_fees.id"),
        sa.Column("amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("method", sa.String(20), nullable=False),
        sa.Column("reference", sa.String(60), nullable=True),
        sa.Column("paid_on", sa.Date(), nullable=False),
        reference("recorded_by_id", "users.id"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("reversed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reverse_reason", sa.String(200), nullable=True),
        sa.CheckConstraint("amount > 0", name="payment_amount_positive"),
        sa.CheckConstraint(
            "method IN ('cash', 'upi', 'card', 'bank_transfer', 'cheque')", name="payment_method"
        ),
        sa.CheckConstraint(
            "(reversed_at IS NULL) = (reverse_reason IS NULL)", name="payment_reverse_reason"
        ),
    )
    op.create_index("ix_payments_student_fee_id", "payments", ["student_fee_id"])


def downgrade() -> None:
    op.drop_table("payments")
    op.drop_table("student_fees")
    op.drop_table("fee_structures")
