## Summary

Briefly describe the change and link the related issue (for example `Closes #123`).

## Type of change

- [ ] Bug fix
- [ ] New API feature or schema change
- [ ] Dataset addition or correction
- [ ] Documentation or portal update
- [ ] Operations or CI improvement

## Evidence and data provenance (required for dataset changes)

- Authoritative source URL(s):
- Access date (YYYY-MM-DD):
- Affected country code(s):

## Verification checklist

- [ ] `ruff check .` and `ruff format --check .` pass
- [ ] `mypy app/ tests/` passes
- [ ] `bandit -r app/ -ll` passes
- [ ] `pytest --cov=app --cov-fail-under=85` passes
- [ ] Documentation and OpenAPI contracts match the implementation
