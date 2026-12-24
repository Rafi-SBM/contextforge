from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from training.configs import SFTConfig, require_cuda


def train_sft(train_path: str | Path, validation_path: str | Path | None = None, config: SFTConfig | None = None) -> str:
    """Run optional LoRA SFT over trace-derived JSONL examples.

    This function deliberately imports GPU/model dependencies lazily. The core product does not need them.
    """
    require_cuda()
    from datasets import Dataset  # type: ignore[import-not-found]
    from peft import LoraConfig, get_peft_model  # type: ignore[import-not-found]
    from transformers import (  # type: ignore[import-not-found]
        AutoModelForCausalLM,
        AutoTokenizer,
        DataCollatorForLanguageModeling,
        Trainer,
        TrainingArguments,
    )

    settings = config or SFTConfig()

    def read(path: str | Path) -> list[dict[str, Any]]:
        return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]

    def format_example(example: dict[str, Any]) -> dict[str, str]:
        return {"text": f"Task: {example['input_text']}\nAnswer: {example['target_text']}"}

    tokenizer = AutoTokenizer.from_pretrained(settings.model_name)
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(settings.model_name)
    if settings.use_lora:
        model = get_peft_model(model, LoraConfig(task_type="CAUSAL_LM", r=8, lora_alpha=16, lora_dropout=0.05))

    def tokenize(batch: dict[str, list[str]]) -> dict[str, Any]:
        encoded = tokenizer(batch["text"], truncation=True, max_length=settings.max_length)
        encoded["labels"] = [list(ids) for ids in encoded["input_ids"]]
        return dict(encoded)

    train_dataset = Dataset.from_list([format_example(item) for item in read(train_path)]).map(tokenize, batched=True)
    eval_dataset = None
    if validation_path:
        eval_dataset = Dataset.from_list([format_example(item) for item in read(validation_path)]).map(tokenize, batched=True)
    arguments = TrainingArguments(
        output_dir=settings.output_dir,
        num_train_epochs=settings.epochs,
        per_device_train_batch_size=settings.batch_size,
        learning_rate=settings.learning_rate,
        evaluation_strategy="steps" if eval_dataset else "no",
        save_strategy="steps",
        save_steps=100,
        logging_steps=10,
        report_to=[],
    )
    trainer = Trainer(
        model=model,
        args=arguments,
        train_dataset=train_dataset,
        eval_dataset=eval_dataset,
        tokenizer=tokenizer,
        data_collator=DataCollatorForLanguageModeling(tokenizer, mlm=False),
    )
    trainer.train(resume_from_checkpoint=settings.resume_from_checkpoint)
    trainer.save_model(settings.output_dir)
    tokenizer.save_pretrained(settings.output_dir)
    return settings.output_dir
