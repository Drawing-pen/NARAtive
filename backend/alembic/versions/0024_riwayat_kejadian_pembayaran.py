from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0024'
down_revision: Union[str, None] = '0023'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'payment_events',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('transaction_id', sa.Integer(), sa.ForeignKey('transactions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('source', sa.String(length=20), nullable=False),
        sa.Column('gateway_status', sa.String(length=30), nullable=True),
        sa.Column('gateway_amount', sa.Integer(), nullable=True),
        sa.Column('payment_type', sa.String(length=40), nullable=True),
        sa.Column('note', sa.String(length=255), nullable=False, server_default=''),
        sa.Column('actor_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_payment_events_transaction_id', 'payment_events', ['transaction_id'])


def downgrade() -> None:
    op.drop_index('ix_payment_events_transaction_id', table_name='payment_events')
    op.drop_table('payment_events')
