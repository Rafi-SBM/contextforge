from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SFTConfig:
    model_name: str = "distilgpt2"
    output_dir: str = "training/output/sft"
    epochs: float = 1.0
    batch_size: int = 1
    learning_rate: float = 2e-5
    max_length: int = 1024
    use_lora: bool = True
    resume_from_checkpoint: str | None = None


@dataclass(frozen=True)
class GRPOConfig:
    model_name: str = "distilgpt2"
    output_dir: str = "training/output/grpo"
    steps: int = 100
    batch_size: int = 1
    learning_rate: float = 1e-6
    max_completion_length: int = 256
    use_bf16: bool = False


def require_cuda() -> None:
    import torch  # type: ignore[import-not-found]

    if not torch.cuda.is_available():
        raise RuntimeError("GPU-backed training requires CUDA; inference and dataset tooling remain CPU-safe")
