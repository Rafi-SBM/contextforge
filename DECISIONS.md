# Architecture decisions

## ADR-001: Keep the inference core provider-agnostic

ContextForge defines protocols for model, embedding, memory, environment, and policy services. The Phase 1 mock provider is deterministic and dependency-light; OpenAI-compatible, local, and hosted implementations belong behind the same boundary.

## ADR-002: Treat memories as evidence, never authority

Retrieved text is delimited and passed to the critic as untrusted historical evidence. Only validated critique and reconstructed guidance can influence policy. Raw memory is never promoted to a system instruction.

## ADR-003: Preserve source context as a first-class field

Every write-back record stores the observation and context that produced it. Reconstruction compares those fields with the current state before reusing any lesson.

## ADR-004: Start with an in-memory store

The first vertical slice must run without PostgreSQL, Redis, model credentials, or a GPU. Production persistence is a later adapter, with the same interface and tenant boundary.

## ADR-005: Use explainable hybrid retrieval

Phase 1 combines lexical similarity, embedding cosine similarity, recency, utility, and diversity. Score components are returned in traces so operators can understand retrieval decisions.
