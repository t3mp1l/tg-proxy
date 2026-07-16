"""add_trial_unlocked to subscriptions (invite-gate)

Revision ID: d8a0459f05e5
Revises: b5e4c9f7d2a1
Create Date: 2026-04-22 22:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd8a0459f05e5'
down_revision: Union[str, Sequence[str], None] = 'b5e4c9f7d2a1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Default false — для всех новых триалов гейт активен.
    op.add_column(
        'subscriptions',
        sa.Column('trial_unlocked', sa.Boolean(),
                  nullable=False, server_default='false'),
    )
    # Grandfather: существующие записи на момент деплоя — разблокированы.
    # После этого default 'false' продолжает действовать для новых INSERT.
    op.execute("UPDATE subscriptions SET trial_unlocked = true")


def downgrade() -> None:
    op.drop_column('subscriptions', 'trial_unlocked')
