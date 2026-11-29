# Contributing

Contributions are welcome. Keep changes focused, typed for Python 3.12+, and covered by tests.

## Local Development Setup

```bash
git clone https://github.com/geoigarashi/google-forms-mcp.git
cd google-forms-mcp
python -m venv .venv
```

Activate the virtual environment and install the package with dev dependencies:

```powershell
# Windows (PowerShell)
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

```bash
# macOS / Linux
source .venv/bin/activate
pip install -e ".[dev]"
```

## Code Quality and Tests

Run the linter, formatter check, and test suite before opening a pull request:

```bash
ruff check .
ruff format --check .
pytest -v
```

All tests in `tests/` use mocked Google API clients and run offline without OAuth credentials.

## Guidelines

- Follow PEP 8, 100-character line length, and Python 3.12+ native type hints (`list[T]`, `dict[K, V]`, `T | None`).
- Use `pathlib.Path` for filesystem paths.
- Never commit `secrets/`, `credentials.json`, `client_secret*.json`, `token.json`, or `.env`.
- Update `docs/API_REFERENCE.md` if you add or modify any MCP tool or resource.
