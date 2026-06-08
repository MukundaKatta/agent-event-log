"""Tests for agent_event_log.

These tests use only the Python standard library (:mod:`unittest`) so they
run with::

    python -m unittest discover -s tests

without any third-party dependencies.
"""

from __future__ import annotations

import os
import sys
import unittest

# Make the ``src/`` layout package importable without an editable install,
# so the suite runs via ``python -m unittest discover -s tests`` as-is.
_SRC = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"
)
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from agent_event_log import AgentEventLog, EventEntry  # noqa: E402


def make_log() -> AgentEventLog:
    """Return a log with a fixed clock for deterministic timestamps.

    The injected clock starts at ``0.0`` and increments by ``1.0`` on every
    call, so the *n*-th appended event has timestamp ``n``.
    """
    ts = [0.0]

    def clock() -> float:
        val = ts[0]
        ts[0] += 1.0
        return val

    return AgentEventLog(clock=clock)


class EventEntryTests(unittest.TestCase):
    def test_entry_to_dict_keys(self) -> None:
        e = EventEntry(kind="tool.call", message="hello", index=0)
        d = e.to_dict()
        for key in ("index", "kind", "level", "message", "timestamp", "data"):
            self.assertIn(key, d)

    def test_entry_to_dict_values(self) -> None:
        e = EventEntry(
            kind="agent.start", message="started", level="info", index=3
        )
        d = e.to_dict()
        self.assertEqual(d["kind"], "agent.start")
        self.assertEqual(d["level"], "info")
        self.assertEqual(d["index"], 3)

    def test_entry_data_deep_copy(self) -> None:
        e = EventEntry(kind="k", message="m", data={"x": [1, 2]})
        d = e.to_dict()
        d["data"]["x"].append(3)
        self.assertEqual(e.data["x"], [1, 2])

    def test_entry_default_level_is_info(self) -> None:
        e = EventEntry(kind="k", message="m")
        self.assertEqual(e.level, "info")

    def test_entry_default_data_is_empty_dict(self) -> None:
        e = EventEntry(kind="k", message="m")
        self.assertEqual(e.data, {})


class AppendTests(unittest.TestCase):
    def test_append_returns_self(self) -> None:
        log = make_log()
        self.assertIs(log.append("k", "m"), log)

    def test_info_records_event(self) -> None:
        log = make_log()
        log.info("agent.start", "started")
        self.assertEqual(log.count(), 1)

    def test_debug_level(self) -> None:
        log = make_log()
        log.debug("k", "m")
        self.assertEqual(log.entries()[0].level, "debug")

    def test_warning_level(self) -> None:
        log = make_log()
        log.warning("k", "m")
        self.assertEqual(log.entries()[0].level, "warning")

    def test_error_level(self) -> None:
        log = make_log()
        log.error("k", "m")
        self.assertEqual(log.entries()[0].level, "error")

    def test_invalid_level_raises(self) -> None:
        log = make_log()
        with self.assertRaises(ValueError):
            log.append("k", "m", level="critical")

    def test_data_stored(self) -> None:
        log = make_log()
        log.info("k", "m", data={"q": "python"})
        entry = log.entries()[0]
        self.assertEqual(entry.data["q"], "python")

    def test_data_deep_copied_on_append(self) -> None:
        log = make_log()
        d: dict = {"k": [1, 2]}
        log.info("ev", "msg", data=d)
        d["k"].append(3)
        self.assertEqual(log.entries()[0].data["k"], [1, 2])

    def test_index_increments(self) -> None:
        log = make_log()
        log.info("a", "x")
        log.info("b", "y")
        log.info("c", "z")
        entries = log.entries()
        self.assertEqual([e.index for e in entries], [0, 1, 2])

    def test_clock_sets_timestamp(self) -> None:
        log = make_log()  # clock yields 0, 1, 2, ...
        log.info("a", "x")
        log.info("b", "y")
        entries = log.entries()
        self.assertEqual(entries[0].timestamp, 0.0)
        self.assertEqual(entries[1].timestamp, 1.0)


