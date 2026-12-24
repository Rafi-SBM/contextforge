import argparse

from contextforge.evaluation import run_benchmark

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the deterministic ContextForge benchmark")
    parser.add_argument("--output-dir", default="benchmarks")
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    for result in run_benchmark(args.output_dir, seed=args.seed):
        print(f"{result.mode}: {result.success_rate:.0%} success")
