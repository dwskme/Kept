"""Add app_settings table for runtime model & prompt overrides

Revision ID: 0002_app_settings
Revises: 0001_initial_schema
Create Date: 2026-12-20
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_app_settings"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(length=64), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("app_settings")
