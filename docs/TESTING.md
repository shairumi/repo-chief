# Testing

Repo-Chief currently uses lightweight local tests focused on core safety and operator behavior.

## Run Tests
```powershell
uv run python -m unittest
```

Or run a focused subset:

```powershell
uv run python -m unittest tests.test_operator_commands tests.test_self_improvement
```

## What To Verify Before Publishing
- command parsing
- approval gating
- summary rendering
- scorecard updates
- public-safe configuration behavior
