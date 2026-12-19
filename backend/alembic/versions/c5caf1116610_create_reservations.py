"""create reservations

Revision ID: c5caf1116610
Revises: 314731687020
Create Date: 2026-12-19 16:26:57.732424

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c5caf1116610"
down_revision: str | None = "314731687020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "reservations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("venue_id", sa.Integer(), nullable=False),
        sa.Column("start_at", sa.DateTime(), nullable=False),
        sa.Column("end_at", sa.DateTime(), nullable=False),
        sa.Column("people_count", sa.Integer(), nullable=False),
        sa.Column("purpose", sa.String(length=500), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'PENDING'"),
            nullable=False,
        ),
        sa.Column("reviewed_by", sa.Integer(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("review_comment", sa.String(length=500), nullable=True),
        sa.Column("cancel_reason", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED', 'COMPLETED')",
            name=op.f("ck_reservations_status_valid"),
        ),
        sa.CheckConstraint(
            "people_count > 0",
            name=op.f("ck_reservations_people_count_positive"),
        ),
        sa.CheckConstraint(
            "start_at < end_at",
            name=op.f("ck_reservations_time_range_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["users.id"],
            name=op.f("fk_reservations_reviewed_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_reservations_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["venue_id"],
            ["venues.id"],
            name=op.f("fk_reservations_venue_id_venues"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reservations")),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
        mysql_engine="InnoDB",
    )
    op.create_index(
        op.f("ix_reservations_reviewed_by"),
        "reservations",
        ["reviewed_by"],
        unique=False,
    )
    op.create_index(
        "ix_reservations_user_created",
        "reservations",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_reservations_venue_start",
        "reservations",
        ["venue_id", "start_at"],
        unique=False,
    )
    op.create_index(
        "ix_reservations_venue_status_time",
        "reservations",
        ["venue_id", "status", "start_at", "end_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_reservations_venue_status_time",
        table_name="reservations",
    )
    op.drop_index("ix_reservations_venue_start", table_name="reservations")
    op.drop_index("ix_reservations_user_created", table_name="reservations")
    op.drop_index(
        op.f("ix_reservations_reviewed_by"),
        table_name="reservations",
    )
    op.drop_table("reservations")