class CountTests(unittest.TestCase):
    def test_count_empty(self) -> None:
        self.assertEqual(make_log().count(), 0)

    def test_count_after_append(self) -> None:
        log = make_log()
        log.info("a", "x")
        log.error("b", "y")
        self.assertEqual(log.count(), 2)

    def test_count_by_level(self) -> None:
        log = make_log()
        log.info("a", "x")
        log.info("b", "y")
        log.error("c", "z")
        self.assertEqual(log.count_by_level("info"), 2)
        self.assertEqual(log.count_by_level("error"), 1)

    def test_count_by_kind(self) -> None:
        log = make_log()
        log.info("tool.call", "x")
        log.info("tool.call", "y")
        log.info("llm.response", "z")
        self.assertEqual(log.count_by_kind("tool.call"), 2)


class QueryTests(unittest.TestCase):
    def test_by_level(self) -> None:
        log = make_log()
        log.error("e1", "first error")
        log.info("i1", "info")
        log.error("e2", "second error")
        errors = log.by_level("error")
        self.assertEqual(len(errors), 2)
        self.assertEqual(errors[0].kind, "e1")

    def test_by_kind(self) -> None:
        log = make_log()
        log.info("tool.call", "search")
        log.info("llm.response", "response")
        log.info("tool.call", "lookup")
        calls = log.by_kind("tool.call")
        self.assertEqual(len(calls), 2)

    def test_by_kind_prefix(self) -> None:
        log = make_log()
        log.info("tool.call", "x")
        log.info("tool.result", "y")
        log.info("llm.response", "z")
        results = log.by_kind_prefix("tool.")
        self.assertEqual(len(results), 2)

    def test_by_kind_prefix_no_match(self) -> None:
        log = make_log()
        log.info("tool.call", "x")
        self.assertEqual(log.by_kind_prefix("llm."), [])

    def test_by_level_returns_copies(self) -> None:
        log = make_log()
        log.info("k", "m", data={"x": [1]})
        entries = log.by_level("info")
        entries[0].data["x"].append(2)
        self.assertEqual(log.entries()[0].data["x"], [1])


class ErrorWarningTests(unittest.TestCase):
    def test_errors(self) -> None:
        log = make_log()
        log.error("e", "oops")
        log.info("i", "ok")
        self.assertEqual(len(log.errors()), 1)

    def test_warnings(self) -> None:
        log = make_log()
        log.warning("w", "watch out")
        log.info("i", "ok")
        self.assertEqual(len(log.warnings()), 1)

    def test_has_error_false(self) -> None:
        log = make_log()
        log.info("i", "x")
        self.assertFalse(log.has_error())

    def test_has_error_true(self) -> None:
        log = make_log()
        log.error("e", "oops")
        self.assertTrue(log.has_error())


