import asyncio
from types import SimpleNamespace

from axplm.nats_retry import MAX_DELIVERIES, retry_or_terminate


class FakeMessage:
    def __init__(self, delivered):
        self.metadata = SimpleNamespace(num_delivered=delivered)
        self.calls = []

    async def nak(self, delay=None):
        self.calls.append(("nak", delay))

    async def term(self):
        self.calls.append(("term", None))


def test_failed_message_is_retried_with_backoff_then_terminated():
    first = FakeMessage(1)
    assert asyncio.run(retry_or_terminate(first)) is False
    assert first.calls == [("nak", 2)]
    last = FakeMessage(MAX_DELIVERIES)
    assert asyncio.run(retry_or_terminate(last)) is True
    assert last.calls == [("term", None)]
    assert asyncio.run(retry_or_terminate(FakeMessage(4))) is False
