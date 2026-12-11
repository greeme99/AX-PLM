import asyncio

from axplm.search import SearchUnavailable
from axplm.search_indexer import ensure_index_available


class EventuallyReadyBackend:
    def __init__(self, failures: int):
        self.failures = failures
        self.calls = 0

    def ensure_index(self):
        self.calls += 1
        if self.calls <= self.failures:
            raise SearchUnavailable("starting")


def test_index_startup_retries_transient_opensearch_failure():
    backend = EventuallyReadyBackend(failures=2)

    asyncio.run(ensure_index_available(backend, attempts=3, delay=0))

    assert backend.calls == 3


def test_index_startup_stops_after_retry_budget():
    backend = EventuallyReadyBackend(failures=2)

    try:
        asyncio.run(ensure_index_available(backend, attempts=2, delay=0))
    except SearchUnavailable:
        pass
    else:
        raise AssertionError("SearchUnavailable was not raised")

    assert backend.calls == 2
