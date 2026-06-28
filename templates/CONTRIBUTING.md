# Contributing to AI Engineering Portfolio Projects

Thank you for your interest in contributing! This project is part of a 15-project AI engineering portfolio, and every improvement helps.

## Quick Start

1. **Fork** the repository
2. **Clone** your fork: `git clone https://github.com/YOUR_USERNAME/REPO_NAME.git`
3. **Install** in development mode:
   ```bash
   pip install -e ".[dev]"
   ```
4. **Run tests** to verify setup:
   ```bash
   make test-fast
   ```

## Development Workflow

### 1. Create a branch

```bash
git checkout -b feature/your-feature-name
# or
git checkout -b fix/issue-description
```

### 2. Make changes

- Write code following the existing style
- Add or update tests for any new functionality
- Update README.md if you change user-facing behavior

### 3. Run quality checks locally

```bash
make all   # Runs format, lint, type-check, and test
```

This must pass before submitting a PR.

### 4. Commit

We follow [Conventional Commits](https://www.conventionalcommits.org/):

```bash
git commit -m "feat: add batch processing support"
git commit -m "fix: handle empty API responses gracefully"
git commit -m "docs: update deployment instructions"
git commit -m "test: add rate limiter edge case tests"
git commit -m "refactor: extract validation logic into separate module"
```

Types:
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation only
- `test`: Adding or correcting tests
- `refactor`: Code change that neither fixes a bug nor adds a feature
- `perf`: Performance improvement
- `chore`: Maintenance tasks (deps, CI, etc.)

### 5. Push and open a Pull Request

```bash
git push origin feature/your-feature-name
```

Open a PR against the `main` branch with:
- Clear title and description
- Reference any related issues
- Confirm that `make all` passes locally

## Code Style

- **Python 3.11+** features are encouraged (match/case, `|` union types, etc.)
- **Type hints** on all public functions and methods
- **Docstrings** in Google style for all public APIs
- **Line length:** 100 characters (enforced by ruff)
- **Import order:** stdlib → third-party → first-party (enforced by ruff isort)

## Testing

- Write tests for all new logic
- Mock external API calls (OpenAI, Anthropic, Slack) — never hit real APIs in tests
- Use `pytest.mark.parametrize` for testing multiple similar cases
- Aim for >80% coverage on new code
- Mark expensive tests with `@pytest.mark.slow` and integration tests with `@pytest.mark.integration`

## Reporting Issues

Please include:
- Python version
- Project name and version (if applicable)
- Steps to reproduce
- Expected vs actual behavior
- Error messages and stack traces

## Questions?

Open a [GitHub Discussion](https://github.com/srijavuppala/REPO_NAME/discussions) or reach out on LinkedIn.

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
