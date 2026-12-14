# improvemess-habits

Async Python client for the HTTP API of
[habits-connect](https://github.com/improvemess/habits-connect). Not published on PyPI yet; install
from a tag:

```bash
pip install "improvemess-habits @ git+https://github.com/improvemess/lib-habits-connect-python@v0.2.0"
```

## Use

```python
from improvemess_habits import HabitsConnectClient


class Client(HabitsConnectClient):
    async def async_get_access_token(self) -> str:
        return await my_oauth_session.valid_access_token()


client = Client(aiohttp_session, "https://connect.habits.improvemess.com")
habits = await client.async_list_habits(today=date.today())
```

Joint habits are done only when every member did them. For those, `Habit.joint` is true,
`jointly_done_today` and `missing_members` describe the day, week, month or year containing
`today`; both are `None` if there is no result, which does not mean that it was missed. The other
fields stay what the person sharing the habit recorded.

The client stores no tokens. Errors are subclasses of `HabitsConnectError`. It has no calls that
remove shares.

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
```

Apache-2.0.
