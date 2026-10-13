"""raporty, dojazd, grupy kalendarzy, notatki spotkań

Revision ID: 0009
Revises: 0008
Create Date: 2026-10-13 18:30:00.000000
"""

from alembic import op
import sqlalchemy as sa
import asystent.models


revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("calendars", schema=None) as batch_op:
        batch_op.add_column(sa.Column("group_name", sa.String(length=40), nullable=False, server_default=""))
    with op.batch_alter_table("event_categories", schema=None) as batch_op:
        batch_op.add_column(sa.Column("default_reminders", sa.JSON(), nullable=False, server_default="[]"))
    with op.batch_alter_table("events", schema=None) as batch_op:
        batch_op.add_column(sa.Column("travel_minutes", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("outdoor", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_table(
        "meeting_notes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("event_id", sa.Integer(), nullable=False),
        sa.Column("agenda", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("transcript", sa.Text(), nullable=False),
        sa.Column("decisions", sa.JSON(), nullable=False),
        sa.Column("updated_at", asystent.models.UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id"),
    )
    with op.batch_alter_table("meeting_notes", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_meeting_notes_event_id"), ["event_id"], unique=True)


def downgrade() -> None:
    with op.batch_alter_table("meeting_notes", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_meeting_notes_event_id"))
    op.drop_table("meeting_notes")
    with op.batch_alter_table("events", schema=None) as batch_op:
        batch_op.drop_column("outdoor")
        batch_op.drop_column("travel_minutes")
    with op.batch_alter_table("event_categories", schema=None) as batch_op:
        batch_op.drop_column("default_reminders")
    with op.batch_alter_table("calendars", schema=None) as batch_op:
        batch_op.drop_column("group_name")
