"""Conversation registry: conversation id -> customer id and a per-conversation lock.
Max 100, least recently used dropped together with its checkpoint thread (on_evict).
Conversation data lives in graph state (the checkpointer), not here."""

import asyncio
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field

MAX_CONVERSATIONS = 100


@dataclass
class Entry:
    customer_id: str
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class ConversationRegistry:
    def __init__(
        self,
        limit: int = MAX_CONVERSATIONS,
        on_evict: Callable[[str], None] | None = None,
    ) -> None:
        self._limit = limit
        self._on_evict = on_evict
        self._items: OrderedDict[str, Entry] = OrderedDict()

    def add(self, conversation_id: str, customer_id: str) -> Entry:
        entry = Entry(customer_id=customer_id)
        self._items[conversation_id] = entry
        self._items.move_to_end(conversation_id)
        while len(self._items) > self._limit:
            evicted, _ = self._items.popitem(last=False)
            self._drop(evicted)
        return entry

    def get(self, conversation_id: str) -> Entry | None:
        entry = self._items.get(conversation_id)
        if entry is not None:
            self._items.move_to_end(conversation_id)
        return entry

    def reset_all(self) -> None:
        ids = list(self._items)
        self._items.clear()
        for conversation_id in ids:
            self._drop(conversation_id)

    def _drop(self, conversation_id: str) -> None:
        if self._on_evict is not None:
            self._on_evict(conversation_id)

    def __contains__(self, conversation_id: object) -> bool:
        return conversation_id in self._items

    def __len__(self) -> int:
        return len(self._items)
