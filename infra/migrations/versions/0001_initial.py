"""create tenant-scoped memory records"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: Sequence[str] | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "memory_records",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("tenant_id", sa.String(length=128), nullable=False),
        sa.Column("agent_id", sa.String(length=128), nullable=False),
        sa.Column("namespace", sa.String(length=128), nullable=False, server_default="default"),
        sa.Column("task_type", sa.String(length=128), nullable=False),
        sa.Column("source_observation", sa.Text(), nullable=False),
        sa.Column("source_context", sa.JSON(), nullable=False),
        sa.Column("source_action", sa.Text(), nullable=False),
        sa.Column("source_outcome", sa.Text(), nullable=False),
        sa.Column("generalized_experience", sa.Text(), nullable=False),
        sa.Column("concise_lessons", sa.JSON(), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("provenance", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_access_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("access_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accepted_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rejected_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("success_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failure_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("utility_score", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.7"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
    )
    if op.get_bind().dialect.name == "postgresql":
        from pgvector.sqlalchemy import Vector

        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        op.add_column("memory_records", sa.Column("embedding_vector", Vector(64), nullable=True))
    else:
        op.add_column("memory_records", sa.Column("embedding_vector", sa.JSON(), nullable=True))
    op.create_index("ix_memory_records_tenant_agent_namespace", "memory_records", ["tenant_id", "agent_id", "namespace"])
    op.create_index("ix_memory_records_utility", "memory_records", ["tenant_id", "utility_score"])


def downgrade() -> None:
    op.drop_column("memory_records", "embedding_vector")
    op.drop_index("ix_memory_records_utility", table_name="memory_records")
    op.drop_index("ix_memory_records_tenant_agent_namespace", table_name="memory_records")
    op.drop_table("memory_records")
