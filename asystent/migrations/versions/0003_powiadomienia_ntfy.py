"""powiadomienia ntfy: kanał, termin ważności, błąd, czas wysłania

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-12 14:00:00
"""

from alembic import op
import sqlalchemy as sa
import asystent.models


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('scheduled_notifications', schema=None) as batch_op:
        batch_op.add_column(sa.Column('kind', sa.String(length=20), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('deadline', asystent.models.UTCDateTime(), nullable=True))
        batch_op.add_column(sa.Column('channel', sa.String(length=300), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('error', sa.Text(), nullable=True))
        batch_op.add_column(sa.Column('sent_at', asystent.models.UTCDateTime(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('scheduled_notifications', schema=None) as batch_op:
        batch_op.drop_column('sent_at')
        batch_op.drop_column('error')
        batch_op.drop_column('channel')
        batch_op.drop_column('deadline')
        batch_op.drop_column('kind')
