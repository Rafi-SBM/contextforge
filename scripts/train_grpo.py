import argparse

from training.configs import GRPOConfig
from training.grpo import train_grpo


def main() -> None:
    parser = argparse.ArgumentParser(description="Optional GPU-backed GRPO for ContextForge prompts")
    parser.add_argument("prompt_jsonl")
    parser.add_argument("--model", default="distilgpt2")
    parser.add_argument("--output-dir", default="training/output/grpo")
    parser.add_argument("--steps", type=int, default=100)
    args = parser.parse_args()
    print(train_grpo(args.prompt_jsonl, GRPOConfig(model_name=args.model, output_dir=args.output_dir, steps=args.steps)))


if __name__ == "__main__":
    main()
