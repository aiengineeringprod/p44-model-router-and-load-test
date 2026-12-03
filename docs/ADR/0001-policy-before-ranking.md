# ADR 0001: Apply hard policy before ranking

**Status:** accepted for P44 v1.

## Context
A router that ranks first and then checks policy can pick the cheapest model and then reject it. Or it can
silently pick a model that lacks a required capability. Either way the decision is hard to explain.

## Decision
Every catalogue entry passes the policy gate first. The gate returns reasons for each violated constraint.
Only entries with no reasons are ranked. Each strategy ranks eligible entries only. The gate is deny by default.

## Consequences
- A decision can always list why each model was excluded, which the UI shows.
- Adding a strategy does not touch the gate.
- A request whose constraints exclude every model is denied with `NO_ELIGIBLE_MODEL`. It is not silently widened.
- The gate is deterministic, so routing choices are testable and repeatable.

## Alternatives considered
- Rank first, then filter: rejected, since a strategy can pick something the policy then removes, and the explanation is lost.
- A learned router: deferred. It needs labelled outcomes and an evaluation dataset that this project does not have.
