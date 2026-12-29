"""create e-notes and bonafide requests

Revision ID: 0009
Revises: 0008
"""
import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def created_at() -> sa.Column:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def upgrade() -> None:
    op.create_table(
        "notes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "assignment_id",
            sa.Integer(),
            sa.ForeignKey("subject_assignments.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        created_at(),
    )
    op.create_index("ix_notes_assignment_id", "notes", ["assignment_id"])
    op.create_table(
        "bonafide_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "student_id",
            sa.Integer(),
            sa.ForeignKey("students.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("purpose", sa.String(120), nullable=False),
        sa.Column("status", sa.String(20), server_default="pending", nullable=False),
        created_at(),
        sa.Column(
            "approved_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reject_reason", sa.String(200), nullable=True),
        sa.Column("statement", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'issued', 'rejected')", name="bonafide_status"
        ),
        sa.CheckConstraint(
            "(status = 'rejected') = (reject_reason IS NOT NULL)", name="bonafide_reject_reason"
        ),
        sa.CheckConstraint(
            "(status = 'issued') = (statement IS NOT NULL)", name="bonafide_statement"
        ),
        sa.CheckConstraint(
            "(status IN ('issued', 'rejected')) = (closed_at IS NOT NULL)",
            name="bonafide_closed_at",
        ),
    )
    op.create_index("ix_bonafide_requests_student_id", "bonafide_requests", ["student_id"])
    op.create_index("ix_bonafide_requests_approved_by_id", "bonafide_requests", ["approved_by_id"])
    op.create_index(
        "uq_bonafide_requests_open",
        "bonafide_requests",
        ["student_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('pending', 'approved')"),
    )


def downgrade() -> None:
    op.drop_table("bonafide_requests")
    op.drop_table("notes")
