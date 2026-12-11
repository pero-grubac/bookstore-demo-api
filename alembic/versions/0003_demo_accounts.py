"""demo accounts, demo-created catalog rows and demo_events

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEMO_CREATED_TABLES = ("authors", "books", "categories")


def upgrade() -> None:
    op.add_column(
        "customers",
        sa.Column("is_demo", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    for table in DEMO_CREATED_TABLES:
        op.add_column(
            table,
            sa.Column(
                "demo_created", sa.Boolean(), server_default=sa.false(), nullable=False
            ),
        )

    op.create_table(
        "demo_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=True),
        sa.Column("client_ip", sa.String(length=45), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["customers.id"],
            name=op.f("fk_demo_events_customer_id_customers"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_demo_events")),
    )
    op.create_index(op.f("ix_demo_events_action"), "demo_events", ["action"])
    op.create_index(op.f("ix_demo_events_customer_id"), "demo_events", ["customer_id"])
    op.create_index(op.f("ix_demo_events_client_ip"), "demo_events", ["client_ip"])


def downgrade() -> None:
    op.drop_table("demo_events")
    for table in DEMO_CREATED_TABLES:
        op.drop_column(table, "demo_created")
    op.drop_column("customers", "is_demo")
