"""Corbeille de fiches doublons et paires « garder les deux ».

Revision ID: 0090_media_duplicate_trash
Revises: 0089_task_run_media_sequence
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0090_media_duplicate_trash"
down_revision: str | None = "0089_task_run_media_sequence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "media",
        sa.Column("trashed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_media_trashed_at", "media", ["trashed_at"])

    op.create_table(
        "media_duplicate_dismissal",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("media_id_low", sa.Integer(), sa.ForeignKey("media.id", ondelete="CASCADE"), nullable=False),
        sa.Column("media_id_high", sa.Integer(), sa.ForeignKey("media.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("media_id_low", "media_id_high", name="uq_media_duplicate_dismissal_pair"),
    )
    op.create_index("ix_media_duplicate_dismissal_low", "media_duplicate_dismissal", ["media_id_low"])
    op.create_index("ix_media_duplicate_dismissal_high", "media_duplicate_dismissal", ["media_id_high"])

    op.create_table(
        "media_duplicate_trash",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("keeper_id", sa.Integer(), sa.ForeignKey("media.id", ondelete="CASCADE"), nullable=False),
        sa.Column("loser_id", sa.Integer(), sa.ForeignKey("media.id", ondelete="CASCADE"), nullable=False),
        sa.Column("trashed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("purge_after", sa.DateTime(timezone=True), nullable=False),
        sa.Column("restore_snapshot", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("loser_id", name="uq_media_duplicate_trash_loser"),
    )


def downgrade() -> None:
    op.drop_table("media_duplicate_trash")
    op.drop_table("media_duplicate_dismissal")
    op.drop_index("ix_media_trashed_at", table_name="media")
    op.drop_column("media", "trashed_at")