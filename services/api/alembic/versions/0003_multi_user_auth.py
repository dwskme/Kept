"""Add multi-user accounts and per-user owner_id scoping

Revision ID: 0003_multi_user_auth
Revises: 0002_app_settings
Create Date: 2026-12-20
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_multi_user_auth"
down_revision = "0002_app_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("username", sa.String(length=64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False, server_default="member"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=True),
    )

    with op.batch_alter_table("items") as batch_op:
        batch_op.add_column(sa.Column("owner_id", sa.String(length=36), nullable=True))

    with op.batch_alter_table("processing_jobs") as batch_op:
        batch_op.add_column(sa.Column("owner_id", sa.String(length=36), nullable=True))

    # Recreate tags & collections cleanly via batch_alter_table to drop global UNIQUE(name)
    with op.batch_alter_table("tags") as batch_op:
        batch_op.add_column(sa.Column("owner_id", sa.String(length=36), nullable=True))

    with op.batch_alter_table("collections") as batch_op:
        batch_op.add_column(sa.Column("owner_id", sa.String(length=36), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("collections") as batch_op:
        batch_op.drop_column("owner_id")
    with op.batch_alter_table("tags") as batch_op:
        batch_op.drop_column("owner_id")
    with op.batch_alter_table("processing_jobs") as batch_op:
        batch_op.drop_column("owner_id")
    with op.batch_alter_table("items") as batch_op:
        batch_op.drop_column("owner_id")
    op.drop_table("users")
