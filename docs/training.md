# Optional training

Inference does not require training. `training/datasets` converts inspectable episode traces into retrieval, critique, reconstruction, and action JSONL examples with deterministic train/validation/test splits. `training/rewards.py` provides configurable success, structure, safe-rejection, and efficiency components.

Optional GPU-backed entry points are available after installing `.[training]`:

```bash
python scripts/train_sft.py examples/train.jsonl --validation-jsonl examples/validation.jsonl
python scripts/train_grpo.py examples/prompts.jsonl --steps 100
```

These paths use LoRA-capable Transformers/PEFT and TRL GRPO trainers, require CUDA, support checkpoint/output directories, and are not claimed as completed training runs in this release. The dataset and reward tooling are CPU-testable; trainer execution requires model downloads and GPU infrastructure.
