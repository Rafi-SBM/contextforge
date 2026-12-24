from contextforge.engine import ReconstructiveEngine
from contextforge.environments import DocumentOrganizationEnvironment


def main() -> None:
    engine = ReconstructiveEngine()
    for workspace in ("inbox", "legal"):
        trace = engine.run(
            tenant_id="tool-demo",
            agent_id="organizer",
            task="organize the contract",
            environment=DocumentOrganizationEnvironment(workspace),
        )
        print(
            f"workspace={workspace} action={trace.action.parameters if trace.action else {}} "
            f"success={trace.success} memories={len(trace.memory_updates)}"
        )


if __name__ == "__main__":
    main()
