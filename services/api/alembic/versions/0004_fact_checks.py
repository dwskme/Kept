"""Add fact_checks_json to knowledge_capsules

Revision ID: 0004_fact_checks
Revises: 0003_multi_user_auth
Create Date: 2026-12-21
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_fact_checks"
down_revision = "0003_multi_user_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("knowledge_capsules") as batch_op:
        batch_op.add_column(
            sa.Column("fact_checks_json", sa.Text(), nullable=False, server_default="{}")
        )


def downgrade() -> None:
    with op.batch_alter_table("knowledge_capsules") as batch_op:
        batch_op.drop_column("fact_checks_json")
