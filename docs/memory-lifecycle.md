# Memory lifecycle

1. An episode observes the current task and state.
2. Retrieval is tenant- and agent-scoped and returns score components.
3. Each candidate is critiqued against the current observation.
4. The reconstructor accepts, adapts, or rejects evidence and emits bounded guidance.
5. The policy acts using current-state constraints, not raw memory text.
6. Outcome credit updates access, acceptance, success/failure, and smoothed utility counters.
7. A concise experience is written back unless an equivalent experience already exists.

The current Phase 1 store exposes archive and dry-run-compatible pruning primitives; persistence, audit reports, and scheduled pruning belong to the production storage slice.
