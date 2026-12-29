"""create faculty, students, subject assignments and enrollments

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def reference(column: str, target: str, ondelete: str = "RESTRICT", **options) -> sa.Column:
    return sa.Column(
        column, sa.Integer(), sa.ForeignKey(target, ondelete=ondelete), nullable=False, **options
    )


def upgrade() -> None:
    op.create_table(
        "faculty",
        sa.Column("id", sa.Integer(), primary_key=True),
        reference("user_id", "users.id", unique=True),
        reference("department_id", "departments.id"),
        sa.Column("employee_code", sa.String(20), nullable=False, unique=True),
    )
    op.create_index("ix_faculty_department_id", "faculty", ["department_id"])
    op.create_table(
        "students",
        sa.Column("id", sa.Integer(), primary_key=True),
        reference("user_id", "users.id", unique=True),
        reference("semester_id", "semesters.id"),
        sa.Column("section", sa.String(5), nullable=False),
        sa.Column("roll_number", sa.String(20), nullable=False, unique=True),
    )
    op.create_index("ix_students_semester_id", "students", ["semester_id"])
    op.create_table(
        "subject_assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        reference("subject_id", "subjects.id"),
        reference("faculty_id", "faculty.id"),
        sa.Column("section", sa.String(5), nullable=False),
        sa.Column("academic_year", sa.String(7), nullable=False),
        sa.UniqueConstraint("subject_id", "section", "academic_year"),
    )
    op.create_index("ix_subject_assignments_faculty_id", "subject_assignments", ["faculty_id"])
    op.create_table(
        "enrollments",
        sa.Column("id", sa.Integer(), primary_key=True),
        reference("assignment_id", "subject_assignments.id", ondelete="CASCADE"),
        reference("student_id", "students.id"),
        sa.UniqueConstraint("assignment_id", "student_id"),
    )
    op.create_index("ix_enrollments_student_id", "enrollments", ["student_id"])


def downgrade() -> None:
    op.drop_table("enrollments")
    op.drop_table("subject_assignments")
    op.drop_table("students")
    op.drop_table("faculty")
