"""add_referral_join_bonus_fields

Revision ID: b5e4c9f7d2a1
Revises: a1f3b8c2e9d0
Create Date: 2026-04-18 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b5e4c9f7d2a1'
down_revision: Union[str, Sequence[str], None] = 'a1f3b8c2e9d0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'referrals',
        sa.Column(
            'join_bonus_granted',
            sa.Boolean(),
            server_default=sa.text('false'),
            nullable=False,
        ),
    )
    op.add_column(
        'users',
        sa.Column(
            'referral_limit_notified',
            sa.Boolean(),
            server_default=sa.text('false'),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('users', 'referral_limit_notified')
    op.drop_column('referrals', 'join_bonus_granted')
