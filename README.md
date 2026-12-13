# improvemess-habits

Async Python client for the HTTP API of
[habits-connect](https://github.com/improvemess/habits-connect). Not published on PyPI yet; install
from a tag:

```bash
pip install "improvemess-habits @ git+https://github.com/improvemess/lib-habits-connect-python@v0.1.0"
```

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
```

Apache-2.0.
