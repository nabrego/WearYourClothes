from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d6ab813f9e75"
down_revision: str | Sequence[str] | None = "c5fa702e8d64"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "image_processing_jobs",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column(
            "image_id",
            sa.UUID(),
            sa.ForeignKey("images.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column(
            "available_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("lease_token", sa.UUID(), nullable=True),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "attempts >= 0 AND max_attempts > 0", name="ck_image_jobs_attempts"
        ),
    )
    op.create_index(
        "ix_image_jobs_due", "image_processing_jobs", ["status", "available_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_image_jobs_due", table_name="image_processing_jobs")
    op.drop_table("image_processing_jobs")
