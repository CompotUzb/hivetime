"""Add running_at to time entries

Revision ID: d7e2b9c41f08
Revises: c3f1a7d2e960
Create Date: 2026-12-30 10:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd7e2b9c41f08'
down_revision: Union[str, Sequence[str], None] = 'c3f1a7d2e960'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('time_entries', schema=None) as batch_op:
        batch_op.add_column(sa.Column('running_at', sa.DateTime(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('time_entries', schema=None) as batch_op:
        batch_op.drop_column('running_at')
