from contextforge.memory import update_utility
from contextforge.milvus import MilvusMemoryStoreAdapter
from contextforge.models import MemoryRecord, MemoryStatus
from contextforge.persistence import create_sqlite_store


def make_record(tenant: str = "t") -> MemoryRecord:
    return MemoryRecord(
        tenant_id=tenant,
        agent_id="a",
        task_type="demo",
        source_observation="use shelf",
        source_context={"room": "indigo"},
        source_action="store_item",
        source_outcome="ok",
        generalized_experience="verify current storage rule",
    )


def test_sqlalchemy_store_round_trip_and_tenant_boundary() -> None:
    store = create_sqlite_store()
    record = make_record()
    store.add(record)
    assert store.get(record.id, "t") is not None
    assert store.get(record.id, "other") is None
    assert len(store.list_memories("t", "a", "default")) == 1


def test_sqlalchemy_prune_supports_dry_run() -> None:
    store = create_sqlite_store()
    record = make_record()
    update_utility(record, accepted=False, success=False)
    update_utility(record, accepted=False, success=False)
    store.add(record)
    ids = store.prune("t", threshold=0.5, dry_run=True)
    assert ids == [record.id]
    assert store.get(record.id, "t").status == MemoryStatus.ACTIVE
    store.prune("t", threshold=0.5)
    assert store.get(record.id, "t").status == MemoryStatus.PRUNED


def test_milvus_adapter_contract() -> None:
    class FakeClient:
        def __init__(self) -> None:
            self.inserted = []

        def insert(self, records) -> None:
            self.inserted = records

        def search(self, query, limit=5):
            return []

    client = FakeClient()
    adapter = MilvusMemoryStoreAdapter(client)
    adapter.add([make_record()])
    assert len(client.inserted) == 1
    assert adapter.search([0.0], limit=1) == []


def test_milvus_filter_is_tenant_scoped() -> None:
    expression = MilvusMemoryStoreAdapter.tenant_filter("tenant", "agent", "default")
    assert expression == 'tenant_id == "tenant" and agent_id == "agent" and namespace == "default"'
    try:
        MilvusMemoryStoreAdapter.tenant_filter('tenant"-escape', "agent")
    except ValueError:
        pass
    else:
        raise AssertionError("untrusted filter identifiers must be rejected")
