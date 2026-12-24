import argparse

from training.configs import SFTConfig
from training.sft import train_sft


def main() -> None:
    parser = argparse.ArgumentParser(description="Optional GPU-backed LoRA SFT for ContextForge traces")
    parser.add_argument("train_jsonl")
    parser.add_argument("--validation-jsonl")
    parser.add_argument("--model", default="distilgpt2")
    parser.add_argument("--output-dir", default="training/output/sft")
    parser.add_argument("--resume-from-checkpoint")
    args = parser.parse_args()
    print(train_sft(args.train_jsonl, args.validation_jsonl, SFTConfig(model_name=args.model, output_dir=args.output_dir, resume_from_checkpoint=args.resume_from_checkpoint)))


if __name__ == "__main__":
    main()
