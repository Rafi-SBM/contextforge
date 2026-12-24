from __future__ import annotations

import json

from .engine import ReconstructiveEngine
from .environments import ContextSwitchEnvironment


def main() -> None:
    engine = ReconstructiveEngine()
    first = engine.run(
        tenant_id="demo",
        agent_id="shinka",
        task="store the package",
        environment=ContextSwitchEnvironment("amber"),
    )
    second = engine.run(
        tenant_id="demo",
        agent_id="shinka",
        task="store the package",
        environment=ContextSwitchEnvironment("indigo"),
    )
    print(
        json.dumps(
            {"first": first.model_dump(mode="json"), "second": second.model_dump(mode="json")},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
