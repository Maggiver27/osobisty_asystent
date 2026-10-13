"""lokalna biblioteka: notatki, kontakty, pamięć i listy

Revision ID: 0010
Revises: 0009
Create Date: 2026-10-13 19:10:00.000000
"""

from alembic import op
import sqlalchemy as sa
import asystent.models


revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "library_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("extra", sa.JSON(), nullable=False),
        sa.Column("created_at", asystent.models.UTCDateTime(), nullable=False),
        sa.Column("updated_at", asystent.models.UTCDateTime(), nullable=False),
        sa.Column("deleted_at", asystent.models.UTCDateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("library_items", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_library_items_kind"), ["kind"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("library_items", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_library_items_kind"))
    op.drop_table("library_items")
