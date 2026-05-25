"""Tests for agent_event_log."""

from __future__ import annotations

import pytest

from agent_event_log import AgentEventLog, EventEntry

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_log() -> AgentEventLog:
    """Return a log with a fixed clock for deterministic timestamps."""
    ts = [0.0]

    def clock() -> float:
        val = ts[0]
        ts[0] += 1.0
        return val

    return AgentEventLog(clock=clock)


# ---------------------------------------------------------------------------
# EventEntry
# ---------------------------------------------------------------------------


def test_entry_to_dict_keys():
    e = EventEntry(kind="tool.call", message="hello", index=0)
    d = e.to_dict()
    for key in ("index", "kind", "level", "message", "timestamp", "data"):
        assert key in d


def test_entry_to_dict_values():
    e = EventEntry(kind="agent.start", message="started", level="info", index=3)
    d = e.to_dict()
    assert d["kind"] == "agent.start"
    assert d["level"] == "info"
    assert d["index"] == 3


def test_entry_data_deep_copy():
    e = EventEntry(kind="k", message="m", data={"x": [1, 2]})
    d = e.to_dict()
    d["data"]["x"].append(3)
    assert e.data["x"] == [1, 2]


# ---------------------------------------------------------------------------
# append / level helpers
# ---------------------------------------------------------------------------


def test_append_returns_self():
    log = make_log()
    assert log.append("k", "m") is log


def test_info_records_event():
    log = make_log()
    log.info("agent.start", "started")
    assert log.count() == 1


def test_debug_level():
    log = make_log()
    log.debug("k", "m")
    assert log.entries()[0].level == "debug"


def test_warning_level():
    log = make_log()
    log.warning("k", "m")
    assert log.entries()[0].level == "warning"


def test_error_level():
    log = make_log()
    log.error("k", "m")
    assert log.entries()[0].level == "error"


def test_invalid_level_raises():
    log = make_log()
    with pytest.raises(ValueError):
        log.append("k", "m", level="critical")


def test_data_stored():
    log = make_log()
    log.info("k", "m", data={"q": "python"})
    entry = log.entries()[0]
    assert entry.data["q"] == "python"


def test_data_deep_copied_on_append():
    log = make_log()
    d: dict = {"k": [1, 2]}
    log.info("ev", "msg", data=d)
    d["k"].append(3)
    assert log.entries()[0].data["k"] == [1, 2]


def test_index_increments():
    log = make_log()
    log.info("a", "x")
    log.info("b", "y")
    log.info("c", "z")
    entries = log.entries()
    assert [e.index for e in entries] == [0, 1, 2]


# ---------------------------------------------------------------------------
# count / count_by_level / count_by_kind
# ---------------------------------------------------------------------------


def test_count_empty():
    assert make_log().count() == 0


def test_count_after_append():
    log = make_log()
    log.info("a", "x")
    log.error("b", "y")
    assert log.count() == 2


def test_count_by_level():
    log = make_log()
    log.info("a", "x")
    log.info("b", "y")
    log.error("c", "z")
    assert log.count_by_level("info") == 2
    assert log.count_by_level("error") == 1


def test_count_by_kind():
    log = make_log()
    log.info("tool.call", "x")
    log.info("tool.call", "y")
    log.info("llm.response", "z")
    assert log.count_by_kind("tool.call") == 2


# ---------------------------------------------------------------------------
# by_level / by_kind / by_kind_prefix
# ---------------------------------------------------------------------------


def test_by_level():
    log = make_log()
    log.error("e1", "first error")
    log.info("i1", "info")
    log.error("e2", "second error")
    errors = log.by_level("error")
    assert len(errors) == 2
    assert errors[0].kind == "e1"


def test_by_kind():
    log = make_log()
    log.info("tool.call", "search")
    log.info("llm.response", "response")
    log.info("tool.call", "lookup")
    calls = log.by_kind("tool.call")
    assert len(calls) == 2


