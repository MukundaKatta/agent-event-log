# agent-event-log

Timestamped append-only event log for LLM agent runs.

```python
from agent_event_log import AgentEventLog

log = AgentEventLog()

log.info("agent.start", "Agent loop started")
log.info("tool.call", "Calling search tool", data={"query": "python retry"})
log.warning("rate.limit", "Hit rate limit, backing off")
log.error("tool.error", "Search tool returned 500")

print(log.count())                           # 4
print(log.has_error())                       # True
print(log.by_kind("tool.call")[0].message)   # "Calling search tool"
print(log.by_kind_prefix("tool."))           # both tool events
print(log.errors()[0].kind)                  # "tool.error"
```

## Install

```bash
pip install agent-event-log
```

## Features

- Four severity levels: `debug`, `info`, `warning`, `error`
- `EventEntry` dataclass with kind, message, level, timestamp, data, index
- Query by level, kind, kind prefix, timestamp range
- `errors()`, `warnings()`, `has_error()` shortcuts
- `last(n)` and `first(n)` for recency slices
- `since(timestamp)` for time-range queries
- `kinds()` returns sorted distinct event kinds
- Inject a fake `clock=` callable for deterministic tests
- Inputs are deep-copied in and out, so stored events never alias caller data
- Fully type-hinted and ships a PEP 561 `py.typed` marker
- Zero runtime dependencies

## API

```python
log = AgentEventLog(clock=None)

log.append(kind, message, *, level="info", data=None)  -> self
log.debug(kind, message, *, data=None)                 -> self
log.info(kind, message, *, data=None)                  -> self
log.warning(kind, message, *, data=None)               -> self
log.error(kind, message, *, data=None)                 -> self

log.count()                    -> int
log.count_by_level(level)      -> int
log.count_by_kind(kind)        -> int
log.by_level(level)            -> list[EventEntry]
log.by_kind(kind)              -> list[EventEntry]
log.by_kind_prefix(prefix)     -> list[EventEntry]
log.errors()                   -> list[EventEntry]
log.warnings()                 -> list[EventEntry]
log.has_error()                -> bool
log.last(n=1)                  -> list[EventEntry]  # n<=0 -> []
log.first(n=1)                 -> list[EventEntry]  # n<=0 -> []
log.since(timestamp)           -> list[EventEntry]  # timestamp >= arg
log.kinds()                    -> list[str]
log.entries()                  -> list[EventEntry]  # deep copies
log.to_list()                  -> list[dict]
log.clear()                    -> self
```

All read methods (`entries`, `by_level`, `by_kind`, `last`, `first`, …)
return deep copies, so mutating a returned `EventEntry` (or its `data`)
never changes what is stored in the log.

## Deterministic timestamps

Pass a zero-argument `clock` callable to control timestamps — handy in
tests and reproducible runs:

```python
ticks = iter(range(100))
log = AgentEventLog(clock=lambda: float(next(ticks)))
log.info("a", "first")   # timestamp 0.0
log.info("b", "second")  # timestamp 1.0
assert [e.kind for e in log.since(1.0)] == ["b"]
```

## Development

Tests use the standard-library `unittest` runner — no third-party
dependencies required:

```bash
python -m unittest discover -s tests
```

Linting (optional):

```bash
pip install -e ".[dev]"
ruff check src tests
```

## License

MIT
