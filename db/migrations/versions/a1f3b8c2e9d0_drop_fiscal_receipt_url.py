"""drop_fiscal_receipt_url

Revision ID: a1f3b8c2e9d0
Revises: 05e7ff9899cb
Create Date: 2026-04-18 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1f3b8c2e9d0'
down_revision: Union[str, Sequence[str], None] = '05e7ff9899cb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.drop_column('payments', 'fiscal_receipt_url')


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column(
        'payments',
        sa.Column('fiscal_receipt_url', sa.Text(), nullable=True),
    )
