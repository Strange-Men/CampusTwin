import asyncio
import json
from collections.abc import Callable
from contextlib import suppress

from sqlalchemy.exc import SQLAlchemyError

from app.domain.errors import DomainError

StreamQueue = asyncio.Queue[tuple[str, object]]


class SnapshotHub:
    """One short database snapshot per interval, only while visitors subscribe."""

    def __init__(self, snapshot: Callable[[str], str], limit: int, interval: float = 3) -> None:
        self.snapshot = snapshot
        self.limit = limit
        self.interval = interval
        self.subscribers: set[StreamQueue] = set()
        self.task: asyncio.Task[None] | None = None
        self.last_data: object = None

    async def subscribe(self) -> StreamQueue:
        if len(self.subscribers) >= self.limit:
            raise DomainError("STREAM_LIMITED", "实时连接已达上限，请稍后重试", 429)
        queue: StreamQueue = asyncio.Queue(maxsize=1)
        self.subscribers.add(queue)
        if self.task is None or self.task.done():
            self.last_data = None
            self.task = asyncio.create_task(self.produce())
        elif self.last_data is not None:
            queue.put_nowait(("snapshot", self.last_data))
        return queue

    async def unsubscribe(self, queue: StreamQueue) -> None:
        self.subscribers.discard(queue)
        if not self.subscribers:
            await self.close()

    def publish(self, event: str, data: object) -> None:
        for queue in self.subscribers:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait((event, data))

    async def produce(self) -> None:
        previous: object = None
        while self.subscribers:
            try:
                payload = await asyncio.to_thread(self.snapshot, "shared-stream")
                data = json.loads(payload)["data"]
            except (DomainError, SQLAlchemyError):
                self.publish("unavailable", {})
                return
            self.last_data = data
            self.publish(
                "heartbeat" if data == previous else "snapshot", {} if data == previous else data
            )
            previous = data
            await asyncio.sleep(self.interval)

    async def close(self) -> None:
        task, self.task = self.task, None
        self.last_data = None
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
