"""ensure embedding vector exists on databases created by early Phase 2 builds"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0002_embedding_vector"
down_revision: str | None = "0001_initial"
branch_labels: Sequence[str] | None = None
depends_on: str | None = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("memory_records")}
    if "embedding_vector" in columns:
        return
    if op.get_bind().dialect.name == "postgresql":
        from pgvector.sqlalchemy import Vector

        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        op.add_column("memory_records", sa.Column("embedding_vector", Vector(64), nullable=True))
    else:
        op.add_column("memory_records", sa.Column("embedding_vector", sa.JSON(), nullable=True))


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("memory_records")}
    if "embedding_vector" in columns:
        op.drop_column("memory_records", "embedding_vector")
