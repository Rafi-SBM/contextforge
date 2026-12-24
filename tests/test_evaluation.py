from contextforge.evaluation import build_context_switch_corpus, run_benchmark, run_mode


def test_seeded_corpus_has_disjoint_train_development_test_splits() -> None:
    corpus = build_context_switch_corpus(11)
    assert {split: len(rows) for split, rows in corpus.items()} == {"train": 12, "development": 6, "test": 6}
    ids = [row["id"] for rows in corpus.values() for row in rows]
    assert len(ids) == len(set(ids))


def test_benchmark_compares_all_modes() -> None:
    no_memory = run_mode("no_memory")
    replay = run_mode("raw_replay")
    reconstructive = run_mode("reconstructive_memory")
    assert no_memory.success_rate == 1.0
    assert replay.success_rate < no_memory.success_rate
    assert reconstructive.success_rate == 1.0
    assert replay.negative_transfer_count > 0


def test_benchmark_writes_machine_and_human_artifacts(tmp_path) -> None:
    run_benchmark(tmp_path)
    assert (tmp_path / "context-switch-results.json").exists()
    assert (tmp_path / "context-switch-results.csv").exists()
    assert (tmp_path / "context-switch-results.md").exists()
    assert (tmp_path / "context-switch-results.html").exists()
    assert (tmp_path / "context-switch-corpus.json").exists()
