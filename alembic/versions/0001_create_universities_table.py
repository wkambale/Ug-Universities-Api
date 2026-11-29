"""Create universities table.

Revision ID: 0001_create_universities
Revises:
Create Date: 2026-11-29 06:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.universities.models import StringArray

revision: str = "0001_create_universities"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "universities",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("abbrev", sa.String(length=20), nullable=True),
        sa.Column("location", sa.String(length=100), nullable=False),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("domains", StringArray(), nullable=False),
        sa.Column("web_pages", StringArray(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("established", sa.Integer(), nullable=True),
        sa.Column("logo_url", sa.String(length=500), nullable=True),
        sa.Column(
            "alpha_two_code",
            sa.String(length=2),
            nullable=False,
            server_default=sa.text("'UG'"),
        ),
        sa.Column(
            "alpha_three_code",
            sa.String(length=3),
            nullable=False,
            server_default=sa.text("'UGA'"),
        ),
        sa.Column(
            "country",
            sa.String(length=100),
            nullable=False,
            server_default=sa.text("'Uganda'"),
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_universities_id", "universities", ["id"], unique=False)
    op.create_index("ix_universities_name", "universities", ["name"], unique=True)
    op.create_index("ix_universities_location", "universities", ["location"], unique=False)
    op.create_index("ix_universities_type", "universities", ["type"], unique=False)
    op.create_index("ix_universities_is_active", "universities", ["is_active"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_universities_is_active", table_name="universities")
    op.drop_index("ix_universities_type", table_name="universities")
    op.drop_index("ix_universities_location", table_name="universities")
    op.drop_index("ix_universities_name", table_name="universities")
    op.drop_index("ix_universities_id", table_name="universities")
    op.drop_table("universities")
