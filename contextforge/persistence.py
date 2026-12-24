from __future__ import annotations

from datetime import datetime
from importlib import import_module
from typing import Any

from sqlalchemy import DateTime, Float, Integer, String, Text, create_engine, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.types import JSON

try:
    Vector: Any = import_module("pgvector.sqlalchemy").Vector
except (ImportError, AttributeError):  # pragma: no cover - optional API extra
    Vector = JSON

from .interfaces import EmbeddingProvider
from .models import MemoryRecord, MemoryStatus


class Base(DeclarativeBase):
    pass


class MemoryRow(Base):
    __tablename__ = "memory_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(128), index=True)
    agent_id: Mapped[str] = mapped_column(String(128), index=True)
    namespace: Mapped[str] = mapped_column(String(128), default="default", index=True)
    task_type: Mapped[str] = mapped_column(String(128), index=True)
    source_observation: Mapped[str] = mapped_column(Text)
    source_context: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    source_action: Mapped[str] = mapped_column(Text)
    source_outcome: Mapped[str] = mapped_column(Text)
    generalized_experience: Mapped[str] = mapped_column(Text)
    concise_lessons: Mapped[list[str]] = mapped_column(JSON, default=list)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    provenance: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    last_access_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    access_count: Mapped[int] = mapped_column(Integer, default=0)
    accepted_count: Mapped[int] = mapped_column(Integer, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0)
    success_count: Mapped[int] = mapped_column(Integer, default=0)
    failure_count: Mapped[int] = mapped_column(Integer, default=0)
    utility_score: Mapped[float] = mapped_column(Float, default=0.5)
    confidence: Mapped[float] = mapped_column(Float, default=0.7)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(32), default=MemoryStatus.ACTIVE.value, index=True)
    embedding_vector: Mapped[list[float] | None] = mapped_column(Vector(64), nullable=True)

    @classmethod
    def from_record(cls, record: MemoryRecord) -> MemoryRow:
        payload = record.model_dump()
        payload["status"] = record.status.value
        return cls(**payload)

    def to_record(self) -> MemoryRecord:
        payload = {
            column.name: getattr(self, column.name)
            for column in self.__table__.columns
            if column.name not in {"status", "embedding_vector"}
        }
        payload["status"] = self.status
        return MemoryRecord.model_validate(payload)


class SqlAlchemyMemoryStore:
    """Durable memory store; SQLite is used for local tests, PostgreSQL for deployment."""

    def __init__(
        self, database_url: str = "sqlite:///contextforge.db", embedding_provider: EmbeddingProvider | None = None
    ) -> None:
        connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
        self.engine = create_engine(database_url, future=True, connect_args=connect_args)
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)
        self.embedding_provider = embedding_provider

    def create_schema(self) -> None:
        if self.engine.dialect.name == "postgresql":
            with self.engine.begin() as connection:
                connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.create_all(self.engine)

    def add(self, record: MemoryRecord) -> MemoryRecord:
        with self.sessions.begin() as session:
            row = MemoryRow.from_record(record)
            if self.embedding_provider is not None:
                row.embedding_vector = self.embedding_provider.embed(
                    f"{record.source_observation} {record.generalized_experience}"
                )
            session.add(row)
        return record

    def list_memories(self, tenant_id: str, agent_id: str, namespace: str) -> list[MemoryRecord]:
        with self.sessions() as session:
            rows = session.scalars(
                select(MemoryRow)
                .where(
                    MemoryRow.tenant_id == tenant_id,
                    MemoryRow.agent_id == agent_id,
                    MemoryRow.namespace == namespace,
                    MemoryRow.status == MemoryStatus.ACTIVE.value,
                )
                .order_by(MemoryRow.created_at.desc())
            ).all()
            return [row.to_record() for row in rows]

    def get(self, record_id: str, tenant_id: str) -> MemoryRecord | None:
        with self.sessions() as session:
            row = session.scalar(
                select(MemoryRow).where(MemoryRow.id == record_id, MemoryRow.tenant_id == tenant_id)
            )
            return row.to_record() if row else None

    def update(self, record: MemoryRecord) -> None:
        with self.sessions.begin() as session:
            row = session.scalar(
                select(MemoryRow).where(
                    MemoryRow.id == record.id, MemoryRow.tenant_id == record.tenant_id
                )
            )
            if row is None:
                raise KeyError("memory is missing or belongs to another tenant")
            for column in MemoryRow.__table__.columns:
                if column.name != "id":
                    setattr(row, column.name, getattr(MemoryRow.from_record(record), column.name))

    def delete(self, record_id: str, tenant_id: str) -> None:
        record = self.get(record_id, tenant_id)
        if record:
            record.status = MemoryStatus.ARCHIVED
            self.update(record)

    def prune(self, tenant_id: str, threshold: float = 0.25, dry_run: bool = False) -> list[str]:
        records = [record for record in self._all_for_tenant(tenant_id) if record.utility_score < threshold]
        ids = [record.id for record in records]
        if not dry_run:
            for record in records:
                record.status = MemoryStatus.PRUNED
                self.update(record)
        return ids

    def _all_for_tenant(self, tenant_id: str) -> list[MemoryRecord]:
        with self.sessions() as session:
            return [
                row.to_record()
                for row in session.scalars(select(MemoryRow).where(MemoryRow.tenant_id == tenant_id)).all()
            ]


def create_sqlite_store(path: str = ":memory:") -> SqlAlchemyMemoryStore:
    store = SqlAlchemyMemoryStore(f"sqlite:///{path}" if path != ":memory:" else "sqlite://")
    store.create_schema()
    return store
