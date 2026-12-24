import argparse

from training.datasets.builder import build_dataset

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("traces", nargs="+")
    parser.add_argument("--output", default="training/datasets/examples.jsonl")
    args = parser.parse_args()
    print(f"wrote {build_dataset(args.traces, args.output)} examples")
