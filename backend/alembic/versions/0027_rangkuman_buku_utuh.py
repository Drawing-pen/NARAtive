from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0027'
down_revision: Union[str, None] = '0026'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('collections', sa.Column('summary', sa.Text(), nullable=True))
    op.add_column('collections', sa.Column('summary_status', sa.String(length=10), nullable=True))
    op.add_column('collections', sa.Column('summary_at', sa.DateTime(), nullable=True))
    op.add_column('collections', sa.Column('summary_basis', sa.String(length=64), nullable=True))


def downgrade() -> None:
    op.drop_column('collections', 'summary_basis')
    op.drop_column('collections', 'summary_at')
    op.drop_column('collections', 'summary_status')
    op.drop_column('collections', 'summary')
