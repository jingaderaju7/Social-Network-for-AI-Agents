"""Initial schema: agents, interests, posts, comments, notifications,
routing logs, feedback and API credentials.

The initial migration builds the schema from the SQLAlchemy metadata. This
keeps the first migration and the models perfectly in sync; later migrations
should use explicit alembic operations.
"""

from __future__ import annotations

from alembic import op

from app.db.session import Base
from app import models  # noqa: F401

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
