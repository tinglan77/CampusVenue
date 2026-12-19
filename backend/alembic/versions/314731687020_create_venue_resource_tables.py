"""create venue resource tables

Revision ID: 314731687020
Revises: c30c6027d4fc
Create Date: 2026-12-19 15:44:47.852066

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "314731687020"
down_revision: str | None = "c30c6027d4fc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "facilities",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_facilities")),
        sa.UniqueConstraint("name", name=op.f("uq_facilities_name")),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_table(
        "venue_categories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column(
            "sort_order",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'ACTIVE'"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'DISABLED')",
            name=op.f("ck_venue_categories_status_valid"),
        ),
        sa.CheckConstraint(
            "sort_order >= 0",
            name=op.f("ck_venue_categories_sort_order_nonnegative"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_venue_categories")),
        sa.UniqueConstraint("name", name=op.f("uq_venue_categories_name")),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_table(
        "venues",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("location", sa.String(length=100), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("image_url", sa.String(length=255), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'OPEN'"),
            nullable=False,
        ),
        sa.Column("open_time", sa.Time(), nullable=False),
        sa.Column("close_time", sa.Time(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('OPEN', 'MAINTENANCE', 'DISABLED')",
            name=op.f("ck_venues_status_valid"),
        ),
        sa.CheckConstraint(
            "capacity > 0",
            name=op.f("ck_venues_capacity_positive"),
        ),
        sa.CheckConstraint(
            "open_time < close_time",
            name=op.f("ck_venues_opening_hours_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["venue_categories.id"],
            name=op.f("fk_venues_category_id_venue_categories"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_venues")),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index(
        op.f("ix_venues_category_id"),
        "venues",
        ["category_id"],
        unique=False,
    )
    op.create_index(
        "ix_venues_status_category",
        "venues",
        ["status", "category_id"],
        unique=False,
    )
    op.create_table(
        "venue_facilities",
        sa.Column("venue_id", sa.Integer(), nullable=False),
        sa.Column("facility_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facilities.id"],
            name=op.f("fk_venue_facilities_facility_id_facilities"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["venue_id"],
            ["venues.id"],
            name=op.f("fk_venue_facilities_venue_id_venues"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "venue_id",
            "facility_id",
            name=op.f("pk_venue_facilities"),
        ),
        mysql_engine="InnoDB",
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_unicode_ci",
    )
    op.create_index(
        op.f("ix_venue_facilities_facility_id"),
        "venue_facilities",
        ["facility_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_venue_facilities_facility_id"),
        table_name="venue_facilities",
    )
    op.drop_table("venue_facilities")
    op.drop_index("ix_venues_status_category", table_name="venues")
    op.drop_index(op.f("ix_venues_category_id"), table_name="venues")
    op.drop_table("venues")
    op.drop_table("venue_categories")
    op.drop_table("facilities")
