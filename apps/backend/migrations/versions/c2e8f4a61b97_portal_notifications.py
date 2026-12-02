"""notifications sent from the management portal

* ``notification_templates`` -- messages an owner sends often. The built-in
  ones are added by the application at startup, keyed, rather than here, so a
  database made from the models (SQLite in development and tests) gets them
  too, and a later release can add one without a migration.
* ``notification_sends`` -- one row per send, updated as it goes out.

Both start empty, and nothing existing changes.

Revision ID: c2e8f4a61b97
Revises: a9c41e7d2b38
Create Date: 2026-12-02 12:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = 'c2e8f4a61b97'
down_revision = 'a9c41e7d2b38'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'notification_templates',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('key', sa.String(length=40), nullable=True),
        sa.Column('name', sa.String(length=80), nullable=False),
        sa.Column('title', sa.String(length=100), nullable=False),
        sa.Column('body', sa.String(length=400), nullable=False),
        sa.Column('audience', sa.String(length=20), nullable=True),
        sa.Column('admins_only', sa.Boolean(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('key', name='uq_notification_templates_key'),
    )

    op.create_table(
        'notification_sends',
        sa.Column('id', sa.String(length=32), nullable=False),
        sa.Column('sent_by', sa.String(length=32), nullable=True),
        sa.Column('sent_by_name', sa.String(length=320), nullable=True),
        sa.Column('template_name', sa.String(length=80), nullable=True),
        sa.Column('title', sa.String(length=100), nullable=False),
        sa.Column('body', sa.String(length=400), nullable=False),
        sa.Column('audience', sa.String(length=20), nullable=False),
        sa.Column('target_id', sa.String(length=32), nullable=True),
        sa.Column('target_label', sa.String(length=400), nullable=True),
        sa.Column('admins_only', sa.Boolean(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('people', sa.Integer(), nullable=False),
        sa.Column('devices', sa.Integer(), nullable=False),
        sa.Column('delivered', sa.Integer(), nullable=False),
        sa.Column('failed', sa.Integer(), nullable=False),
        sa.Column('gone', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        'ix_notification_sends_created_at', 'notification_sends', ['created_at']
    )


def downgrade() -> None:
    op.drop_index('ix_notification_sends_created_at', table_name='notification_sends')
    op.drop_table('notification_sends')
    op.drop_table('notification_templates')
