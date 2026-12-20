"""Initial Kept schema and FTS5 index

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-20
"""
from alembic import op
from app.db.base import Base
from app.db.fts import FTS_DDL
import app.models  # noqa: F401

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)
    op.execute(FTS_DDL)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS items_fts;")
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