def test_by_kind_prefix():
    log = make_log()
    log.info("tool.call", "x")
    log.info("tool.result", "y")
    log.info("llm.response", "z")
    results = log.by_kind_prefix("tool.")
    assert len(results) == 2


def test_by_level_returns_copies():
    log = make_log()
    log.info("k", "m", data={"x": [1]})
    entries = log.by_level("info")
    entries[0].data["x"].append(2)
    assert log.entries()[0].data["x"] == [1]


# ---------------------------------------------------------------------------
# errors / warnings
# ---------------------------------------------------------------------------


def test_errors():
    log = make_log()
    log.error("e", "oops")
    log.info("i", "ok")
    assert len(log.errors()) == 1


def test_warnings():
    log = make_log()
    log.warning("w", "watch out")
    log.info("i", "ok")
    assert len(log.warnings()) == 1


def test_has_error_false():
    log = make_log()
    log.info("i", "x")
    assert log.has_error() is False


def test_has_error_true():
    log = make_log()
    log.error("e", "oops")
    assert log.has_error() is True


# ---------------------------------------------------------------------------
# last / first / since
# ---------------------------------------------------------------------------


def test_last_one():
    log = make_log()
    log.info("a", "x")
    log.info("b", "y")
    last = log.last(1)
    assert len(last) == 1
    assert last[0].kind == "b"


def test_last_multiple():
    log = make_log()
    for k in ["a", "b", "c", "d"]:
        log.info(k, "x")
    last2 = log.last(2)
    assert [e.kind for e in last2] == ["c", "d"]


def test_first_one():
    log = make_log()
    log.info("a", "x")
    log.info("b", "y")
    assert log.first(1)[0].kind == "a"


def test_since():
    log = make_log()  # clock starts at 0, increments by 1
    log.info("a", "x")  # ts=0
    log.info("b", "y")  # ts=1
    log.info("c", "z")  # ts=2
    results = log.since(1.0)
    assert [e.kind for e in results] == ["b", "c"]


# ---------------------------------------------------------------------------
# kinds
# ---------------------------------------------------------------------------


def test_kinds_sorted():
    log = make_log()
    log.info("z.ev", "x")
    log.info("a.ev", "y")
    log.info("m.ev", "z")
    assert log.kinds() == ["a.ev", "m.ev", "z.ev"]


def test_kinds_deduplicated():
    log = make_log()
    log.info("k", "x")
    log.info("k", "y")
    assert log.kinds() == ["k"]


# ---------------------------------------------------------------------------
# to_list
# ---------------------------------------------------------------------------


def test_to_list():
    log = make_log()
    log.info("k", "m")
    items = log.to_list()
    assert isinstance(items[0], dict)
    assert items[0]["kind"] == "k"


def test_to_list_length():
    log = make_log()
    log.info("a", "x")
    log.info("b", "y")
    assert len(log.to_list()) == 2


# ---------------------------------------------------------------------------
# clear
# ---------------------------------------------------------------------------


def test_clear():
    log = make_log()
    log.info("k", "m")
    log.clear()
    assert log.count() == 0


def test_clear_returns_self():
    log = make_log()
    assert log.clear() is log


# ---------------------------------------------------------------------------
# __len__ / repr
# ---------------------------------------------------------------------------


def test_len():
    log = make_log()
    log.info("k", "m")
    assert len(log) == 1


def test_repr():
    log = make_log()
    log.info("k", "m")
    log.error("e", "oops")
    r = repr(log)
    assert "count=2" in r
    assert "errors=1" in r


# ---------------------------------------------------------------------------
# Chaining
# ---------------------------------------------------------------------------


def test_chaining():
    log = (
        make_log()
        .info("agent.start", "started")
        .info("tool.call", "search", data={"q": "test"})
        .warning("rate.limit", "slow down")
        .error("tool.error", "failed")
    )
    assert log.count() == 4
    assert log.has_error() is True
