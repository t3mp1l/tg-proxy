"""relay_unlocked + channel_bonus_claimed

Revision ID: a3f91cd75b8e
Revises: d8a0459f05e5
Create Date: 2026-04-24 15:00:00.000000

Изменения:
1. subscriptions.relay_unlocked — invite-gate теперь только на relay-ссылку.
   Direct-ссылка выдаётся всем при /start, relay открывается после 3 рефералов
   или покупки платной подписки.
2. users.channel_bonus_claimed — одноразовый флаг для +5 дней за подписку
   на канал.

Grandfather:
- relay_unlocked = trial_unlocked OR NOT is_trial:
  триал с trial_unlocked=true (уже разблокированный) и платные → relay_unlocked=true;
  триал в гейте (trial_unlocked=false) → relay_unlocked=false.
- channel_bonus_claimed: все начинают с false, любой юзер может забрать +5 дней
  единожды.

Юзеры в старом гейте (trial_unlocked=false) автоматически разблокируются
ленивой миграцией при ближайшем /start в коде start.py.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a3f91cd75b8e'
down_revision: Union[str, Sequence[str], None] = 'd8a0459f05e5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'subscriptions',
        sa.Column('relay_unlocked', sa.Boolean(),
                  nullable=False, server_default='false'),
    )
    op.execute(
        "UPDATE subscriptions SET relay_unlocked = (trial_unlocked OR NOT is_trial)"
    )

    op.add_column(
        'users',
        sa.Column('channel_bonus_claimed', sa.Boolean(),
                  nullable=False, server_default='false'),
    )


def downgrade() -> None:
    op.drop_column('users', 'channel_bonus_claimed')
    op.drop_column('subscriptions', 'relay_unlocked')
