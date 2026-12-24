from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Literal

from .schemas import TraceExample


def split_for(run_id: str) -> Literal["train", "validation", "test"]:
    value = int(hashlib.sha256(run_id.encode()).hexdigest()[:8], 16) % 100
    return "test" if value < 10 else "validation" if value < 20 else "train"


def examples_from_trace(trace: dict[str, Any]) -> list[TraceExample]:
    run_id = str(trace["run_id"])
    split = split_for(run_id)
    success = bool(trace.get("success"))
    examples = [
        TraceExample(example_type="retrieval", split=split, input_text=str(trace["observation"]), target_text=str(trace.get("retrieval_query") or ""), source_run_id=run_id, success=success),
    ]
    for critique in trace.get("critiques", []):
        examples.append(TraceExample(example_type="critique", split=split, input_text=str(trace["observation"]), target_text=json.dumps(critique, sort_keys=True), source_run_id=run_id, success=success))
    if trace.get("guidance"):
        examples.append(TraceExample(example_type="reconstruction", split=split, input_text=str(trace["observation"]), target_text=json.dumps(trace["guidance"], sort_keys=True), source_run_id=run_id, success=success))
    if trace.get("action"):
        examples.append(TraceExample(example_type="action", split=split, input_text=str(trace["observation"]), target_text=json.dumps(trace["action"], sort_keys=True), source_run_id=run_id, success=success))
    return examples


def build_dataset(trace_paths: list[str | Path], output_path: str | Path) -> int:
    examples: list[TraceExample] = []
    for path in trace_paths:
        payload = json.loads(Path(path).read_text())
        examples.extend(examples_from_trace(payload))
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(example.model_dump_json() for example in examples) + ("\n" if examples else ""))
    return len(examples)
