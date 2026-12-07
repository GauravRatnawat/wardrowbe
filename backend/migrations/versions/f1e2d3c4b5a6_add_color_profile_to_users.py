"""add color profile to users

Revision ID: f1e2d3c4b5a6
Revises: a7d3c9e1f5b2
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers, used by Alembic.
revision: str = "f1e2d3c4b5a6"
down_revision: str | None = "a7d3c9e1f5b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("color_profile", JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "color_profile")
