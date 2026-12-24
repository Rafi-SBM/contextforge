from contextforge.engine import ReconstructiveEngine
from contextforge.environments import ContextSwitchEnvironment

if __name__ == "__main__":
    engine = ReconstructiveEngine()
    for room in ("amber", "indigo"):
        trace = engine.run(tenant_id="demo", agent_id="shinka", task="store the package", environment=ContextSwitchEnvironment(room))
        print(f"{room}: success={trace.success} memories={len(trace.memory_updates)} sources={len(trace.guidance.source_memory_ids if trace.guidance else [])}")
