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
- Zero dependencies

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
log.last(n=1)                  -> list[EventEntry]
log.first(n=1)                 -> list[EventEntry]
log.since(timestamp)           -> list[EventEntry]
log.kinds()                    -> list[str]
log.entries()                  -> list[EventEntry]  # deep copies
log.to_list()                  -> list[dict]
log.clear()                    -> self
```

## License

MIT
