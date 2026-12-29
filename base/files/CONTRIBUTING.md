# Contributing

Thank you for helping improve this project. Read `AGENTS.md` and `docs/goals.md` before making non-trivial changes.

## Reporting issues

- Use the **Bug report** form (`.github/ISSUE_TEMPLATE/bug_report.yml`) when something fails or behaves unexpectedly.
- Use the **Feature request** form (`.github/ISSUE_TEMPLATE/feature_request.yml`) to propose new behavior.
- New contributors can start with issues labeled `good first issue` or `help wanted`.

## Pull request workflow

1. Fork the repository or create a focused branch from `main`.
2. Keep changes small and scoped to one task. Write code, docs, and commit messages in English. `README.md` is in Spanish and `README.en.md` is its English version, so change both together.
3. Use Conventional Commits titles and messages (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`).
4. Run the local standard check and test suite before opening a pull request:

```bash
python .standards/scripts/standard.py check .
```

5. Fill every section of `.github/pull_request_template.md` and link the issue (`Closes #12`, or `None` when no issue applies).
6. Never commit secrets, credentials, personal data, executables, or uncredited third-party assets.
