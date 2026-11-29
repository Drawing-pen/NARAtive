from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0031'
down_revision: Union[str, None] = '0030'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('password_changed_at', sa.DateTime(), nullable=True))
    op.add_column('documents', sa.Column('quota_source', sa.String(length=10), nullable=True))


def downgrade() -> None:
    op.drop_column('documents', 'quota_source')
    op.drop_column('users', 'password_changed_at')
