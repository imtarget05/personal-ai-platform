# Case study: capability boundaries in a personal AI platform

## Problem

The monorepo integrates chat, RAG, workflow, model-routing, and external
automation components. The failure risk is not a missing feature: it is an
external capability that is available without a clear contract, budget,
approval, or outage fallback.

## Proposed boundary

```text
component -> capability registry -> policy + budget
             -> dry-run/default fallback -> side-effect adapter
                                      -> audit record
```

The engineering case is to make capabilities versioned and scoped, ensure
dry-run still works, and prevent secret exposure or external send/spend during
failure.

## Evidence boundary

The repository is a large integration platform. This checkpoint defines the
case and records its limits; it does not claim that all bundled components are
production-compatible. No external model/provider or paid service was used.

## Trade-offs

- A central capability registry improves explicitness but can become a schema
  bottleneck.
- Dry-run and fallback improve safety and testability, but require adapters to
  preserve a compatible result contract.
- Component outages should degrade or abstain according to capability policy,
  not cascade through model/provider retries.
