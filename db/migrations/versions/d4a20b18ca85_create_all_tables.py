"""create_all_tables

Revision ID: d4a20b18ca85
Revises: 684d9c8e5f54
Create Date: 2026-04-16 18:32:30.073768

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4a20b18ca85'
down_revision: Union[str, Sequence[str], None] = '684d9c8e5f54'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- ENUMS ---
    payment_provider = sa.Enum('cryptobot', 'telegram_stars', 'lava', name='payment_provider')
    tariff = sa.Enum('month_1', 'month_3', 'month_12', name='tariff')
    payment_status = sa.Enum('pending', 'paid', 'failed', 'refunded', name='payment_status')
    notification_type = sa.Enum('pre_expire', 'expire', name='notification_type')

    # --- users ---
    op.create_table(
        'users',
        sa.Column('id', sa.BigInteger(), autoincrement=False, nullable=False),
        sa.Column('username', sa.String(255), nullable=True),
        sa.Column('first_name', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('is_banned', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('is_admin', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('referrer_id', sa.BigInteger(), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('trial_used', sa.Boolean(), server_default='false', nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    # --- subscriptions ---
    op.create_table(
        'subscriptions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.BigInteger(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('is_trial', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id'),
    )

    # --- secrets ---
    op.create_table(
        'secrets',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.BigInteger(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('secret', sa.Text(), nullable=False),
        sa.Column('proxy_link_direct', sa.Text(), nullable=False),
        sa.Column('proxy_link_relay', sa.Text(), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id'),
    )

    # --- payments ---
    op.create_table(
        'payments',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.BigInteger(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('provider', payment_provider, nullable=False),
        sa.Column('external_id', sa.Text(), nullable=True),
        sa.Column('amount', sa.Numeric(10, 2), nullable=False),
        sa.Column('currency', sa.String(10), server_default='RUB', nullable=False),
        sa.Column('tariff', tariff, nullable=False),
        sa.Column('status', payment_status, server_default='pending', nullable=False),
        sa.Column('fiscal_receipt_url', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('paid_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )

    # --- referrals ---
    op.create_table(
        'referrals',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('referrer_id', sa.BigInteger(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('referred_id', sa.BigInteger(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('bonus_granted', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('referred_id'),
    )

    # --- notifications_sent ---
    op.create_table(
        'notifications_sent',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.BigInteger(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('type', notification_type, nullable=False),
        sa.Column('sent_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('notifications_sent')
    op.drop_table('referrals')
    op.drop_table('payments')
    op.drop_table('secrets')
    op.drop_table('subscriptions')
    op.drop_table('users')

    sa.Enum(name='notification_type').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='payment_status').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='tariff').drop(op.get_bind(), checkfirst=True)
    sa.Enum(name='payment_provider').drop(op.get_bind(), checkfirst=True)