class SliceTests(unittest.TestCase):
    def test_last_one(self) -> None:
        log = make_log()
        log.info("a", "x")
        log.info("b", "y")
        last = log.last(1)
        self.assertEqual(len(last), 1)
        self.assertEqual(last[0].kind, "b")

    def test_last_default_returns_one(self) -> None:
        log = make_log()
        log.info("a", "x")
        log.info("b", "y")
        self.assertEqual([e.kind for e in log.last()], ["b"])

    def test_last_multiple(self) -> None:
        log = make_log()
        for k in ["a", "b", "c", "d"]:
            log.info(k, "x")
        last2 = log.last(2)
        self.assertEqual([e.kind for e in last2], ["c", "d"])

    def test_last_more_than_available(self) -> None:
        log = make_log()
        log.info("a", "x")
        log.info("b", "y")
        self.assertEqual([e.kind for e in log.last(10)], ["a", "b"])

    def test_last_zero_returns_empty(self) -> None:
        # Regression: ``self._entries[-0:]`` is ``self._entries[0:]``, which
        # used to return the entire log instead of an empty slice.
        log = make_log()
        log.info("a", "x")
        log.info("b", "y")
        self.assertEqual(log.last(0), [])

    def test_last_negative_returns_empty(self) -> None:
        log = make_log()
        log.info("a", "x")
        log.info("b", "y")
        self.assertEqual(log.last(-1), [])

    def test_last_returns_copies(self) -> None:
        log = make_log()
        log.info("k", "m", data={"x": [1]})
        out = log.last(1)
        out[0].data["x"].append(2)
        self.assertEqual(log.entries()[0].data["x"], [1])

    def test_first_one(self) -> None:
        log = make_log()
        log.info("a", "x")
        log.info("b", "y")
        self.assertEqual(log.first(1)[0].kind, "a")

    def test_first_zero_returns_empty(self) -> None:
        log = make_log()
        log.info("a", "x")
        self.assertEqual(log.first(0), [])

    def test_first_negative_returns_empty(self) -> None:
        log = make_log()
        log.info("a", "x")
        self.assertEqual(log.first(-2), [])

    def test_since(self) -> None:
        log = make_log()  # clock starts at 0, increments by 1
        log.info("a", "x")  # ts=0
        log.info("b", "y")  # ts=1
        log.info("c", "z")  # ts=2
        results = log.since(1.0)
        self.assertEqual([e.kind for e in results], ["b", "c"])

    def test_since_returns_empty_for_future(self) -> None:
        log = make_log()
        log.info("a", "x")  # ts=0
        self.assertEqual(log.since(100.0), [])


class KindsTests(unittest.TestCase):
    def test_kinds_sorted(self) -> None:
        log = make_log()
        log.info("z.ev", "x")
        log.info("a.ev", "y")
        log.info("m.ev", "z")
        self.assertEqual(log.kinds(), ["a.ev", "m.ev", "z.ev"])

    def test_kinds_deduplicated(self) -> None:
        log = make_log()
        log.info("k", "x")
        log.info("k", "y")
        self.assertEqual(log.kinds(), ["k"])

    def test_kinds_empty(self) -> None:
        self.assertEqual(make_log().kinds(), [])


class ExportTests(unittest.TestCase):
    def test_to_list(self) -> None:
        log = make_log()
        log.info("k", "m")
        items = log.to_list()
        self.assertIsInstance(items[0], dict)
        self.assertEqual(items[0]["kind"], "k")

    def test_to_list_length(self) -> None:
        log = make_log()
        log.info("a", "x")
        log.info("b", "y")
        self.assertEqual(len(log.to_list()), 2)

    def test_entries_returns_copies(self) -> None:
        log = make_log()
        log.info("k", "m", data={"x": [1]})
        out = log.entries()
        out[0].data["x"].append(2)
        self.assertEqual(log.entries()[0].data["x"], [1])


class ClearTests(unittest.TestCase):
    def test_clear(self) -> None:
        log = make_log()
        log.info("k", "m")
        log.clear()
        self.assertEqual(log.count(), 0)

    def test_clear_returns_self(self) -> None:
        log = make_log()
        self.assertIs(log.clear(), log)


class DunderTests(unittest.TestCase):
    def test_len(self) -> None:
        log = make_log()
        log.info("k", "m")
        self.assertEqual(len(log), 1)

    def test_repr(self) -> None:
        log = make_log()
        log.info("k", "m")
        log.error("e", "oops")
        r = repr(log)
        self.assertIn("count=2", r)
        self.assertIn("errors=1", r)


class ChainingTests(unittest.TestCase):
    def test_chaining(self) -> None:
        log = (
            make_log()
            .info("agent.start", "started")
            .info("tool.call", "search", data={"q": "test"})
            .warning("rate.limit", "slow down")
            .error("tool.error", "failed")
        )
        self.assertEqual(log.count(), 4)
        self.assertTrue(log.has_error())


if __name__ == "__main__":
    unittest.main()
