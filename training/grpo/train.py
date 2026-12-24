from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from training.configs import GRPOConfig, require_cuda
from training.rewards import compute_reward


def train_grpo(prompt_path: str | Path, config: GRPOConfig | None = None) -> str:
    """Run optional GRPO using trace prompts and structured/rejection-aware rewards."""
    require_cuda()
    from datasets import Dataset  # type: ignore[import-not-found]
    from transformers import AutoTokenizer  # type: ignore[import-not-found]
    from trl import GRPOConfig as TRLGRPOConfig  # type: ignore[import-not-found]
    from trl import GRPOTrainer

    settings = config or GRPOConfig()
    prompts: list[dict[str, str]] = []
    for line in Path(prompt_path).read_text().splitlines():
        if line.strip():
            item: dict[str, Any] = json.loads(line)
            prompts.append({"prompt": str(item.get("prompt") or item.get("input_text") or "")})
    dataset = Dataset.from_list(prompts)
    tokenizer = AutoTokenizer.from_pretrained(settings.model_name)
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token

    def reward_func(completions: list[str], **_: Any) -> list[float]:
        rewards: list[float] = []
        for completion in completions:
            valid_structure = completion.strip().startswith("{")
            rewards.append(
                compute_reward(
                    success=valid_structure,
                    valid_structure=valid_structure,
                    rejected_harmful_memory="reject" in completion.lower(),
                    steps=1,
                )
            )
        return rewards

    trainer = GRPOTrainer(
        model=settings.model_name,
        reward_funcs=reward_func,
        args=TRLGRPOConfig(
            output_dir=settings.output_dir,
            max_steps=settings.steps,
            per_device_train_batch_size=settings.batch_size,
            learning_rate=settings.learning_rate,
            max_completion_length=settings.max_completion_length,
            bf16=settings.use_bf16,
            report_to=[],
        ),
        train_dataset=dataset,
        processing_class=tokenizer,
    )
    trainer.train()
    trainer.save_model(settings.output_dir)
    return settings.output_dir
