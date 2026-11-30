# Dify Specs

Implementation-agnostic behavioral specs written **before** any code or API schema is implemented.

## Rules

1. **Zero implementation references**: specs must not reference internal source files, language-specific types, or internal API schemas (`api/`, `web/`, `dify-agent-runtime/`). Any conforming implementation in any language should be buildable from `specs/` alone.
2. **Tier classification**:
   - `A`: Deterministic boundary reproducible from invariants, state models, and black-box vectors.
   - `B`: Contract and invariants fixed; implementation free.
   - `C`: Out of spec scope.
3. **Thinking gate**: every requirement in `specs/capabilities/` must pass `specs/schema/requirement.schema.json` and `specs/lint.py` (non-trivial `failure_modes`, `rejected_alternatives`, `non_goals`, resolved `INV-*` invariants, and resolved `acceptance` targets).

## Verify locally

```sh
uv run --project api python specs/lint.py
```
