from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0028'
down_revision: Union[str, None] = '0027'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('collections', sa.Column('characters_merge', sa.Text(), nullable=True))
    op.add_column('collections', sa.Column('characters_merge_status', sa.String(length=10), nullable=True))
    op.add_column('collections', sa.Column('characters_merge_at', sa.DateTime(), nullable=True))
    op.add_column('collections', sa.Column('characters_merge_basis', sa.String(length=64), nullable=True))


def downgrade() -> None:
    op.drop_column('collections', 'characters_merge_basis')
    op.drop_column('collections', 'characters_merge_at')
    op.drop_column('collections', 'characters_merge_status')
    op.drop_column('collections', 'characters_merge')
