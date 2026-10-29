"""Add owned image upload records.

Revision ID: d9f20a7c6e81
Revises: c7a14f093d62
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d9f20a7c6e81"
down_revision: str | Sequence[str] | None = "c7a14f093d62"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "images",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("staging_key", sa.String(512), nullable=False),
        sa.Column("object_key", sa.String(512), nullable=True),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "UPLOADED",
                "PROCESSING",
                "READY",
                "FAILED",
                "DELETING",
                name="imagestatus",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "classification_status",
            sa.Enum(
                "PENDING",
                "PROCESSING",
                "COMPLETED",
                "FAILED",
                name="classificationstatus",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("classification_result", sa.JSON(), nullable=True),
        sa.Column("model_revision", sa.String(255), nullable=True),
        sa.Column("taxonomy_version", sa.String(100), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("size_bytes > 0", name="ck_images_size_positive"),
        sa.CheckConstraint("width > 0", name="ck_images_width_positive"),
        sa.CheckConstraint("height > 0", name="ck_images_height_positive"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("staging_key"),
        sa.UniqueConstraint("object_key"),
    )
    op.create_index("ix_images_user_id", "images", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_images_user_id", table_name="images")
    op.drop_table("images")
