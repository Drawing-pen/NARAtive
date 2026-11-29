from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0030'
down_revision: Union[str, None] = '0029'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('expiry_notified_for', sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column('users', 'expiry_notified_for')
