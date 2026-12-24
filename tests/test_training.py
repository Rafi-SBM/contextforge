import json

from contextforge.engine import ReconstructiveEngine
from contextforge.environments import ContextSwitchEnvironment
from training.datasets.builder import build_dataset, examples_from_trace
from training.rewards import compute_reward


def test_trace_dataset_builder_and_reward(tmp_path) -> None:
    trace = ReconstructiveEngine().run(tenant_id="t", agent_id="a", task="store", environment=ContextSwitchEnvironment("amber"))
    examples = examples_from_trace(trace.model_dump(mode="json"))
    assert {example.example_type for example in examples} == {"retrieval", "reconstruction", "action"}
    source = tmp_path / "trace.json"
    source.write_text(json.dumps(trace.model_dump(mode="json")))
    destination = tmp_path / "examples.jsonl"
    assert build_dataset([source], destination) == 3
    assert compute_reward(success=True, valid_structure=True, rejected_harmful_memory=False, steps=1) > 1
