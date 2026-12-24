from __future__ import annotations

from datetime import UTC, datetime

from .models import MemoryRecord, MemoryStatus


class InMemoryStore:
    """Small reference store with explicit tenant and agent isolation."""

    def __init__(self) -> None:
        self._records: dict[str, MemoryRecord] = {}

    def add(self, record: MemoryRecord) -> MemoryRecord:
        self._records[record.id] = record
        return record

    def list_memories(self, tenant_id: str, agent_id: str, namespace: str) -> list[MemoryRecord]:
        return [
            r
            for r in self._records.values()
            if r.tenant_id == tenant_id
            and r.agent_id == agent_id
            and r.namespace == namespace
            and r.status == MemoryStatus.ACTIVE
        ]

    def get(self, record_id: str, tenant_id: str) -> MemoryRecord | None:
        record = self._records.get(record_id)
        return record if record and record.tenant_id == tenant_id else None

    def update(self, record: MemoryRecord) -> None:
        current = self._records.get(record.id)
        if current is None or current.tenant_id != record.tenant_id:
            raise KeyError("memory is missing or belongs to another tenant")
        self._records[record.id] = record

    def delete(self, record_id: str, tenant_id: str) -> None:
        record = self.get(record_id, tenant_id)
        if record:
            record.status = MemoryStatus.ARCHIVED
            self.update(record)

    def all(self) -> list[MemoryRecord]:
        return list(self._records.values())

    def prune(self, tenant_id: str, threshold: float = 0.25, dry_run: bool = False) -> list[str]:
        removed: list[str] = []
        for record in self._records.values():
            if record.tenant_id == tenant_id and record.utility_score < threshold:
                removed.append(record.id)
                if not dry_run:
                    record.status = MemoryStatus.PRUNED
        return removed


def update_utility(record: MemoryRecord, *, accepted: bool, success: bool | None) -> None:
    record.last_access_at = datetime.now(UTC)
    record.access_count += 1
    if accepted:
        record.accepted_count += 1
    else:
        record.rejected_count += 1
    if success is True:
        record.success_count += 1
    elif success is False:
        record.failure_count += 1
    uses = record.success_count + record.failure_count
    record.utility_score = (record.success_count + 1) / (uses + 2)
