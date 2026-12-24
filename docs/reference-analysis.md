# MemHarness reference analysis

MemHarness is an Apache-2.0 research framework. Its README describes an observation → retrieval → critique → reconstruction → action loop, followed by trajectory summarization, semantic deduplication, utility tracking, and pruning. The repository was inspected at the shallow clone in `references/MemHarness`.

## Important components

- `agent_system/memory/types.py` defines compact records, retrieved records, and memory events.
- `agent_system/memory/memory_manager.py` orchestrates prompt formatting, retrieval, extraction, and events.
- `agent_system/memory/milvus_store.py` provides the vector database implementation; `memory_store.py` adds a remote HTTP dispatcher.
- `experience_summarizer.py` extracts JSON memories from successful trajectories.
- `experience_utility.py` uses smoothed use/success counters and supports low-utility pruning.
- `memory_text_dedupe.py` performs greedy embedding-similarity deduplication.
- `environments/base.py` integrates memory retrieval into environment observations.
- `multi_turn_rollout/rollout_loop.py` coordinates multi-step trajectories and write-back.
- The training scripts and `verl/` integration provide optional cold-start SFT and GRPO infrastructure.

## Useful ideas preserved

ContextForge preserves the explicit source observation, active retrieval, source/current state comparison, reject-or-reconstruct behavior, post-episode write-back, semantic deduplication, empirical utility, and no-memory fallback. It also preserves the idea that retrieval should be inspectable rather than an opaque prompt concatenation.

## Limitations improved in ContextForge

MemHarness is optimized for research training runs, ALFWorld/WebShop environment integration, and Milvus-backed rollout infrastructure. Its core record is comparatively compact and does not model tenant boundaries, structured critique decisions, security state, trace spans, or API/UI operational concerns. ContextForge independently models those concerns and keeps training optional.

## Reuse boundary

No MemHarness source code is copied into the Phase 1 execution path. The implementation is an independent design based on the public architectural concepts. MemHarness and its Apache-2.0 license are attributed in `README.md`, `CITATION.cff`, `docs/references.md`, and `THIRD_PARTY_NOTICES.md`.
